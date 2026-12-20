"""Conditional, persistent clarification before an asset is written."""
import json
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from newspulse import activation, briefing
from newspulse.models import Asset, Client, OpportunityAssetRun, OpportunityWorkspace
from test_activation import db, web, path, launch, draft, reviewer, add_topic

real_review = briefing.review


@pytest.fixture(autouse=True)
def use_real_review(web, monkeypatch):
    monkeypatch.setattr(briefing, 'review', real_review)


def question(**changes):
    return dict(category='missing', question='Ab wann ist das Produkt erhältlich?',
                reason='Das Launch-Datum fehlt im Briefing.', recommendation='', guide_quote='', **changes)


def respond(questions):
    return lambda *args, **kwargs: json.dumps({'questions': questions})


def pending(web, db, questions=None):
    identity = launch(web)
    activation.run(db, identity, invoke=draft, briefing_invoke=respond(questions or [question()]), review_invoke=reviewer)
    job = db.get(OpportunityAssetRun, identity)
    assert job.status == 'clarification'
    assert job.asset_id is None
    return job


def resolve(web, job, action, answers=None, attempt=None):
    return web.post(path()+f'/briefing/{job.id}', json=dict(action=action,
        attempt=job.context.get('attempt', 0) if attempt is None else attempt, answers=answers or []))


def test_sufficient_briefing_proceeds_without_a_dialog(web, db):
    identity = launch(web)
    activation.run(db, identity, invoke=draft, briefing_invoke=respond([]), review_invoke=reviewer)
    job = db.get(OpportunityAssetRun, identity)
    assert job.status == 'complete' and job.asset_id
    assert job.context['briefing']['status'] == 'ready'
    assert web.get(path()).json()['latest']['status'] == 'complete'


def test_questions_pause_generation_and_answers_survive_reload_and_resume(web, db):
    job = pending(web, db)
    assert web.post(path(), json={'kind':'statement'}).status_code == 409
    answer = dict(id='q1', decision='answer', answer='Ab dem 15. Januar 2027.')
    saved = resolve(web, job, 'save', [answer], attempt=0)
    assert saved.status_code == 200, saved.text
    assert saved.json()['attempt'] == 1
    assert web.get(path()).json()['latest']['briefing']['answers'] == [answer]
    assert resolve(web, job, 'continue', [answer], attempt=0).status_code == 409
    resumed = resolve(web, job, 'continue', [answer], attempt=1)
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()['status'] == 'running'
    assert resolve(web, job, 'continue', [answer], attempt=1).status_code == 409
    prompts = []
    def write(prompt, **kwargs):
        prompts.append(prompt)
        return draft()
    def no_second_round(*args, **kwargs):
        raise AssertionError('An approved briefing must not ask another round')
    activation.run(db, job.id, invoke=write, briefing_invoke=no_second_round, review_invoke=reviewer)
    assert db.get(OpportunityAssetRun, job.id).status == 'complete'
    assert '15. Januar 2027' in prompts[0]
    assert 'Nutzerangaben, keine unabhängig verifizierten Fakten' in prompts[0]
    assert len(db.scalars(select(Asset)).all()) == 1
    assert db.get(Client, 1).comms_guide == 'Keine Klimaneutralität behaupten.'


def test_adoption_and_skipping_have_distinct_writer_context(web, db):
    questions = [question(), dict(category='strategy', question='Nachrichtenwert schärfen?', reason='Zielgruppe braucht konkreten Nutzen.',
        recommendation='Den Nutzen für KMU herausarbeiten.', guide_quote=''),
        dict(category='customer', question='Welche Kennzahlen sind verfügbar?', reason='Kundenangabe fehlt.', recommendation='SKIPPED_PROPOSAL', guide_quote='')]
    job = pending(web, db, questions)
    assert resolve(web, job, 'continue', [dict(id='q2', decision='adopt')]).status_code == 200
    prompts=[]
    activation.run(db, job.id, invoke=lambda p,**kw:(prompts.append(p) or draft()), review_invoke=reviewer)
    assert 'Den Nutzen für KMU herausarbeiten.' in prompts[0]
    assert 'SKIPPED_PROPOSAL' not in prompts[0]
    assert '[noch zu klären:' in prompts[0]
    assert db.get(OpportunityAssetRun, job.id).context['briefing']['answers'][0]['decision'] == 'skip'


def test_changed_guide_requires_recheck_and_preserves_prior_answers(web, db):
    job = pending(web, db)
    answer=dict(id='q1', decision='answer', answer='Ab Januar 2027')
    client=db.get(Client,1);client.comms_guide += ' Keine Superlative.';db.commit()
    response=resolve(web,job,'continue',[answer])
    assert response.status_code==409 and 'erneut' in response.text
    assert resolve(web,job,'retry',[answer]).status_code==200
    prompts=[]
    activation.run(db,job.id,invoke=lambda p,**kw:(prompts.append(p) or draft()),briefing_invoke=respond([]),review_invoke=reviewer)
    assert 'Ab Januar 2027' in prompts[0]
    assert db.get(OpportunityAssetRun,job.id).status=='complete'


