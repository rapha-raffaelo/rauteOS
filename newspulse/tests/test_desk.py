"""The Desk: what the agency owes, what it delivered, what needs deciding.

"Wenn wir morgens ins System gehen, brauchen wir keinen Newsfeed oder eine
Artikelliste, sondern ein echtes Arbeitsdashboard."

The figures on this page get quoted in client meetings, which is the whole
reason these tests are specific about three things that would otherwise be
plausible-looking and wrong: a draft counted as a delivery, a mandate with no
contract figure drawn as on target, and an action logged in the quarter somebody
remembered it rather than the quarter it happened in.
"""

from __future__ import annotations

from react_render import rendered

import datetime as dt
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from newspulse import desk
from newspulse.models import (
    Angle,
    Article,
    Asset,
    AssetKind,
    Base,
    Client,
    ClientAction,
    Crisis,
    OpportunityWorkspace,
    Outreach,
    OutreachState,
    Report,
    ReportState,
)
from newspulse.web.app import create_app, get_db

# Mid-quarter and mid-month, so a test can move a row either side of a boundary
# without also crossing the other one.
_NOW = dt.datetime(2026, 8, 20, 9, 0, tzinfo=dt.UTC)


@pytest.fixture
def factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def session(factory):
    with factory() as open_session:
        yield open_session


@pytest.fixture
def web(factory):
    app = create_app()

    def _override():
        open_session = factory()
        try:
            yield open_session
        finally:
            open_session.close()

    app.dependency_overrides[get_db] = _override
    return TestClient(app)


def _mandate(session, name="Qonto", **over) -> Client:
    client = Client(
        name=name,
        aliases=[],
        keywords=[],
        alert_topics=[],
        **over,
    )
    session.add(client)
    session.commit()
    return client


def _angle(session, client) -> Angle:
    row = Angle(
        client_id=client.id, generated_at=_NOW, subject="Impuls", message="m", context="k"
    )
    session.add(row)
    session.commit()
    return row


def _letter(session, client, angle, *, released_at=None, state=OutreachState.ENTWURF, **over):
    row = Outreach(
        angle_id=angle.id,
        client_id=client.id,
        independent_draft=over.pop("independent_draft", True),
        subject=over.pop("subject", "Ein Anschreiben"),
        message="x",
        generated_at=_NOW - dt.timedelta(days=1),
        state=state,
        released_at=released_at,
        **over,
    )
    session.add(row)
    session.commit()
    return row


# --- What counts as delivered -------------------------------------------------------


def test_a_released_artefact_is_an_action_and_a_draft_is_not(session):
    """``released_at``, never ``generated_at``. The tool drafts far more than the
    agency sends, and counting drafts would report work that never happened — in
    the number a client conversation starts from."""
    client = _mandate(session)
    angle = _angle(session, client)
    _letter(session, client, angle, released_at=_NOW - dt.timedelta(days=2), state=OutreachState.RAUS)
    _letter(session, client, angle)  # drafted, never released

    board = desk.build(session, now=_NOW)

    assert board.rows[0].actions_month.released == 1


def test_all_three_kinds_of_delivery_count(session):
    """A letter, a text and a report are three different things the agency
    delivers, and the contract does not distinguish them."""
    client = _mandate(session)
    angle = _angle(session, client)
    _letter(session, client, angle, released_at=_NOW - dt.timedelta(days=2), state=OutreachState.RAUS)
    session.add(
        Asset(
            client_id=client.id,
            angle_id=angle.id,
            kind=AssetKind.PRESSEMITTEILUNG,
            title="Release",
            body="x",
            generated_at=_NOW - dt.timedelta(days=3),
            released_at=_NOW - dt.timedelta(days=3),
        )
    )
    session.add(
        Report(
            client_id=client.id,
            period_start=_NOW - dt.timedelta(days=30),
            period_end=_NOW,
            state=ReportState.FREIGEGEBEN,
            generated_at=_NOW - dt.timedelta(days=4),
            released_at=_NOW - dt.timedelta(days=4),
        )
    )
    session.commit()

    board = desk.build(session, now=_NOW)

    assert board.rows[0].actions_month.released == 3


