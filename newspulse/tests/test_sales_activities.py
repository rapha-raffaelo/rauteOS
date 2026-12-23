"""CRM follow-ups share real tasks; meetings retain their own history."""
import datetime as dt
import json
import re

import pytest
from sqlalchemy import select

from test_worklists import factory, session, web
from newspulse import worklists
from newspulse.models import Deal, DealMeeting, Task


def page(web):
    return json.loads(re.search(r'<script id="react-page-data" type="application/json">(.*?)</script>', web.get('/sales').text, re.S)[1])


def deal(session, company="Example"):
    return worklists.save_deal(session, {"company": company})


def test_reminder_is_shared_with_tasks_and_completion_survives_sync(web, session):
    d = deal(session)
    url = f'/sales/{d.id}/reminders'
    response = web.post(url, data={'title': 'Nachfassen', 'due_on': '2026-12-19', 'assignees': 'lucas'}, follow_redirects=False)
    assert response.status_code == 303
    task = session.scalar(select(Task))
    assert task.deal_id == d.id
    assert task.context_href == f'/sales#deal-{d.id}'
    assert task.assignees == ['lucas']
    assert task in worklists.overdue_for(session, 'lucas', today=dt.date(2026, 12, 20))
    assert not worklists.overdue_for(session, 'raphael', today=dt.date(2026, 12, 20))
    web.post(f'/aufgaben/{task.id}', data={'status': 'erledigt'}, follow_redirects=False)
    worklists.sync_topic_reminders(session)
    session.refresh(task)
    assert task.status == 'erledigt'
    assert page(web)['pipeline'][0]['deals'][0]['reminders'][0]['status'] == 'erledigt'
    web.post(f'{url}/{task.id}', data={'title': 'Neuer Versuch', 'due_on': '2027-01-04', 'assignees': 'raphael', 'status': 'offen'}, follow_redirects=False)
    session.refresh(task)
    assert (task.title, task.assignees, task.status) == ('Neuer Versuch', ['raphael'], 'offen')
    assert len(session.scalars(select(Task)).all()) == 1


def test_meeting_time_history_edit_and_cascade(web, session):
    d = deal(session)
    url = f'/sales/{d.id}/meetings'
    values = {'title': 'Erstgespräch', 'starts_at': '2026-12-23T14:30', 'participants': 'Lucas, Thomas', 'location': 'Zürich', 'note': 'Angebot besprechen'}
    assert web.post(url, data=values, follow_redirects=False).status_code == 303
    meeting = session.scalar(select(DealMeeting))
    assert meeting.starts_at == dt.datetime(2026, 12, 23, 13, 30, tzinfo=dt.UTC)
    assert page(web)['pipeline'][0]['deals'][0]['meetings'][0]['starts_at'] == '2026-12-23T14:30'
    assert web.post(f'{url}/{meeting.id}', data=dict(values, status='erledigt', note='Angebot folgt'), follow_redirects=False).status_code == 303
    session.refresh(meeting)
    assert (meeting.status, meeting.note) == ('erledigt', 'Angebot folgt')
    web.post(f'/sales/{d.id}/reminders', data={'title': 'Angebot senden', 'due_on': '2026-12-24', 'assignees': 'lucas'}, follow_redirects=False)
    web.post(f'/sales/{d.id}/delete', follow_redirects=False)
    session.expire_all()
    assert session.scalar(select(Task)) is None
    assert session.scalar(select(DealMeeting)) is None


@pytest.mark.parametrize('kind,values', [
    ('reminders', {'title': 'Follow-up', 'due_on': '', 'assignees': 'lucas'}),
    ('reminders', {'title': 'Follow-up', 'due_on': '2026-12-23', 'assignees': 'unknown'}),
    ('reminders', {'title': 'Follow-up', 'due_on': '2026-12-23'}),
    ('meetings', {'title': 'Call', 'starts_at': '2026-03-29T02:30'}),
    ('meetings', {'title': 'Call', 'starts_at': 'invalid'}),
    ('meetings', {'title': 'Call', 'starts_at': '2026-12-23T14:30', 'status': 'unknown'}),
])
def test_invalid_activity_keeps_draft_without_writing(web, session, kind, values):
    d = deal(session)
    response = web.post(f'/sales/{d.id}/{kind}', data=values)
    assert response.status_code == 200
    assert 'activity_draft' in response.text and values['title'] in response.text
    assert session.scalar(select(Task)) is None
    assert session.scalar(select(DealMeeting)) is None


@pytest.mark.parametrize('kind', ['reminders', 'meetings'])
def test_activity_cannot_be_edited_or_deleted_through_other_deal(web, session, kind):
    d, other = deal(session), deal(session, 'Other')
    values = {'title': 'Call', 'starts_at': '2026-12-23T14:30', 'due_on': '2026-12-23', 'assignees': 'lucas'}
    web.post(f'/sales/{d.id}/{kind}', data=values, follow_redirects=False)
    row = session.scalar(select(Task if kind == 'reminders' else DealMeeting))
    url = f'/sales/{other.id}/{kind}/{row.id}'
    assert web.post(url, data=values).status_code == 404
    assert web.post(url + '/delete').status_code == 404
    assert web.post(f'/sales/{d.id}/{kind}/{row.id}/delete', follow_redirects=False).status_code == 303
    row_id = row.id
    session.expire_all()
    assert session.get(type(row), row_id) is None


def test_drag_drop_phase_updates_are_confirmed_as_json(web, session):
    d = deal(session)
    response = web.post(f'/sales/{d.id}', data={'stage':'gewonnen'}, headers={'Accept':'application/json'})
    assert response.status_code == 200
    assert response.json() == {'id':d.id,'stage':'gewonnen'}
    session.refresh(d)
    assert d.closed_at is not None
    bad = web.post(f'/sales/{d.id}', data={'stage':'unknown'}, headers={'Accept':'application/json'})
    assert bad.status_code == 422 and bad.json()['error']
    session.refresh(d)
    assert d.stage == 'gewonnen'


def test_invalid_deal_edit_restores_existing_deal_draft(web, session):
    d = deal(session)
    response = web.post(f'/sales/{d.id}', data={'company': 'Changed', 'stage': 'lead', 'next_step_on': '2027-02-31'})
    payload = json.loads(re.search(r'<script id="react-page-data" type="application/json">(.*?)</script>', response.text, re.S)[1])
    assert payload['editing_deal_id'] == d.id
    assert payload['draft']['company'] == 'Changed'
    assert payload['draft']['next_step_on'] == '2027-02-31'
    session.refresh(d)
    assert d.company == 'Example'
