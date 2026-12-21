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
    assert _card(session, row) is None


@pytest.mark.parametrize("change", [
    {"status": "in_arbeit"}, {"assignees": ["lucas"]}, {"due_on": dt.date(2026, 12, 23)},
    {"favorite": True}, {"priority": "hoch"}, {"note": "Mit Kunde besprechen"},
])
def test_a_card_someone_worked_with_stays_even_for_an_automatic_draft(session, change):
    row = _asset(session)
    card = worklists.asset_task(session, row)
    for key, value in change.items():
        setattr(card, key, value)
    session.commit()
    _sync(session)
    kept = _card(session, row)
    assert kept is not None and kept.source_open and kept.status != "erledigt"


def test_a_dismissed_topics_automatic_draft_loses_its_card(session):
    row = _asset(session, independent_draft=True)
    _sync(session)
    assert _card(session, row) is not None
    session.get(Angle, row.angle_id).dismissed_at = T
    session.commit()
    _sync(session)
    assert _card(session, row) is None


def test_editing_an_automatic_draft_brings_its_card(session):
    row = _asset(session)
    _sync(session)
    assert _card(session, row) is None
    row.edited_at = T
    session.commit()
    _sync(session)
    assert _card(session, row) is not None
