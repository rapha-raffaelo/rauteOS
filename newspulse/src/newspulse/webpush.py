"""Opt-in High Alert Web Push. No customer data is cached by the service worker."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import logging
import os
import re
import tempfile
from urllib.parse import urlsplit

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid
from pywebpush import webpush, WebPushException
from sqlalchemy import select, update, func, or_
from sqlalchemy.dialects.sqlite import insert

from . import config, coverage_identity
from .models import Analysis, Article, Client, PushDevice, PushDelivery

INTERVAL = 60
MAX_AGE = dt.timedelta(hours=24)
_log = logging.getLogger(__name__)


def now():
    return dt.datetime.now(dt.UTC)


def key_path():
    return config.DATABASE_PATH.resolve().parent / 'webpush-vapid.pem'


def keypair():
    """Install a fully written key atomically; concurrent processes keep one key."""
    path = key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        vapid = Vapid()
        vapid.generate_keys()
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.webpush-', delete=False) as out:
            temporary = out.name
            out.write(vapid.private_pem())
            out.flush()
            os.fsync(out.fileno())
        try:
            try:
                os.link(temporary, path)  # Atomic create without replacing an existing key.
            except FileExistsError:
                pass
        finally:
            os.unlink(temporary)
    path.chmod(0o600)
    return Vapid.from_file(str(path))


def public_key():
    raw = keypair().public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')


def validate_subscription(value):
    """Only known push services may receive outbound requests (no arbitrary URLs)."""
    if not isinstance(value, dict):
        raise ValueError('Ungültige Geräteanmeldung.')
    endpoint = value.get('endpoint', '')
    if not isinstance(endpoint, str) or not 1 <= len(endpoint) <= 4096:
        raise ValueError('Ungültiger Push-Endpunkt.')
    u = urlsplit(endpoint)
    host = u.hostname or ''
    allowed = (host.endswith('.push.apple.com') or host == 'push.apple.com'
               or host in {'fcm.googleapis.com', 'updates.push.services.mozilla.com'})
    if not allowed or u.scheme != 'https' or u.port not in {None, 443} or u.username or u.password or u.fragment:
        raise ValueError('Dieser Push-Dienst wird nicht unterstützt.')
    keys = value.get('keys', {})
    if not isinstance(keys, dict):
        raise ValueError('Ungültige Geräteschlüssel.')
    for key, size in [('p256dh', 65), ('auth', 16)]:
        raw = keys.get(key, '')
        if not isinstance(raw, str) or not re.fullmatch(r'[A-Za-z0-9_-]+={0,2}', raw) or len(raw)>100:
            raise ValueError('Ungültige Geräteschlüssel.')
        decoded = base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4))
        if len(decoded) != size:
            raise ValueError('Ungültige Geräteschlüssel.')
        if key == 'p256dh':
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), decoded)
    return {'endpoint': endpoint, 'keys': {key: keys[key] for key in ('p256dh', 'auth')}}


def device_id(endpoint):
    return hashlib.sha256(endpoint.encode()).hexdigest()


def permitted(owner):
    from .web import google_auth
    if google_auth.is_configured():
        return google_auth.is_allowed(owner)
    return owner == (config.AUTH_USER or 'local').casefold()


def subscribe(session, owner, subscription):
    value = validate_subscription(subscription)
    identity = device_id(value['endpoint'])
    row = session.get(PushDevice, identity)
    if row and row.owner != owner:
        raise ValueError('Dieses Gerät ist einem anderen Konto zugeordnet. Dort zuerst Push deaktivieren.')
    if row is None:
        count = session.scalar(select(func.count()).select_from(PushDevice).where(PushDevice.owner==owner, PushDevice.active.is_(True)))
        if count >= 20:
            raise ValueError('Maximal 20 aktive Geräte pro Konto.')
        session.execute(insert(PushDevice).values(id=identity, owner=owner, subscription=value,
            active=True, created_at=now(), last_error='').on_conflict_do_nothing(index_elements=['id']))
        row = session.get(PushDevice, identity)
        if row.owner != owner:
            raise ValueError('Dieses Gerät ist einem anderen Konto zugeordnet.')
    elif not row.active:
        row.created_at = now()  # No replay while the device was switched off.
    row.subscription, row.active, row.last_error = value, True, ''
    session.commit()
    return row


class DeliveryError(Exception):
    def __init__(self, code=0, retry_after=60):
        self.code, self.retry_after = code, retry_after
        super().__init__('Push-Zustellung fehlgeschlagen.')


class NoRedirectSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs['allow_redirects'] = False
        return super().request(*args, **kwargs)


def send(subscription, payload, topic):
    value = validate_subscription(subscription)
    try:
        with NoRedirectSession() as transport:
            response = webpush(value, data=json.dumps(payload,ensure_ascii=False),
                vapid_private_key=keypair(), vapid_claims={'sub': config.base_url()},
                ttl=3600, timeout=10, headers={'Urgency':'high','Topic':topic[:32]}, requests_session=transport)
        if not 200 <= response.status_code < 300:
            raise DeliveryError(response.status_code)
    except WebPushException as exc:
        response = exc.response
        code = response.status_code if response is not None else 0
        retry = response.headers.get('Retry-After','60') if response is not None else '60'
        raise DeliveryError(code, min(3600,max(60,int(retry))) if retry.isdigit() else 60) from None
    except (requests.RequestException, ValueError, OSError):
        raise DeliveryError() from None


def payload_for(client, article, event):
    return {'title': f'High Alert · {client.name}'[:100],
            'body': ' '.join(article.title.split())[:220],
            'tag': f'raute-alert-{event[:32]}',
            'url': f'/client/{client.id}/medien',
            'icon': '/static/brand/raute-favicon.png'}


def enqueue(session, at=None):
    at = at or now()
    devices = session.scalars(select(PushDevice).where(PushDevice.active.is_(True))).all()
    devices = [d for d in devices if permitted(d.owner)]
    if not devices:
        return
    earliest = max(at - MAX_AGE, min(d.created_at for d in devices))
    rows = session.execute(select(Analysis, Article, Client)
        .join(Article, Article.id==Analysis.article_id).join(Client,Client.id==Analysis.client_id)
        .where(Analysis.is_alert.is_(True), Analysis.dismissed_at.is_(None),
               Client.active.is_(True), Client.is_competitor.is_(False),
               Analysis.analyzed_at>=earliest, Article.published_at>=at-MAX_AGE,
               Article.published_at<=at).order_by(Analysis.id)).all()
    for analysis, article, client in rows:
        event = json.dumps([client.id, coverage_identity.identity(article)],default=str,ensure_ascii=False)
        for device in devices:
            if analysis.analyzed_at < device.created_at:
                continue
            identity = hashlib.sha256((device.id+event).encode()).hexdigest()
            session.execute(insert(PushDelivery).values(id=identity,device_id=device.id,analysis_id=analysis.id,
                status='pending',attempts=0,created_at=at,next_attempt_at=at,error='')
                .on_conflict_do_nothing(index_elements=['id']))
    session.commit()


def dispatch(session, *, sender=send, at=None):
    at = at or now()
    enqueue(session, at)
    # Recover an interrupted worker; stable notification tags also coalesce retries.
    session.execute(update(PushDelivery).where(PushDelivery.status=='sending',PushDelivery.lease_until<=at)
                    .values(status='pending'))
    session.commit()
    identities = session.scalars(select(PushDelivery.id).where(PushDelivery.status=='pending',
        PushDelivery.next_attempt_at<=at).order_by(PushDelivery.created_at).limit(25)).all()
    session.commit()
    for identity in identities:
        claimed = session.execute(update(PushDelivery).where(PushDelivery.id==identity,PushDelivery.status=='pending')
            .values(status='sending',lease_until=now()+dt.timedelta(minutes=2), attempts=PushDelivery.attempts+1)).rowcount
        session.commit()
        if not claimed:
            continue
        row = session.get(PushDelivery,identity)
        device = session.get(PushDevice,row.device_id)
        analysis = session.get(Analysis,row.analysis_id)
        client = session.get(Client,analysis.client_id) if analysis else None
        article = session.get(Article,analysis.article_id) if analysis else None
        if (not device or not device.active or not permitted(device.owner) or not analysis or not analysis.is_alert
                or analysis.dismissed_at or not client or not client.active or client.is_competitor
                or not article or article.published_at < at-MAX_AGE or row.created_at < device.created_at):
            row.status='skipped'
            session.commit()
            continue
        subscription, payload = dict(device.subscription), payload_for(client,article,identity)
        session.commit()  # Never hold a SQLite write transaction over the network.
        try:
            sender(subscription,payload,identity)
        except DeliveryError as exc:
            row.error = device.last_error = f'Push-Dienst nicht erreichbar ({exc.code or "Netzwerk"}).'
            if exc.code in {404,410}:
                device.active=False
                row.status='failed'
            elif (exc.code in {0,408,429} or exc.code>=500) and row.attempts < 5:
                row.status='pending'
                row.next_attempt_at=at+dt.timedelta(seconds=max(exc.retry_after,60*2**(row.attempts-1)))
            else:
                row.status='failed'
            _log.warning('Web Push delivery failed code=%s attempt=%s',exc.code,row.attempts)
        else:
            row.status='sent'
            row.sent_at=device.last_sent_at=now()
            row.error=device.last_error=''
        session.commit()


def test_device(session, device, *, sender=send):
    at=now()
    reserved=session.execute(update(PushDevice).where(PushDevice.id==device.id,
        or_(PushDevice.last_test_at.is_(None),PushDevice.last_test_at<=at-dt.timedelta(seconds=60)))
        .values(last_test_at=at)).rowcount
    subscription=dict(device.subscription)
    session.commit()
    if not reserved:
        raise ValueError('Bitte eine Minute bis zur nächsten Testnachricht warten.')
    try:
        sender(subscription,{'title':'RauteOS · Testnachricht','body':'Push für neue High Alerts ist auf diesem Gerät eingerichtet.',
                             'tag':'raute-push-test','url':'/settings#push'},'raute-push-test')
    except DeliveryError as exc:
        if exc.code in {404,410}:
            device.active=False
        device.last_error='Testnachricht konnte nicht zugestellt werden.'
        session.commit()
        raise
    device.last_sent_at=at
    device.last_error=''
    session.commit()
