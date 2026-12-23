import base64
import datetime as dt
import json
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from newspulse import config, webpush as push
from newspulse.models import Base, Client, Article, Analysis, Category, PushDevice, PushDelivery
from newspulse.web import google_auth
from newspulse.web.app import create_app, get_db


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(config,'DATABASE_PATH',tmp_path/'app.db')
    monkeypatch.setattr(config,'AUTH_USER','alice')
    monkeypatch.setattr(config,'AUTH_PASSWORD','test-password')
    monkeypatch.setattr(google_auth,'is_configured',lambda:False)
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory=sessionmaker(engine,expire_on_commit=False)
    subscription={'endpoint':'https://web.push.apple.com/test-token','keys':{'p256dh':push.public_key(),
        'auth':base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip('=')}}
    return factory,subscription


@pytest.fixture
def web(setup):
    factory,_=setup
    app=create_app()
    def database():
        with factory() as session: yield session
    app.dependency_overrides[get_db]=database
    return TestClient(app,headers={'Authorization':'Basic '+base64.b64encode(b'alice:test-password').decode()})


def add_alert(session, at, **changes):
    client=Client(name='Mandant',active=True,is_competitor=False)
    article=Article(title='Wichtige Unternehmensmeldung',url='https://publisher.example/news/'+at.isoformat(), title_hash=at.isoformat(),
        source='Publisher',published_at=at)
    session.add_all([client,article]);session.flush()
    analysis=Analysis(category=Category.KRISE,client_id=client.id,article_id=article.id,is_alert=True,is_relevant=True,
        relevance_score=9,importance_score=9,analyzed_at=at)
    for key,value in changes.items():
        setattr(client if key in {'active','is_competitor'} else analysis,key,value)
    session.add(analysis);session.commit()
    return client,article,analysis


def test_key_is_persistent_and_private(setup):
    first=push.public_key()
    assert push.public_key()==first
    assert push.key_path().stat().st_mode & 0o777==0o600


@pytest.mark.parametrize('endpoint',['http://web.push.apple.com/a','https://127.0.0.1/a',
    'https://web.push.apple.com.evil.example/a','https://web.push.apple.com:444/a',
    'https://user:pass@web.push.apple.com/a','https://evil.example/a'])
def test_arbitrary_push_destinations_rejected(setup,endpoint):
    _,sub=setup
    with pytest.raises(ValueError):push.validate_subscription({**sub,'endpoint':endpoint})


def test_subscription_and_api_ownership(setup,web):
    factory,sub=setup
    response=web.post('/api/push/subscribe',json={'subscription':sub})
    assert response.status_code==200
    identity=response.json()['id']
    with factory() as db:
        row=db.get(PushDevice,identity); first=row.created_at
    assert web.post('/api/push/subscribe',json={'subscription':sub}).status_code==200
    with factory() as db:assert db.get(PushDevice,identity).created_at==first
    with factory() as db:
        db.get(PushDevice,identity).owner='bob';db.commit()
    assert web.get('/api/push').json()['devices']==[]
    assert web.post('/api/push/unsubscribe',json={'id':identity}).status_code==404
    assert web.post('/api/push/test',json={'id':identity}).status_code==404
    assert web.post('/api/push/subscribe',json={'subscription':sub}).status_code==400


def test_auth_csrf_and_public_worker(setup,web):
    _,sub=setup
    assert web.get('/api/push',auth=('wrong','wrong')).status_code==401
    assert web.post('/api/push/subscribe',json={'subscription':sub},headers={'Origin':'https://evil.example'}).status_code==403
    response=web.get('/sw.js',auth=('wrong','wrong'))
    assert response.status_code==200
    assert response.headers['service-worker-allowed']=='/'
    assert "addEventListener('fetch'" not in response.text
    assert web.get('/manifest.webmanifest',auth=('wrong','wrong')).json()['display']=='standalone'
    assert 'href="/manifest.webmanifest"' in web.get('/login',auth=('wrong','wrong')).text


def test_new_mandate_alert_delivered_once_and_without_history(setup):
    factory,sub=setup
    with factory() as db:
        add_alert(db,push.now()-dt.timedelta(hours=1))
        device=push.subscribe(db,'alice',sub)
        at=push.now()+dt.timedelta(seconds=1)
        client,article,analysis=add_alert(db,at)
        sent=[]
        sender=lambda *args:sent.append(args)
        push.dispatch(db,at=at,sender=sender)
        push.dispatch(db,at=at+dt.timedelta(minutes=1),sender=sender)
        assert len(sent)==1
        assert sent[0][1]['title']=='High Alert · Mandant'
        assert sent[0][1]['url']==f'/client/{client.id}/medien'
        assert db.scalar(select(PushDelivery)).status=='sent'
        # Same publisher story under another URL is not sent twice.
        duplicate=Article(title=article.title,url='https://publisher.example/section/news',
                          source=article.source,published_at=article.published_at,title_hash='duplicate')
        db.add(duplicate);db.flush()
        db.add(Analysis(category=Category.KRISE,client_id=client.id,article_id=duplicate.id,is_alert=True,is_relevant=True,
                       relevance_score=9,importance_score=9,analyzed_at=at));db.commit()
        push.dispatch(db,at=at+dt.timedelta(minutes=2),sender=sender)
        assert len(sent)==1


