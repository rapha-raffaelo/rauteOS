"""Human follow-up and review dates become stable, actionable task entries."""
import datetime as dt
from copy import deepcopy

import pytest
from sqlalchemy import select

from test_worklists import factory, session, _client_letter
from newspulse import worklists
from newspulse.models import Client, ClientAction, DismissedTaskSource, OpportunityWorkspace, Outreach, OutreachState, Task


@pytest.fixture
def planned(session):
    _client_letter(session)
    letter = session.scalar(select(Outreach))
    letter.state = OutreachState.RAUS
    letter.released_at = dt.datetime(2026, 11, 20, tzinfo=dt.UTC)
    letter.journalist = "Ada Muster"
    workspace = OpportunityWorkspace(client_id=1, context_kind="developed", context_id=letter.angle_id,
        angle_id=letter.angle_id, status="active", storyline="Banklizenz für KMU", data={"workflow": {
            "followups": {str(letter.id): {"status": "planned", "due_date": "2026-12-04", "note": "Neue Artikel prüfen"}}}})
    session.add(workspace)
    session.commit()
    return workspace, letter


def update_flow(session, workspace, **changes):
    data = deepcopy(workspace.data)
    data["workflow"].update(changes)
    workspace.data = data
    session.commit()


def sync(session):
    keys = worklists.sync_topic_reminders(session)
    session.commit()
    return keys


def test_planned_followup_is_backfilled_by_task_sync_once_without_sending(session, planned):
    workspace, letter = planned
    for _ in range(2):
        worklists.sync_decision_tasks(session, [], worklists.task_boards(session))
    task = session.scalar(select(Task))
    assert len(list(session.scalars(select(Task)))) == 1
    assert task.source_key == f"topic-followup:{workspace.id}:{letter.id}"
    assert (task.status, task.due_on, task.source_open) == ("offen", dt.date(2026, 12, 4), True)
    assert task.title == "Follow-up: Ada Muster"
    assert task.note == "Neue Artikel prüfen"
    assert task.context_href == f"/client/1/themen?kind=developed&context={workspace.context_id}&step=followup"
    assert letter.state == OutreachState.RAUS and not letter.gmail_message_id
    assert list(session.scalars(select(ClientAction))) == []


def test_sync_preserves_user_work_and_updates_the_source_date(session, planned):
    workspace, letter = planned
    sync(session)
    task = session.scalar(select(Task))
    task.title = "Redaktion persönlich kontaktieren"
    task.note = "Eigene Notiz"
    task.assignees = ["lucas"]
    task.priority = "hoch"
    worklists.set_task_status(task, "review")
    session.commit()
    update_flow(session, workspace, followups={str(letter.id): {"status": "planned", "due_date": "2026-12-08", "note": "Aktualisiert"}})
    sync(session)
    assert (task.status, task.assignees, task.priority) == ("review", ["lucas"], "hoch")
    assert (task.title, task.note) == ("Redaktion persönlich kontaktieren", "Eigene Notiz")
    assert task.due_on == dt.date(2026, 12, 8)
    worklists.set_task_status(task, "erledigt")
    session.commit()
    done_at = task.done_at
    sync(session)
    assert task.status == "erledigt" and task.done_at == done_at


@pytest.mark.parametrize("outcome", [OutreachState.ANTWORT, OutreachState.ABSAGE, OutreachState.VEROEFFENTLICHT])
def test_received_outcome_closes_stale_followup_task(session, planned, outcome):
    _, letter = planned
    sync(session)
    task = session.scalar(select(Task))
    letter.state = outcome
    session.commit()
    assert sync(session) == set()
    assert task.source_open is False and task.status == "erledigt"


@pytest.mark.parametrize("source", ["deactivated", "client_inactive", "followup_done", "followup_closed"])
def test_inactive_or_resolved_source_closes_reminder(session, planned, source):
    workspace, letter = planned
    sync(session)
    task = session.scalar(select(Task))
    if source == "deactivated":
        workspace.status = "draft"
    elif source == "client_inactive":
        session.get(Client, 1).active = False
    else:
        update_flow(session, workspace, followups={str(letter.id): {"status": source.removeprefix("followup_"), "due_date": "2026-12-04"}})
    session.commit()
    sync(session)
    assert task.source_open is False and task.status == "erledigt"


def test_completion_replaces_followup_with_review_and_reopening_resolves_review(session, planned):
    workspace, _ = planned
    sync(session)
    followup = session.scalar(select(Task))
    update_flow(session, workspace, completed_at="2026-12-03T10:00:00+00:00", review_date="2027-01-05", result="Neue Entwicklung im Januar prüfen")
    sync(session)
    review = session.scalar(select(Task).where(Task.source_kind == "wiedervorlage"))
    assert followup.source_open is False and followup.status == "erledigt"
    assert review.source_key == f"topic-wiedervorlage:{workspace.id}"
    assert review.status == "offen" and review.due_on == dt.date(2027, 1, 5)
    assert review.title == "Thema erneut prüfen: Banklizenz für KMU"
    assert review.context_href.endswith("&step=ergebnis")
    update_flow(session, workspace, completed_at=None)
    sync(session)
    assert review.source_open is False and review.status == "erledigt"


def test_reactivation_does_not_resurrect_a_task_the_user_completed(session, planned):
    workspace, _ = planned
    sync(session)
    task = session.scalar(select(Task))
    worklists.set_task_status(task, "erledigt")
    task.assignees = ["lucas"]
    workspace.status = "draft"
    session.commit()
    sync(session)
    workspace.status = "active"
    session.commit()
    sync(session)
    assert task.source_open is True and task.status == "erledigt" and task.assignees == ["lucas"]


def test_deleted_reminder_stays_deleted_and_missing_or_invalid_dates_are_ignored(session, planned):
    workspace, letter = planned
    sync(session)
    task = session.scalar(select(Task))
    session.add(DismissedTaskSource(source_key=task.source_key))
    session.delete(task)
    session.commit()
    assert sync(session) == set()
    assert list(session.scalars(select(Task))) == []
    update_flow(session, workspace, completed_at="2026-12-03T10:00:00+00:00", review_date="not-a-date")
    assert sync(session) == set()
    update_flow(session, workspace, review_date=None)
    assert sync(session) == set()


def test_followup_cannot_reference_an_unsent_or_foreign_letter(session, planned):
    workspace, letter = planned
    letter.released_at = None
    session.commit()
    assert sync(session) == set()
    letter.released_at = dt.datetime.now(dt.UTC)
    letter.client_id = 2
    session.commit()
    assert sync(session) == set()
    assert list(session.scalars(select(Task))) == []
