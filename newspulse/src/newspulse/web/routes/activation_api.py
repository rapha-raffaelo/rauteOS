"""Create or review drafts in an opportunity; never sends a message."""
import datetime as dt
from types import SimpleNamespace
from sqlalchemy.orm.exc import StaleDataError
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,HTTPException,Response
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select,update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session,sessionmaker
from ... import activation,briefing,asset_evidence,assets,prose,workspaces
from ...models import Angle,Client,Asset,OpportunityAssetRun,OpportunityEvent,OpportunityWorkspace,Outreach
from ..app import get_db
from ..mandates import mandate_or_404
from ..spawn import start_or_release

router=APIRouter(prefix='/api/v1/clients/{client_id}/opportunities/{kind}/{identity}/activation',tags=['activation'])
Kind=Literal['detected','developed']


class DraftInput(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    kind:str=Field(max_length=40)
    contact_id:int|None=Field(default=None,gt=0)
    instruction:str=Field(default='',max_length=5000)
    topic_ids:list[Annotated[int,Field(gt=0)]]|None=Field(default=None,min_length=1,max_length=1)


class TextInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    digest:str=Field(min_length=64,max_length=64)
    title:str=Field(max_length=1000)
    body:str=Field(min_length=1,max_length=40000)


def workspace_or_404(session,client_id,kind,identity):
    mandate_or_404(session,client_id)
    if workspaces.anchor(session,client_id,kind,identity) is None:raise HTTPException(404,'Gelegenheit nicht gefunden.')
    row=workspaces.stored(session,client_id,kind,identity)
    if row is None:raise HTTPException(409,'Bitte zuerst Storyline und Auswahl im Workspace speichern.')
    return row


def failed(factory,identity,attempt=None):
    with factory() as session:
        job=session.get(OpportunityAssetRun,identity)
        if job is None or (attempt is not None and job.context.get('attempt',0)!=attempt):return
        session.execute(update(OpportunityAssetRun).where(OpportunityAssetRun.id==identity,
            OpportunityAssetRun.status=='running',OpportunityAssetRun.context==job.context)
            .values(status='failed',finished_at=dt.datetime.now(dt.UTC),note='Der Arbeitsschritt konnte nicht abgeschlossen werden. Vorhandene Texte bleiben erhalten.'))
        session.commit()


def worker(factory,identity,attempt=0):
    try:
        with factory() as session:
            job=session.get(OpportunityAssetRun,identity)
            if job is None or job.context.get('attempt',0)!=attempt:return
            activation.run(session,identity)
    except Exception:failed(factory,identity,attempt)


def launch(session,workspace,kind,context,*,asset_id=None,outreach_id=None):
    now=dt.datetime.now(dt.UTC)
    if session.scalar(select(OpportunityAssetRun.id).where(OpportunityAssetRun.workspace_id==workspace.id,
            OpportunityAssetRun.status=='clarification')):
        raise HTTPException(409,'Für dieses Thema ist eine Briefing-Klärung offen. Bitte fortsetzen oder verwerfen.')
    if context.get('operation','generate') != 'check':
        context={**context,'attempt':0,'briefing':dict(status='checking',questions=[],answers=[])}
    session.execute(update(OpportunityAssetRun).where(OpportunityAssetRun.workspace_id==workspace.id,
        OpportunityAssetRun.status=='running',OpportunityAssetRun.started_at<now-dt.timedelta(minutes=20))
        .values(status='failed',finished_at=now,note='Arbeitsschritt unterbrochen oder Zeitlimit überschritten.'))
    job=OpportunityAssetRun(workspace_id=workspace.id,kind=kind,context=context,asset_id=asset_id,outreach_id=outreach_id)
    session.add(job)
    try:session.commit()
    except IntegrityError:
        session.rollback();raise HTTPException(409,'Für diese Gelegenheit läuft bereits ein Arbeitsschritt.')
    identity=job.id
    factory=sessionmaker(bind=session.get_bind(),expire_on_commit=False)
    try:start_or_release(worker,args=(factory,identity,0),name=f'opportunity-asset-{identity}',release=lambda:failed(factory,identity,0))
    except RuntimeError:raise HTTPException(503,'Arbeitsschritt konnte nicht gestartet werden.')
    return activation.run_data(job)


@router.get('')
def read(client_id:int,kind:Kind,identity:int,response:Response,session:Session=Depends(get_db)):
    workspace=workspace_or_404(session,client_id,kind,identity)
    response.headers['Cache-Control']='no-store'
    return activation.read(session,workspace)


@router.post('',status_code=202)
def generate(client_id:int,kind:Kind,identity:int,body:DraftInput,session:Session=Depends(get_db)):
    workspace=workspace_or_404(session,client_id,kind,identity)
    anchor=workspaces.anchor(session,client_id,kind,identity)
    if workspaces.ended(anchor,kind,dt.datetime.now(dt.UTC),active=workspace.status=='active'):raise HTTPException(409,'Gelegenheit ist abgeschlossen.')
    if (workspace.data or {}).get('workflow',{}).get('deactivated_at'):raise HTTPException(409,'Das Thema ist deaktiviert. Bitte zuerst wieder aktivieren.')
    if (workspace.data or {}).get('workflow',{}).get('completed_at'):raise HTTPException(409,'Das Thema ist abgeschlossen. Bitte zuerst wieder öffnen.')
    if body.kind not in dict(activation.FORMATS):raise HTTPException(422,'Unbekanntes Format.')
    if workspace.angle_id is None:raise HTTPException(409,'Bitte die Gelegenheit zuerst aktivieren.')
    if body.kind=='custom' and not body.instruction:raise HTTPException(422,'Bitte den eigenen Auftrag beschreiben.')
    if body.kind in {'interviewangebot','interview_briefing'} and not body.contact_id:
        raise HTTPException(422,'Bitte einen ausgewählten Journalisten angeben.')
    if body.contact_id and body.contact_id not in workspace.contact_ids:
        raise HTTPException(422,'Journalist ist nicht im Workspace ausgewählt.')
    if body.contact_id and body.kind not in {'pitch','interviewangebot','interview_briefing'}:
        raise HTTPException(422,'Dieses Format hat keinen Journalisten als Empfänger.')
    try:context,target=activation.context_for(session,workspace,contact_id=body.contact_id,instruction=body.instruction,topic_ids=body.topic_ids,require_active_topics=True)
    except ValueError as exc:raise HTTPException(422,str(exc))
    if body.kind!='pitch':
        fmt=assets.workspace_format(body.kind)
        ready=assets.requirements_met(session,fmt,session.get(Client,client_id),activation.topic_angle(session,workspace,context['topic_ids']),
            facts=activation.writing_facts(session,workspace,context),target=target)
        if not ready.ok:raise HTTPException(422,ready.reason)
    return launch(session,workspace,body.kind,{**body.model_dump(),'topic_ids':context['topic_ids']})


@router.post('/briefing/{run_id}')
def resolve_briefing(client_id:int,kind:Kind,identity:int,run_id:int,body:briefing.Resolution,
                     session:Session=Depends(get_db)):
    workspace=workspace_or_404(session,client_id,kind,identity)
    job=session.get(OpportunityAssetRun,run_id)
    if job is None or job.workspace_id!=workspace.id:
        raise HTTPException(404,'Briefing-Prüfung nicht gefunden.')
    if job.status!='clarification' or job.context.get('attempt',0)!=body.attempt:
        raise HTTPException(409,'Diese Briefing-Klärung wurde inzwischen geändert. Bitte neu laden.')
    previous=dict(job.context)
    check=dict(previous.get('briefing') or {})
    try:
        answers=briefing.answers_for(check.get('questions',[]),body.answers,allow_partial=body.action!='continue')
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    status='clarification'
    context={**previous,'attempt':body.attempt+1,'briefing':{**check,'answers':answers}}
    note=job.note
    if body.action=='cancel':
        status='cancelled';note='Erstellung verworfen. Es wurde kein Asset erstellt.'
    elif body.action in {'continue','retry'}:
        try:
            current,_=activation.context_for(session,workspace,contact_id=previous.get('contact_id'),
                instruction=previous.get('instruction',''),topic_ids=previous.get('topic_ids'),require_active_topics=True)
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from exc
        if body.action=='continue' and current['fingerprint']!=check.get('fingerprint'):
            raise HTTPException(409,'Thema, Profil oder Guide wurden geändert. Bitte die Briefing-Prüfung erneut starten.')
        context['briefing']={**check,'answers':answers,
            'status':'approved' if body.action=='continue' else 'checking'}
        status='running';note=''
    stmt=update(OpportunityAssetRun).where(OpportunityAssetRun.id==job.id,
        OpportunityAssetRun.status=='clarification',OpportunityAssetRun.context==previous).values(
        status=status,context=context,note=note,
        **({'started_at':dt.datetime.now(dt.UTC)} if status=='running' else {}))
    if not session.execute(stmt).rowcount:
        session.rollback()
        raise HTTPException(409,'Diese Briefing-Klärung wurde inzwischen geändert. Bitte neu laden.')
    session.commit()
    if status=='running':
        factory=sessionmaker(bind=session.get_bind(),expire_on_commit=False)
        def release_resume():
            # No thread was started. Keep the answers and the editor's version
            # so the person can retry without losing this clarification round.
            session.execute(update(OpportunityAssetRun).where(OpportunityAssetRun.id==job.id,
                OpportunityAssetRun.status=='running',OpportunityAssetRun.context==context).values(
                status='clarification',context={**previous,'briefing':{**check,'answers':answers}},note='Start fehlgeschlagen. Bitte erneut fortsetzen.'))
            session.commit()
        try:
            start_or_release(worker,args=(factory,job.id,body.attempt+1),name=f'opportunity-asset-{job.id}',release=release_resume)
        except RuntimeError:
            raise HTTPException(503,'Die Erstellung konnte nicht gestartet werden. Deine Antworten bleiben gespeichert.')
    session.refresh(job)
    return activation.run_data(job)


def linked_text(session,workspace,text_type,text_id):
    column=OpportunityAssetRun.asset_id if text_type=='asset' else OpportunityAssetRun.outreach_id
    job=session.scalar(select(OpportunityAssetRun).where(OpportunityAssetRun.workspace_id==workspace.id,column==text_id)
                       .order_by(OpportunityAssetRun.id.desc()).limit(1))
    row=activation.text_row(session,job) if job else None
    if row is None and workspace.angle_id:
        row=session.get(Asset if text_type=='asset' else Outreach,text_id)
        if row is not None and row.client_id==workspace.client_id and row.angle_id==workspace.angle_id:
            job=SimpleNamespace(kind=row.kind if text_type=='asset' else 'pitch',context={'contact_id':getattr(row,'contact_id',None)})
        else:row=None
    if row is None or row.client_id!=workspace.client_id or row.angle_id!=workspace.angle_id:raise HTTPException(404,'Text nicht gefunden.')
    return job,row


@router.post('/{text_type}/{text_id}/check',status_code=202)
def recheck(client_id:int,kind:Kind,identity:int,text_type:Literal['asset','outreach'],text_id:int,session:Session=Depends(get_db)):
    workspace=workspace_or_404(session,client_id,kind,identity)
    if (workspace.data or {}).get('workflow',{}).get('deactivated_at'):raise HTTPException(409,'Das Thema ist deaktiviert. Bitte zuerst wieder aktivieren.')
    if (workspace.data or {}).get('workflow',{}).get('completed_at'):raise HTTPException(409,'Das Thema ist abgeschlossen. Bitte zuerst wieder öffnen.')
    previous,row=linked_text(session,workspace,text_type,text_id)
    if row.released_at:raise HTTPException(409,'Ein freigegebener Text ist unveränderlich.')
    return launch(session,workspace,previous.kind,dict(operation='check',contact_id=previous.context.get('contact_id'),topic_ids=previous.context.get('topic_ids')),
        asset_id=row.id if text_type=='asset' else None,outreach_id=row.id if text_type=='outreach' else None)


@router.put('/{text_type}/{text_id}')
def edit(client_id:int,kind:Kind,identity:int,text_type:Literal['asset','outreach'],text_id:int,body:TextInput,session:Session=Depends(get_db)):
    workspace=workspace_or_404(session,client_id,kind,identity)
    if (workspace.data or {}).get('workflow',{}).get('deactivated_at'):raise HTTPException(409,'Das Thema ist deaktiviert. Bitte zuerst wieder aktivieren.')
    if (workspace.data or {}).get('workflow',{}).get('completed_at'):raise HTTPException(409,'Das Thema ist abgeschlossen. Bitte zuerst wieder öffnen.')
    previous,row=linked_text(session,workspace,text_type,text_id)
    if row.released_at:raise HTTPException(409,'Ein freigegebener Text ist unveränderlich.')
    if text_type=='outreach' and (workspace.data or {}).get('workflow',{}).get('sending',{}).get(str(row.id)):
        raise HTTPException(409,'Ein Versand wurde bereits gestartet. Text ist gesperrt.')
    workspace.revision += 1
    try:
        session.flush()
    except StaleDataError:
        session.rollback()
        raise HTTPException(409,'Das Thema wurde inzwischen geändert. Bitte neu laden.')
    title,content=activation.text_parts(row)
    if asset_evidence.digest(title,content)!=body.digest:raise HTTPException(409,'Text wurde inzwischen geändert. Neu laden und vergleichen.')
    # Compare both text columns in the UPDATE, so a concurrently finishing
    # writer cannot be overwritten after a stale in-memory comparison.
    if text_type=='asset':
        stmt=update(Asset).where(Asset.id==row.id,Asset.title==title,Asset.body==content,Asset.released_at.is_(None)).values(
            title=prose.plain(body.title),body=prose.plain(body.body),edited_at=dt.datetime.now(dt.UTC),review='',reviewed_by='',guide_review='',guide_reviewed_by='')
    else:
        stmt=update(Outreach).where(Outreach.id==row.id,Outreach.subject==title,Outreach.message==content,Outreach.released_at.is_(None)).values(
            subject=prose.plain(body.title),message=prose.plain(body.body),independent_draft=True,client_ok_at=None,client_ok_by='',review='',reviewed_by='',guide_review=[],guide_reviewed_by='')
    if session.execute(stmt.execution_options(synchronize_session=False)).rowcount!=1:
        session.rollback();raise HTTPException(409,'Text wurde inzwischen geändert. Neu laden und vergleichen.')
    session.add(OpportunityEvent(workspace_id=workspace.id,kind='text_edited',detail=dict(type=text_type,id=text_id)))
    session.commit();session.expire_all()
    return activation.read(session,workspace)


class StageInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    stage: Literal['offen','in_arbeit','review','erledigt']

@router.put('/{text_type}/{text_id}/stage')
def set_stage(client_id:int,kind:Kind,identity:int,text_type:Literal['asset','outreach'],text_id:int,body:StageInput,session:Session=Depends(get_db)):
    from ... import worklists
    from ...models import DismissedTaskSource
    workspace=workspace_or_404(session,client_id,kind,identity)
    _,row=linked_text(session,workspace,text_type,text_id)
    ignored=session.get(DismissedTaskSource,f'{text_type}:{row.id}')
    if ignored is not None:
        session.delete(ignored)
        session.flush()
    task=worklists.asset_task(session,row,text_type)
    worklists.set_task_status(task,body.stage)
    session.commit()
    return activation.read(session,workspace)

class DeleteInput(BaseModel):
    digest: str = Field(min_length=64,max_length=64)

@router.delete('/{text_type}/{text_id}')
def delete_text(client_id:int,kind:Kind,identity:int,text_type:Literal['asset','outreach'],text_id:int,body:DeleteInput,session:Session=Depends(get_db)):
    from ...models import Task
    workspace=workspace_or_404(session,client_id,kind,identity)
    _,row=linked_text(session,workspace,text_type,text_id)
    if session.scalar(select(OpportunityAssetRun.id).where(OpportunityAssetRun.workspace_id==workspace.id,OpportunityAssetRun.status=='running')):
        raise HTTPException(409,'Für dieses Thema läuft noch ein Arbeitsschritt. Bitte danach löschen.')
    if text_type=='outreach' and (workspace.data or {}).get('workflow',{}).get('sending',{}).get(str(row.id)):
        raise HTTPException(409,'Versand läuft oder ist noch ungeklärt. Bitte zuerst den Versandstatus klären.')
    if asset_evidence.digest(*activation.text_parts(row))!=body.digest:
        raise HTTPException(409,'Der Text wurde inzwischen geändert. Bitte neu laden.')
    task=session.scalar(select(Task).where(Task.source_key==f'{text_type}:{row.id}'))
    column=OpportunityAssetRun.asset_id if text_type=='asset' else OpportunityAssetRun.outreach_id
    jobs=list(session.scalars(select(OpportunityAssetRun).where(column==row.id)))
    workspace.revision += 1
    try:
        session.flush()
    except StaleDataError:
        session.rollback()
        raise HTTPException(409,'Das Thema wurde inzwischen geändert. Bitte neu laden.')
    if task is not None: session.delete(task)
    for job in jobs: session.delete(job)
    session.delete(row)
    session.commit()
    session.expire_all()
    return activation.read(session,workspace)