def test_work_done_outside_the_tool_is_counted_too(session):
    """The reason the ledger exists. A background call never touches RauteOS, and
    a quarter counted from released artefacts alone shows the agency doing less
    than it did."""
    client = _mandate(session)
    session.add(
        ClientAction(
            client_id=client.id,
            title="Hintergrundgespräch Handelsblatt",
            happened_at=_NOW - dt.timedelta(days=5),
            logged_at=_NOW,
        )
    )
    session.commit()

    row = desk.build(session, now=_NOW).rows[0]

    assert (row.actions_month.released, row.actions_month.logged) == (0, 1)
    assert row.actions_month.total == 1


def test_an_action_lands_in_the_quarter_it_happened_in(session):
    """``happened_at``, not ``logged_at``. An action is written down after the
    fact — often in the following week, sometimes in the following quarter — and
    filing it by the day somebody remembered would move deliveries across the
    boundary the contract is measured on."""
    client = _mandate(session)
    session.add(
        ClientAction(
            client_id=client.id,
            title="Briefing im Juni",
            happened_at=dt.datetime(2026, 6, 30, 10, 0, tzinfo=dt.UTC),  # Q2
            logged_at=_NOW,  # written down in Q3
        )
    )
    session.commit()

    row = desk.build(session, now=_NOW).rows[0]

    assert row.actions_quarter.logged == 0, "a Q2 action is not Q3 delivery"


def test_the_quarter_is_the_calendar_quarter_not_ninety_days(session):
    """The promise is contractual, and a contract's quarter is January, April,
    July, October. A rolling window would show a mandate slipping out of
    compliance on a Tuesday because a delivery from ninety-one days ago fell off
    the back."""
    assert desk.quarter_start(_NOW) == dt.datetime(2026, 7, 1, tzinfo=dt.UTC)
    assert desk.quarter_start(dt.datetime(2026, 1, 4, tzinfo=dt.UTC)) == dt.datetime(
        2026, 1, 1, tzinfo=dt.UTC
    )


# --- The contract figure --------------------------------------------------------


def test_a_mandate_with_no_figure_is_unmeasured_not_on_target(session):
    """A green tick against a promise that does not exist is the sort of number
    that gets quoted in a client meeting. ``None``, not ``True``."""
    _mandate(session, actions_per_quarter=None)

    assert desk.build(session, now=_NOW).rows[0].on_track is None


def test_zero_promised_is_a_promise_and_is_kept(session):
    """The other half of the same distinction: zero is a mandate that owes
    nothing, and it is on target the moment the quarter starts."""
    _mandate(session, actions_per_quarter=0)

    assert desk.build(session, now=_NOW).rows[0].on_track is True


def test_delivering_more_than_promised_is_on_track(session):
    """"Vertraglich zugesichert pro Quartal: 10, durchgeführt: 12" — the example
    in the brief, and it is the good case, not an anomaly to flag."""
    client = _mandate(session, actions_per_quarter=10)
    for index in range(12):
        session.add(
            ClientAction(
                client_id=client.id,
                title=f"Aktion {index}",
                happened_at=_NOW - dt.timedelta(days=3),
                logged_at=_NOW,
            )
        )
    session.commit()

    row = desk.build(session, now=_NOW).rows[0]

    assert (row.actions_quarter.total, row.on_track) == (12, True)


# --- Who appears -----------------------------------------------------------------


def test_a_competitor_is_not_a_mandate_and_is_not_on_the_desk(session):
    """A yardstick is tracked so a mandate can be compared against it. Nobody
    owes it actions, and counting it would inflate every total on the page."""
    _mandate(session, "Qonto")
    _mandate(session, "Revolut", is_competitor=True)

    board = desk.build(session, now=_NOW)

    assert [row.client.name for row in board.rows] == ["Qonto"]
    assert board.clients_active == 1


