"""Only assets a person works on get a card on "Offene Entscheidungen".

RauteOS prepares a press release for every new topic. Each of those drafts used
to become a card, so Qonto alone had 243 open cards nobody had asked for.
"""
import datetime as dt

import pytest
from sqlalchemy import select

from test_worklists import factory, session  # noqa: F401
from newspulse import worklists
from newspulse.models import Angle, Asset, Task

T = dt.datetime(2026, 12, 20, tzinfo=dt.UTC)


def _asset(session, **fields):
    angle = Angle(client_id=1, generated_at=T, subject="Impuls", message="m", context="k")
    session.add(angle)
    session.flush()
    row = Asset(client_id=1, angle_id=angle.id, kind="pressemitteilung", generated_at=T,
                title="Qonto ordnet ein", body="Text", **fields)
    session.add(row)
    session.commit()
    return row


def _sync(session):
    worklists.sync_decision_tasks(session, [], worklists.task_boards(session))


def _card(session, row):
    return session.scalar(select(Task).where(Task.source_key == f"asset:{row.id}"))


def test_an_automatic_draft_nobody_touched_gets_no_card(session):
    row = _asset(session)
    _sync(session)
    assert _card(session, row) is None


@pytest.mark.parametrize("fields", [
    {"independent_draft": True},
    {"edited_at": T},
    {"released_at": T, "released_by": "Lucas"},
])
def test_a_draft_someone_ordered_edited_or_released_gets_its_card(session, fields):
    row = _asset(session, **fields)
    _sync(session)
    card = _card(session, row)
    assert card is not None and card.status == "offen" and card.source_open


def test_an_old_untouched_card_of_an_automatic_draft_disappears(session):
    row = _asset(session)
    worklists.asset_task(session, row)  # the card the old sync made
    session.commit()
    _sync(session)
    assert _card(session, row) is not None  # hidden without erasing its history
    assert worklists.tasks(session, include_archived=True) == []


@pytest.mark.parametrize("change", [
    {"status": "in_arbeit"}, {"assignees": ["lucas"]}, {"due_on": dt.date(2026, 12, 23)},
    {"favorite": True}, {"priority": "hoch"}, {"note": "Mit Kunde besprechen"},
])
def test_card_metadata_alone_does_not_make_an_automatic_draft_a_task(session, change):
    row = _asset(session)
    card = worklists.asset_task(session, row)
    for key, value in change.items():
        setattr(card, key, value)
    session.commit()
    _sync(session)
    kept = _card(session, row)
    assert kept is not None  # preserve assignments and notes
    assert worklists.tasks(session, include_archived=True) == []
    assert worklists.open_tasks(session) == []
    from types import SimpleNamespace
    from newspulse.web.react_pages import _tasks_open
    assert _tasks_open(SimpleNamespace(state=SimpleNamespace(db=session))) == 0


def test_a_dismissed_topics_automatic_draft_loses_its_card(session):
    row = _asset(session, independent_draft=True)
    _sync(session)
    assert _card(session, row) is not None
    session.get(Angle, row.angle_id).dismissed_at = T
    session.commit()
    _sync(session)
    assert worklists.tasks(session, include_archived=True) == []


def test_editing_an_automatic_draft_brings_its_card(session):
    row = _asset(session)
    _sync(session)
    assert _card(session, row) is None
    row.edited_at = T
    session.commit()
    _sync(session)
    assert _card(session, row) is not None


def test_automatic_pitch_does_not_create_approval_until_requested(session):
    from newspulse import desk
    from newspulse.models import Outreach
    asset = _asset(session)
    pitch = Outreach(client_id=1, angle_id=asset.angle_id, subject='Automatischer Vorschlag', message='Text')
    session.add(pitch)
    session.commit()
    assert desk.open_decisions(session) == []
    _sync(session)
    assert worklists.open_tasks(session) == []
    manual = Task(title='Unsere Aufgabe', status='offen', priority='mittel')
    session.add(manual)
    session.commit()
    assert [t.title for t in worklists.open_tasks(session)] == ['Unsere Aufgabe']
    pitch.independent_draft = True
    session.commit()
    decisions = desk.open_decisions(session)
    assert [d.title for d in decisions] == ['Automatischer Vorschlag']
    worklists.sync_decision_tasks(session, decisions, worklists.task_boards(session))
    assert {t.title for t in worklists.open_tasks(session)} == {'Unsere Aufgabe', 'Automatischer Vorschlag'}
