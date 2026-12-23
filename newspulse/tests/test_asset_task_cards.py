"""Which texts count as work somebody did, and that none of them is a task."""
import datetime as dt

import pytest

from test_worklists import factory, session  # noqa: F401
from newspulse import desk, worklists
from newspulse.models import Angle, Asset, Outreach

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


@pytest.mark.parametrize("fields, developed", [
    ({}, False), ({"independent_draft": True}, True), ({"edited_at": T}, True),
    ({"released_at": T, "released_by": "Lucas"}, True),
])
def test_only_ordered_edited_or_released_drafts_are_developed(session, fields, developed):
    row = _asset(session, **fields)
    assert (f"asset:{row.id}" in worklists.developed_text_keys(session)) is developed


def test_a_dismissed_topics_draft_is_not_developed(session):
    row = _asset(session, independent_draft=True)
    session.get(Angle, row.angle_id).dismissed_at = T
    session.commit()
    assert worklists.developed_text_keys(session) == set()


@pytest.mark.parametrize("change", [
    {}, {"status": "in_arbeit"}, {"assignees": ["lucas"]}, {"due_on": dt.date(2026, 12, 23)}, {"favorite": True},
])
def test_a_texts_stage_is_kept_but_never_a_task(session, change):
    row = _asset(session, independent_draft=True)
    stage = worklists.asset_task(session, row)
    for key, value in change.items():
        setattr(stage, key, value)
    session.commit()

    assert worklists.find_asset_task(session, row) is stage
    assert worklists.tasks(session, include_archived=True) == []
    from types import SimpleNamespace
    from newspulse.web.react_pages import _tasks_open
    assert _tasks_open(SimpleNamespace(state=SimpleNamespace(db=session))) == 0


def test_automatic_pitch_does_not_create_approval_until_requested(session):
    asset = _asset(session)
    pitch = Outreach(client_id=1, angle_id=asset.angle_id, subject="Automatischer Vorschlag", message="Text")
    session.add(pitch)
    session.commit()
    assert desk.open_decisions(session) == []
    pitch.independent_draft = True
    session.commit()
    assert [d.title for d in desk.open_decisions(session)] == ["Automatischer Vorschlag"]