def test_invalid_check_is_visible_and_requires_explicit_override(web, db):
    identity=launch(web)
    activation.run(db,identity,invoke=draft,briefing_invoke=lambda *a,**k:'not JSON')
    job=db.get(OpportunityAssetRun,identity)
    assert job.status=='clarification' and job.context['briefing']['error']
    assert not db.scalars(select(Asset)).all()
    assert resolve(web,job,'continue').status_code==200
    activation.run(db,identity,invoke=draft,review_invoke=reviewer)
    assert db.get(OpportunityAssetRun,identity).asset_id
    assert 'error' in db.get(OpportunityAssetRun,identity).context['briefing']


def test_cancel_releases_reservation_without_creating_an_asset(web, db):
    job=pending(web,db)
    assert resolve(web,job,'cancel').status_code==200
    assert db.get(OpportunityAssetRun,job.id).status=='cancelled'
    assert not db.scalars(select(Asset)).all()
    assert web.post(path(),json={'kind':'kundenmail'}).status_code==202


@pytest.mark.parametrize('answers', [
    [{'id':'invented','decision':'skip'}],
    [{'id':'q1','decision':'answer','answer':''}],
    [{'id':'q1','decision':'adopt'}],
    [{'id':'q1','decision':'skip'},{'id':'q1','decision':'skip'}],
])
def test_invalid_resolutions_do_not_start_generation(web,db,answers):
    job=pending(web,db)
    assert resolve(web,job,'continue',answers).status_code==422
    assert db.get(OpportunityAssetRun,job.id).status=='clarification'


def test_database_reserves_pending_attempt_and_other_theme_cannot_answer_it(web,db):
    job=pending(web,db)
    other=add_topic(db)
    response=web.post(f'/api/v1/clients/1/opportunities/developed/{other.context_id}/activation/briefing/{job.id}',
        json={'action':'continue','attempt':0})
    assert response.status_code==404
    db.add(OpportunityAssetRun(workspace_id=1,kind='statement',context={}))
    with pytest.raises(IntegrityError):db.commit()
    db.rollback()


def test_closed_topic_cannot_resume_but_can_discard(web,db):
    job=pending(web,db)
    workspace=db.get(OpportunityWorkspace,1);workspace.data={'workflow':{'completed_at':'2026-12-20'}};db.commit()
    assert resolve(web,job,'continue').status_code==409
    assert resolve(web,job,'cancel').status_code==200


def test_guide_conflicts_require_a_real_quote():
    context={'guide':'Keine Superlative.'}
    from types import SimpleNamespace
    angle=SimpleNamespace(subject='Launch',message='Beste Lösung',context='',thesis='')
    q=dict(category='guideline',question='Superlativ entfernen?',reason='Beste Lösung ist werblich.',recommendation='Neutral formulieren.',guide_quote='Keine Superlative.')
    assert real_review(context,'pressemitteilung',angle,invoke=respond([q]))[0]['guide_quote']=='Keine Superlative.'
    with pytest.raises(ValueError):real_review(context,'pressemitteilung',angle,invoke=respond([{**q,'guide_quote':'Erfundene Regel'}]))
    with pytest.raises(ValueError):real_review(context,'pressemitteilung',angle,invoke=respond([q]*6))


def test_resume_start_failure_keeps_answers_and_allows_retry(web,db,monkeypatch):
    from newspulse.web.routes import activation_api as api
    job=pending(web,db)
    def unavailable(*args,**kwargs):
        kwargs['release']()
        raise RuntimeError('Cannot start thread')
    monkeypatch.setattr(api,'start_or_release',unavailable)
    answer={'id':'q1','decision':'answer','answer':'Ab Januar'}
    assert resolve(web,job,'continue',[answer],attempt=0).status_code==503
    db.refresh(job)
    assert job.status=='clarification' and job.context['attempt']==0
    assert job.context['briefing']['answers']==[answer]
    monkeypatch.setattr(api,'start_or_release',lambda *args,**kwargs:None)
    assert resolve(web,job,'continue',[answer],attempt=0).status_code==200


def test_changed_context_during_analysis_requires_review_before_writing(web,db):
    identity=launch(web)
    def changed(*args,**kwargs):
        client=db.get(Client,1);client.comms_guide='Neue Tonalität';db.commit()
        return json.dumps({'questions':[]})
    activation.run(db,identity,invoke=draft,briefing_invoke=changed)
    job=db.get(OpportunityAssetRun,identity)
    assert job.status=='clarification' and 'geändert' in job.context['briefing']['error']
    assert job.asset_id is None
    assert resolve(web,job,'continue').status_code==409


def test_delayed_worker_failure_cannot_fail_a_resumed_attempt(web,db):
    from sqlalchemy.orm import sessionmaker
    from newspulse.web.routes import activation_api as api
    job=pending(web,db)
    assert resolve(web,job,'continue').status_code==200
    factory=sessionmaker(bind=db.get_bind(),expire_on_commit=False)
    api.failed(factory,job.id,attempt=0)
    db.refresh(job)
    assert job.status=='running' and job.context['attempt']==1