def test_an_archived_mandate_is_not_on_the_desk(session):
    _mandate(session, "Qonto")
    _mandate(session, "Alt AG", active=False)

    assert [row.client.name for row in desk.build(session, now=_NOW).rows] == ["Qonto"]


# --- Status ------------------------------------------------------------------------


def test_an_open_crisis_outranks_everything_in_the_status_column(session):
    """The one state where "Aktuell nichts Relevantes" would be actively wrong."""
    client = _mandate(session)
    article = Article(
        url="https://test.example/rueckruf",
        title="Rückruf",
        source="Test",
        published_at=_NOW - dt.timedelta(days=1),
        fetched_at=_NOW,
        title_hash="h-rueckruf",
    )
    session.add(article)
    session.commit()
    session.add(
        Crisis(
            client_id=client.id,
            article_id=article.id,
            declared_by="Lucas",
            declared_at=_NOW - dt.timedelta(days=1),
        )
    )
    session.commit()

    assert desk.build(session, now=_NOW).rows[0].status == "krise"


def test_a_mandate_with_nothing_this_week_reads_as_quiet(session):
    _mandate(session)

    assert desk.build(session, now=_NOW).rows[0].status == "ruhig"


# --- The Twin ----------------------------------------------------------------------


def test_the_twin_names_which_part_is_thin_rather_than_only_a_percentage(session):
    """"12 Fragen unbeantwortet" tells a consultant what to do next; "72 %" does
    not."""
    client = _mandate(session)

    twin = desk.build(session, now=_NOW).rows[0].twin

    assert twin.percent == 0
    assert any("Fragen unbeantwortet" in gap for gap in twin.gaps)
    assert twin.required_total == 43


def test_a_guide_moves_the_twin_and_clears_its_own_gap(session):
    _mandate(session, comms_guide="Nie ohne Zahl.")

    twin = desk.build(session, now=_NOW).rows[0].twin

    assert twin.has_guide
    assert "Kein Kommunikationsguide" not in twin.gaps
    assert twin.percent == 0  # A guide alone answers no required workbook fields.


# --- Decisions ---------------------------------------------------------------------


def test_a_letter_waiting_on_the_client_and_one_waiting_on_us_are_different(session):
    """OUT-05 put the client's sign-off in front of every journalist. A Desk that
    lumps both into "offen" cannot tell the consultant which phone to pick up."""
    client = _mandate(session)
    angle = _angle(session, client)
    _letter(session, client, angle, subject="Bei der Agentur",
            client_ok_at=_NOW - dt.timedelta(days=1), client_ok_by="Lucas")
    _letter(session, client, angle, subject="Beim Kunden")

    kinds = {d.title: d.kind for d in desk.build(session, now=_NOW).decisions}

    assert kinds["Bei der Agentur"] == "freigabe"
    assert kinds["Beim Kunden"] == "kundenfreigabe"


def test_the_oldest_decision_is_first(session):
    """A decision that has waited three weeks is more urgent than one raised this
    morning, and a list sorted the other way buries it."""
    client = _mandate(session)
    angle = _angle(session, client)
    fresh = _letter(session, client, angle, subject="Heute")
    fresh.generated_at = _NOW
    old = _letter(session, client, angle, subject="Vor drei Wochen")
    old.generated_at = _NOW - dt.timedelta(days=21)
    session.commit()

    titles = [d.title for d in desk.build(session, now=_NOW).decisions if d.kind != "impuls"]

    assert titles[0] == "Vor drei Wochen"