@pytest.mark.parametrize('changes',[{'active':False},{'is_competitor':True},{'is_alert':False},
                                  {'dismissed_at':dt.datetime.now(dt.UTC)}])
def test_only_current_active_mandate_alerts(setup,changes):
    factory,sub=setup
    with factory() as db:
        push.subscribe(db,'alice',sub)
        at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at,**changes)
        sent=[];push.dispatch(db,at=at,sender=lambda *args:sent.append(args))
        assert sent==[]


def test_operator_alert_terms_are_not_dropped_by_model_relevance(setup):
    factory,sub=setup
    with factory() as db:
        push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at,is_relevant=False,importance_score=3)
        sent=[];push.dispatch(db,at=at,sender=lambda *args:sent.append(args))
        assert len(sent)==1


def test_expired_device_is_disabled_and_temporary_failure_retried(setup):
    factory,sub=setup
    with factory() as db:
        device=push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at)
        def fail(*args):raise push.DeliveryError(503)
        push.dispatch(db,at=at,sender=fail)
        row=db.scalar(select(PushDelivery));assert row.status=='pending' and row.attempts==1
        sent=[];push.dispatch(db,at=at+dt.timedelta(seconds=30),sender=lambda *a:sent.append(a))
        assert sent==[]
        def expired(*args):raise push.DeliveryError(410)
        push.dispatch(db,at=at+dt.timedelta(minutes=1),sender=expired)
        assert not device.active and row.status=='failed'


def test_ownership_revocation_and_pending_unsubscribe_stop_delivery(setup,monkeypatch):
    factory,sub=setup
    with factory() as db:
        device=push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at);push.enqueue(db,at)
        device.active=False;db.commit()
        sent=[];push.dispatch(db,at=at,sender=lambda *a:sent.append(a))
        assert sent==[]
        device.active=True;db.commit()
        monkeypatch.setattr(push,'permitted',lambda owner:False)
        push.dispatch(db,at=at,sender=lambda *a:sent.append(a))
        assert sent==[]


def test_test_notification_rate_limit(setup):
    factory,sub=setup
    with factory() as db:
        device=push.subscribe(db,'alice',sub)
        sent=[];push.test_device(db,device,sender=lambda *args:sent.append(args))
        assert len(sent)==1 and device.last_sent_at
        with pytest.raises(ValueError):push.test_device(db,device,sender=lambda *args:sent.append(args))


def test_transport_uses_library_timeout_ttl_and_no_redirects(setup,monkeypatch):
    _,sub=setup
    captured={}
    def transport(value,**kwargs):
        captured.update(kwargs)
        return type('Response',(),{'status_code':201})()
    monkeypatch.setattr(push,'webpush',transport)
    push.send(sub,{'title':'test'},'x'*64)
    assert captured['timeout']==10 and captured['ttl']==3600
    assert isinstance(captured['requests_session'],push.NoRedirectSession)
    assert len(captured['headers']['Topic'])==32
    assert 'private_key' not in json.loads(captured['data'])


def test_concurrent_first_setup_keeps_one_key(setup):
    from concurrent.futures import ThreadPoolExecutor
    push.key_path().unlink()
    with ThreadPoolExecutor(max_workers=5) as pool:
        keys=list(pool.map(lambda _:push.public_key(),range(10)))
    assert len(set(keys))==1


def test_interrupted_delivery_recovers_with_same_notification_tag(setup):
    factory,sub=setup
    with factory() as db:
        push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at);push.enqueue(db,at)
        row=db.scalar(select(PushDelivery));row.status='sending';row.lease_until=at+dt.timedelta(minutes=1);db.commit()
        sent=[];push.dispatch(db,at=at,sender=lambda *a:sent.append(a));assert not sent
        push.dispatch(db,at=at+dt.timedelta(minutes=2),sender=lambda *a:sent.append(a))
        assert len(sent)==1 and row.status=='sent'
        assert sent[0][1]['tag']=='raute-alert-'+row.id[:32]


def test_disabled_interval_is_not_replayed(setup,monkeypatch):
    factory,sub=setup
    with factory() as db:
        device=push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at);push.enqueue(db,at)
        device.active=False;db.commit()
        later=at+dt.timedelta(minutes=5)
        monkeypatch.setattr(push,'now',lambda:later)
        push.subscribe(db,'alice',sub)
        sent=[];push.dispatch(db,at=later,sender=lambda *a:sent.append(a))
        assert sent==[] and db.scalar(select(PushDelivery)).status=='skipped'


def test_stale_backfill_is_not_sent(setup):
    factory,sub=setup
    with factory() as db:
        push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        _,article,_=add_alert(db,at)
        article.published_at=at-dt.timedelta(days=3);db.commit()
        sent=[];push.dispatch(db,at=at,sender=lambda *a:sent.append(a))
        assert sent==[]


def test_removed_google_account_cannot_receive(setup,monkeypatch):
    monkeypatch.setattr(google_auth,'is_configured',lambda:True)
    monkeypatch.setattr(google_auth,'is_allowed',lambda email:False)
    factory,sub=setup
    with factory() as db:
        push.subscribe(db,'alice',sub);at=push.now()+dt.timedelta(seconds=1)
        add_alert(db,at)
        sent=[];push.dispatch(db,at=at,sender=lambda *a:sent.append(a))
        assert sent==[]
