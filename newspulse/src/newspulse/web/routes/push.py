"""Authenticated per-device opt-in; manifests and worker contain no private data."""
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import config, webpush
from ...models import PushDevice
from ..app import get_db

router=APIRouter()
_STATIC=Path(__file__).resolve().parents[1]/'static'


def owner(request):
    return (request.scope.get('user_email') or config.AUTH_USER or 'local').casefold()


class SubscriptionBody(BaseModel):
    subscription: dict


class DeviceBody(BaseModel):
    id: str = Field(pattern=r'^[a-f0-9]{64}$')


def owned(session, request, identity):
    row=session.get(PushDevice,identity)
    if row is None or row.owner != owner(request):
        raise HTTPException(404,'Geräteanmeldung nicht gefunden.')
    return row


@router.get('/manifest.webmanifest')
def manifest():
    return JSONResponse({'id':'/','name':'RauteOS','short_name':'RauteOS','lang':'de',
        'start_url':'/','scope':'/','display':'standalone','background_color':'#f5f5f4','theme_color':'#f5f5f4',
        'icons':[{'src':'/static/brand/raute-favicon.png','sizes':'192x192','type':'image/png'},
                 {'src':'/static/brand/rauteos-favicon.svg','sizes':'any','type':'image/svg+xml'}]},
        media_type='application/manifest+json')


@router.get('/sw.js')
def worker():
    return FileResponse(_STATIC/'push-worker.js',media_type='application/javascript',
        headers={'Cache-Control':'no-cache','Service-Worker-Allowed':'/'})


@router.get('/api/push')
def status(request: Request, session: Session=Depends(get_db)):
    rows=session.scalars(select(PushDevice).where(PushDevice.owner==owner(request))).all()
    return JSONResponse({'publicKey':webpush.public_key(), 'devices':[
        {'id':r.id,'active':r.active,'lastSentAt':r.last_sent_at.isoformat() if r.last_sent_at else None,
         'error':r.last_error} for r in rows]}, headers={'Cache-Control':'no-store'})


@router.post('/api/push/subscribe')
def subscribe(data: SubscriptionBody, request: Request, session: Session=Depends(get_db)):
    if len(str(data.subscription))>12000:
        raise HTTPException(400,'Geräteanmeldung zu groß.')
    try:
        row=webpush.subscribe(session,owner(request),data.subscription)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from None
    return {'id':row.id,'active':row.active}


@router.post('/api/push/unsubscribe')
def unsubscribe(data: DeviceBody, request: Request, session: Session=Depends(get_db)):
    row=owned(session,request,data.id)
    row.active=False
    session.commit()
    return {'active':False}


@router.post('/api/push/test')
def test(data: DeviceBody, request: Request, session: Session=Depends(get_db)):
    row=owned(session,request,data.id)
    if not row.active:
        raise HTTPException(409,'Push ist auf diesem Gerät nicht aktiv.')
    try:
        webpush.test_device(session,row)
    except ValueError as exc:
        raise HTTPException(429,str(exc)) from None
    except webpush.DeliveryError:
        raise HTTPException(502,'Testnachricht konnte nicht gesendet werden. Bitte erneut aktivieren oder später versuchen.') from None
    return {'accepted':True}