def test_a_decision_settled_on_the_board_is_not_counted_on_the_desk(session):
    """Deleting the mirrored task, or moving it to Erledigt, settles it for the
    team. The Desk counted it anyway: "1 offene Entscheidung" nobody could find."""
    from newspulse import worklists
    from newspulse.models import DismissedTaskSource, Task

    client = _mandate(session)
    angle = _angle(session, client)
    deleted = _letter(session, client, angle, subject="Gelöscht")
    done = _letter(session, client, angle, subject="Erledigt")
    _letter(session, client, angle, subject="Offen")
    worklists.sync_decision_tasks(session, desk.open_decisions(session, hide_settled=False),
                                  worklists.task_boards(session))
    session.merge(DismissedTaskSource(source_key=f"outreach:{deleted.id}"))
    session.query(Task).filter(Task.source_key == f"outreach:{deleted.id}").delete()
    task = session.query(Task).filter(Task.source_key == f"outreach:{done.id}").one()
    worklists.set_task_status(task, "erledigt")
    session.commit()

    page = desk.build(session, now=_NOW)
    assert [d.title for d in page.decisions] == ["Offen"] and page.decisions_open == 1
    worklists.sync_decision_tasks(session, desk.open_decisions(session, hide_settled=False),
                                  worklists.task_boards(session))
    assert session.get(Task, task.id).source_open, "the letter still waits; the task just sits in Erledigt"


# --- The page and the ledger form ----------------------------------------------------


def test_the_desk_states_the_contract_beside_the_delivery(web, factory):
    with factory() as session:
        client = _mandate(session, actions_per_quarter=10)
        angle = _angle(session, client)
        _letter(session, client, angle, released_at=dt.datetime.now(dt.UTC),
                state=OutreachState.RAUS)

    body = rendered(web.get("/desk?view=classic"))

    assert "Mandantenüberblick" in body
    assert "10 / 1" in body


def test_an_action_can_be_logged_from_the_desk(web, factory):
    with factory() as session:
        client = _mandate(session)
        client_id = client.id

    response = web.post(
        "/desk/action",
        data={
            "client_id": client_id,
            "title": "Redaktionsbesuch NZZ",
            "happened_on": "2026-08-14",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    with factory() as session:
        row = session.scalars(select(ClientAction)).one()
        assert row.title == "Redaktionsbesuch NZZ"
        assert row.happened_at.date() == dt.date(2026, 8, 14)


def test_a_logged_action_is_stamped_at_midday_so_its_date_survives_any_timezone(
    web, factory
):
    """Midday UTC, not midnight, and the reason is display rather than
    arithmetic: the quarter comparison happens in UTC where midnight would do,
    but every timestamp here is rendered in the local zone, and midnight UTC
    renders as the previous evening anywhere west of Greenwich. Then the date on
    screen is not the date that was typed."""
    with factory() as session:
        client_id = _mandate(session).id

    web.post(
        "/desk/action",
        data={"client_id": client_id, "title": "Briefing", "happened_on": "2026-03-31"},
        follow_redirects=False,
    )

    with factory() as session:
        stored = session.scalars(select(ClientAction)).one()
        assert stored.happened_at.date() == dt.date(2026, 3, 31)
        assert stored.happened_at.hour == 12, "midnight would shift the day westward"
        # And it is still filed in the quarter it happened in.
        assert desk.quarter_start(stored.happened_at) == dt.datetime(
            2026, 1, 1, tzinfo=dt.UTC
        )


def test_a_nameless_action_is_not_logged(web, factory):
    with factory() as session:
        client_id = _mandate(session).id

    web.post(
        "/desk/action",
        data={"client_id": client_id, "title": "   "},
        follow_redirects=False,
    )

    with factory() as session:
        assert session.scalar(select(func.count()).select_from(ClientAction)) == 0


def test_the_ledger_form_cannot_be_used_to_leave_the_site(web, factory):
    with factory() as session:
        client_id = _mandate(session).id

    response = web.post(
        "/desk/action",
        data={
            "client_id": client_id,
            "title": "Briefing",
            "redirect_to": "https://example.com/",
        },
        follow_redirects=False,
    )

    assert response.headers["location"] == "/desk"


def test_an_empty_portfolio_says_so_rather_than_rendering_an_empty_grid(web):
    body = rendered(web.get("/desk?view=classic"))

    assert "Noch kein Mandant angelegt" in body
    assert "/mandant/neu" in body


# The React page consumes this contract; counts remain domain responsibilities.
def test_api_keeps_delivery_provenance_and_missing_contract_distinct(web, factory):
    with factory() as session:
        client = _mandate(session, comms_guide="PRIVATE STRATEGY")
        angle = _angle(session, client)
        _letter(session, client, angle)  # not a delivery
        _letter(session, client, angle, released_at=dt.datetime.now(dt.UTC),
                state=OutreachState.RAUS)
        session.add(ClientAction(client_id=client.id, title="Briefing",
                                happened_at=dt.datetime.now(dt.UTC), logged_at=dt.datetime.now(dt.UTC)))
        _mandate(session, "Competitor", is_competitor=True)
        _mandate(session, "Archived", active=False)
        _mandate(session, "Zero", actions_per_quarter=0)
        session.commit()
    response = web.get("/api/v1/desk")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["clients_active"] == 2
    assert body["actions_month"] == 2
    row, zero = body["rows"]
    assert row["actions_month"] == {"released": 1, "logged": 1, "total": 2}
    assert row["promised_quarter"] is None and row["on_track"] is None
    assert zero["promised_quarter"] == 0 and zero["on_track"] is True
    assert set(row["client"]) == {"id", "name", "industry"}
    assert "PRIVATE STRATEGY" not in rendered(response)
    assert body["generated_at"].endswith("Z")
    assert body["timezone"]
    assert body["decisions_open"] == len(body["decisions"])
    assert body["decisions"][0]["href"].startswith("/client/")
    assert body["in_flight"][0]["state"] == "raus"


def test_api_empty_portfolio_is_a_valid_contract(web):
    body = web.get("/api/v1/desk").json()
    assert body["rows"] == body["decisions"] == body["in_flight"] == []
    assert body["clients_active"] == body["twin_average"] == 0


def test_api_shares_basic_auth(web, monkeypatch):
    from newspulse import config
    monkeypatch.setattr(config, "AUTH_USER", "reader")
    monkeypatch.setattr(config, "AUTH_PASSWORD", "secret")
    assert web.get("/api/v1/desk/news").status_code == 401
    assert web.get("/api/v1/desk").status_code == 401
    assert web.get("/api/v1/desk", auth=("reader", "secret")).status_code == 200


def test_api_expired_google_session_returns_401_without_login_html(web, monkeypatch):
    from newspulse.web import google_auth
    monkeypatch.setattr(google_auth, "is_configured", lambda: True)
    monkeypatch.setattr(google_auth, "read_session", lambda cookie: None)
    response = web.get("/api/v1/desk", headers={"Accept": "application/json"}, follow_redirects=False)
    assert response.status_code == 401
    assert "location" not in response.headers


def test_react_shell_uses_built_manifest_and_shared_chrome(web, tmp_path, monkeypatch):
    import json
    from newspulse.web import frontend
    (tmp_path / '.vite').mkdir()
    (tmp_path / 'desk.js').write_text('')
    (tmp_path / 'desk.css').write_text('')
    (tmp_path / '.vite/manifest.json').write_text(json.dumps({
        'src/desk.jsx': {'file': 'desk.js', 'css': ['desk.css']}
    }))
    monkeypatch.setattr(frontend, 'BUILD_DIR', tmp_path)
    body = rendered(web.get('/desk'))
    assert 'id="react-desk"' in body
    assert '/static/react/desk.js' in body and '/static/react/desk.css' in body
    assert 'Ask RAUTE' in body and 'class="side__' in body
    assert 'id="react-desk"' not in rendered(web.get('/desk?view=classic'))
    (tmp_path / 'desk.js').unlink()
    assert 'Noch kein Mandant angelegt.' in rendered(web.get('/desk'))


def test_unbuilt_checkout_keeps_a_working_desk(web, tmp_path, monkeypatch):
    from newspulse.web import frontend
    monkeypatch.setattr(frontend, 'BUILD_DIR', tmp_path)
    assert 'Noch kein Mandant angelegt.' in rendered(web.get('/desk'))


# --- Themen on the Desk (spec 09, spec 12) ------------------------------------


def test_the_desk_lists_open_chances_across_mandates_newest_first(session):
    """The prototype's "Relevante Chancen": the same rows each mandate's own
    opportunity list shows, gathered across the portfolio."""
    qonto, zenchef = _mandate(session, "Qonto"), _mandate(session, "Zenchef")
    older = Angle(client_id=qonto.id, generated_at=_NOW - dt.timedelta(days=2),
                  subject="Kreditbedingungen", message="m", context="k")
    newer = Angle(client_id=zenchef.id, generated_at=_NOW - dt.timedelta(hours=1),
                  subject="Reservierungen", message="m", context="k")
    session.add_all([older, newer])
    session.commit()

    chances = desk.build(session, now=_NOW).chances

    assert [c.title for c in chances] == ["Reservierungen", "Kreditbedingungen"]
    assert chances[0].client.name == "Zenchef"
    assert chances[0].href == f"/client/{zenchef.id}/themen#thema-developed-{newer.id}"


def test_a_closed_chance_is_not_listed(session):
    client = _mandate(session)
    angle = _angle(session, client)
    session.add(OpportunityWorkspace(client_id=client.id, context_kind="developed",
                                     context_id=angle.id, status="closed"))
    session.commit()

    assert desk.build(session, now=_NOW).chances == []


# --- The KI-Briefing (spec 09, Festlegung 8) ---------------------------------------


@pytest.fixture
def clean_brief(monkeypatch):
    from newspulse import desk_brief
    monkeypatch.setattr(desk_brief, "_cache", {})
    return desk_brief


def test_the_briefing_prompt_carries_only_the_desks_own_figures(session, clean_brief):
    client = _mandate(session, "Zenchef")
    _angle(session, client)
    from newspulse import worklists
    worklists.save_task(session, {"title": "Freigabe einholen", "client_id": str(client.id), "priority": "hoch"})
    text = clean_brief.prompt(desk.build(session, now=_NOW))
    assert "Aufgabe (hoch) für Zenchef: Freigabe einholen" in text
    assert "Erfinde nichts" in text
    assert "Chance bei Zenchef: Impuls" in text


def test_decision_support_is_validated_plain_and_reused_for_the_day(session, clean_brief):
    board = desk.build(session, now=_NOW)
    seen = []

    def fake(prompt, timeout):
        seen.append(prompt)
        return json.dumps({"decision":"Zenchef wartet auf die Freigabe.","options":["Abwarten", "Nachfassen"],"recommendation":"Die Antwort — sachlich — erfragen.","missing":"Die Kundenantwort fehlt."})

    result = clean_brief.write(board, invoke=fake)
    assert "—" not in result["text"]
    assert len(result["text"]) <= clean_brief.MAX_CHARS
    assert clean_brief.cached()["text"] == result["text"]
    assert clean_brief.write(board, invoke=fake) == result
    assert len(seen) == 1


def test_a_failed_briefing_is_a_502_and_the_desk_keeps_its_own(web, clean_brief, monkeypatch):
    from newspulse.analyzer import AnalyzerError

    def boom(prompt, timeout):
        raise AnalyzerError("CLI nicht angemeldet")

    monkeypatch.setattr(clean_brief, "invoke_with_fallback", boom)
    response = web.post("/api/v1/desk/briefing")
    assert response.status_code == 502
    assert "CLI nicht angemeldet" in response.json()["detail"]
    assert web.get("/api/v1/desk").json()["briefing_ai"] is None

def test_personal_tasks_and_overdue_are_scoped_to_signed_in_user(session, web, monkeypatch):
    from newspulse import worklists, desk_brief
    from newspulse.models import Task
    today=dt.date(2026,11,12)
    rows=[Task(title='Raphael overdue',assignees=['raphael'],status='in_arbeit',priority='hoch',due_on=today-dt.timedelta(days=1)),
          Task(title='Lucas only',assignees=['lucas'],due_on=today-dt.timedelta(days=2)),
          Task(title='Shared today',assignees=['raphael','lucas'],due_on=today),
          Task(title='Unassigned',assignees=[],due_on=today-dt.timedelta(days=1)),
          Task(title='Done',assignees=['raphael'],status='erledigt',due_on=today-dt.timedelta(days=1))]
    session.add_all(rows);session.commit()
    assert [t.title for t in worklists.overdue_for(session,'raphael',today=today)]==['Raphael overdue']
    assert worklists.overdue_for(session,None,today=today)==[]
    board=desk.build(session,member='raphael',now=dt.datetime(2026,11,12,tzinfo=dt.UTC))
    assert {t.title for t in board.tasks}=={'Raphael overdue','Shared today'}
    assert board.tasks_open==2 and board.tasks_due==2
    assert board.tasks[0].status=='in_arbeit'
    monkeypatch.setattr(worklists,'member_for',lambda email:'raphael')
    response=web.get('/api/v1/desk?person=lucas').json()
    assert {t['title'] for t in response['tasks']}=={'Raphael overdue','Shared today'}
    assert response['tasks'][0]['status']=='in_arbeit'
    reminders=web.get('/api/v1/tasks/overdue?member=lucas').json()
    assert reminders['member']=='raphael'
    assert all(t['title']!='Lucas only' for t in reminders['tasks'])
    desk_brief.write(board,invoke=lambda *a,**kw:json.dumps({'decision':'Raphael Aufgabe','options':['Prüfen'],'recommendation':'Sachverhalt prüfen.','missing':'Beleg fehlt.'}),key='raphael')
    assert desk_brief.cached(key='lucas') is None


# --- Top-Meldungen (spec 12) -------------------------------------------------------


def test_the_desk_lists_only_todays_coverage_across_mandates(session):
    from newspulse.models import Analysis, Article, Category

    qonto, zalando = _mandate(session), _mandate(session, name="Zalando")

    def story(client, title, importance, days_ago, dismissed=False):
        at = _NOW - dt.timedelta(days=days_ago)
        article = Article(title=title, url=f"https://ex.de/{title}", source="Handelsblatt", published_at=at,
                          fetched_at=at, language="de", title_hash=title[:16].ljust(16, "x"))
        session.add(article)
        session.flush()
        session.add(Analysis(article_id=article.id, client_id=client.id, summary="s", category=Category.PRODUKT,
                             is_relevant=not dismissed, relevance_score=0 if dismissed else 5,
                             importance_score=importance, is_alert=False))
        session.commit()

    story(qonto, "Wichtig", 9, 0)
    story(zalando, "Mittel", 5, 0)
    story(qonto, "Zu alt", 10, 20)
    story(qonto, "Gestern", 10, 1)
    story(qonto, "Zukunft", 10, -1)
    story(qonto, "Verworfen", 10, 0, dismissed=True)
    news = desk.build(session, now=_NOW).top_news
    assert [n.title for n in news] == ["Wichtig", "Mittel"]
    assert news[1].client.name == "Zalando" and news[1].href == f"/client/{zalando.id}/medien"


def test_top_news_respects_local_midnight_and_falls_back_to_recent_coverage(session, monkeypatch):
    from zoneinfo import ZoneInfo
    from newspulse import config
    from newspulse.models import Analysis, Category
    monkeypatch.setattr(config, 'local_zone', lambda: ZoneInfo('Europe/Zurich'))
    client = _mandate(session)
    # In November, the local day begins at 23:00 UTC on the previous UTC date.
    now = dt.datetime(2026, 11, 12, 0, 30, tzinfo=dt.UTC)
    for title, at in [('Yesterday', dt.datetime(2026,11,11,22,59,tzinfo=dt.UTC)),
                      ('Local midnight', dt.datetime(2026,11,11,23,0,tzinfo=dt.UTC)),
                      ('Future today', dt.datetime(2026,11,12,1,0,tzinfo=dt.UTC))]:
        article = Article(title=title,url='https://ex.de/'+title,source='Test',published_at=at,fetched_at=at,title_hash=title.ljust(20,'x'))
        session.add(article);session.flush()
        session.add(Analysis(article_id=article.id,client_id=client.id,summary='s',category=Category.PRODUKT,
            is_relevant=True,relevance_score=8,importance_score=8,is_alert=False))
    session.commit()
    assert [n.title for n in desk._top_news(session,{client.id:client},now)] == ['Future today','Local midnight']
    assert [n.title for n in desk._top_news(session,{client.id:client},now+dt.timedelta(days=1))] == ['Future today','Local midnight','Yesterday']
    assert [n.title for n in desk._top_news(session,{client.id:client},now+dt.timedelta(days=9))] == ['Future today','Local midnight','Yesterday']
    from newspulse.web.routes.workbench import today_news
    profile = today_news(session, client.id, now=now)
    assert {n.title for n in desk._top_news(session, {client.id:client}, now)} == {n['title'] for n in profile['items']}


def test_desk_retains_all_open_topics_for_scrolling_newest_first(session):
    client = _mandate(session)
    for index in range(12):
        session.add(Angle(client_id=client.id,generated_at=_NOW-dt.timedelta(hours=index),
            subject=f'Topic {index}',message='m',context='k'))
    session.commit()
    chances=desk.build(session,now=_NOW).chances
    assert [chance.title for chance in chances]==[f'Topic {index}' for index in range(12)]


def test_home_opens_the_desk_and_keeps_portfolio_available(web):
    assert 'id="react-desk"' in web.get('/').text
    assert web.get('/portfolio').status_code == 200


def test_desk_meetings_use_local_day_and_only_planned_status(factory, monkeypatch):
    from zoneinfo import ZoneInfo
    from newspulse.models import Deal, DealMeeting
    from newspulse.web.routes.desk_api import todays_meetings
    from newspulse import config
    monkeypatch.setattr(config, 'local_zone', lambda: ZoneInfo('Europe/Berlin'))
    now = dt.datetime(2026, 12, 22, 12, tzinfo=dt.UTC)
    with factory() as session:
        lead = Deal(company='Testkunde')
        session.add(lead)
        session.flush()
        for title, hour, day, status in [
            ('Start des lokalen Tages', 23, 21, 'geplant'),
            ('Gespräch', 14, 22, 'geplant'),
            ('Morgen', 23, 22, 'geplant'),
            ('Abgesagt', 15, 22, 'abgesagt'),
            ('Erledigt', 16, 22, 'erledigt'),
        ]:
            session.add(DealMeeting(deal_id=lead.id,title=title,starts_at=dt.datetime(2026,12,day,hour,tzinfo=dt.UTC),status=status))
        session.flush()
        rows = todays_meetings(session, now)
        assert [m.title for m in rows] == ['Start des lokalen Tages', 'Gespräch']
        assert all(m.company == 'Testkunde' and m.href == f'/sales#deal-{lead.id}' for m in rows)


def test_malformed_decision_support_is_not_cached(session, clean_brief):
    from newspulse.analyzer import AnalyzerError
    with pytest.raises(AnalyzerError):
        clean_brief.write(desk.build(session, now=_NOW), invoke=lambda *a, **k: '{"recommendation":"Freigeben"}')
    assert clean_brief.cached() is None


def test_news_endpoint_reads_new_coverage_without_rebuilding_desk(web, session, monkeypatch):
    from newspulse.models import Analysis, Category
    active = _mandate(session)
    inactive = _mandate(session, 'Inactive', active=False)
    competitor = _mandate(session, 'Competitor', is_competitor=True)
    monkeypatch.setattr(desk, 'build', lambda *a, **k: pytest.fail('News refresh must not rebuild Desk'))
    assert web.get('/api/v1/desk/news').json() == []
    for client in (active, inactive, competitor):
        now = dt.datetime.now(dt.UTC)
        article = Article(title=client.name, url=f'https://ex.de/{client.id}', source='Test',
                          published_at=now, fetched_at=now, title_hash=str(client.id).ljust(20, 'x'))
        session.add(article)
        session.flush()
        session.add(Analysis(article_id=article.id, client_id=client.id, summary='s',
            category=Category.PRODUKT, is_relevant=True, relevance_score=8, importance_score=8, is_alert=False))
    session.commit()
    response = web.get('/api/v1/desk/news')
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert [n['title'] for n in response.json()] == [active.name]
