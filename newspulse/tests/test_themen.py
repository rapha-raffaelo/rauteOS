"""Spec 12: Medien → Themen → Assets, and the Agenda beside the Themen."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from react_render import rendered
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from newspulse.models import Base, Client
from newspulse.web.app import create_app, get_db


@pytest.fixture
def factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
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


@pytest.fixture
def mandate(session) -> Client:
    client = Client(name="Remexian Pharma GmbH", aliases=["Remexian"], industry="Pharma",
                    keywords=["Medizinalcannabis"])
    session.add(client)
    session.commit()
    return client


@pytest.mark.parametrize("page,title", [("themen", "Themen"), ("assets", "Assets")])
def test_themen_and_assets_are_pages_under_their_own_tab(web, mandate, page, title):
    body = rendered(web.get(f"/client/{mandate.id}/{page}"))
    assert f'id="react-{page}"' in body
    strip = body.split('aria-label="Mandant"', 1)[1].split("</nav>", 1)[0]
    assert f'href="/client/{mandate.id}/{page}" class="active"' in strip


def test_a_competitor_has_neither_page(web, session):
    rival = Client(name="Zolar", is_competitor=True)
    session.add(rival)
    session.commit()
    assert web.get(f"/client/{rival.id}/themen").status_code == 404
    assert web.get(f"/api/v1/clients/{rival.id}/agenda").status_code == 404


def test_an_empty_agenda_is_an_empty_list(web, mandate):
    assert web.get(f"/api/v1/clients/{mandate.id}/agenda").json()["items"] == []


@pytest.mark.parametrize('query,target',[
    ('kind=developed&context=7','themen?kind=developed&context=7'),
    ('develop=1','themen?develop=1'),
    ('kind=detected&context=2&step=blickwinkel','themen?kind=detected&context=2&step=blickwinkel'),
    ('kind=developed&context=7&step=assets','assets?kind=developed&context=7&step=assets'),
    ('kind=developed&context=7&text=asset-5','assets?kind=developed&context=7&text=asset-5'),
])
def test_legacy_topic_links_preserve_the_requested_workflow_step(web,mandate,query,target):
    reply=web.get(f'/client/{mandate.id}/opportunities?{query}',follow_redirects=False)
    assert reply.status_code==303
    assert reply.headers['location']==f'/client/{mandate.id}/{target}'


# --- Medien: both halves and the star -------------------------------------------

import datetime as dt
import json

from newspulse import themen
from newspulse.models import Analysis, Angle, Article, Category, OpportunityWorkspace, TopicHit


def _article(session, title, url, *, about=None, radar=None, summary="Feed-Snippet."):
    at = dt.datetime.now(dt.UTC) - dt.timedelta(hours=2)
    article = Article(title=title, url=url, source="Ärzte Zeitung", published_at=at, fetched_at=at,
                      summary_text=summary, language="de", title_hash=url[-16:])
    session.add(article)
    session.flush()
    if about:
        session.add(Analysis(article_id=article.id, client_id=about.id, summary="Über den Kunden.",
                             category=Category.PRODUKT, is_relevant=True, relevance_score=5,
                             importance_score=5, is_alert=False))
    if radar:
        session.add(TopicHit(article_id=article.id, client_id=radar.id, found_at=at))
    session.commit()
    return article


def test_medien_lists_the_keyword_hits_beside_the_coverage(web, session, mandate):
    _article(session, "Remexian erweitert Lieferprogramm", "https://ex.de/own-0001", about=mandate)
    _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-001", radar=mandate)
    _article(session, "Etwas anderes im Feld", "https://ex.de/radar-002", radar=mandate)

    combined = rendered(web.get(f"/client/{mandate.id}/medien"))
    assert "Remexian erweitert Lieferprogramm" in combined and "Bundestag schränkt" in combined
    assert "Alle · 3" in combined
    own = rendered(web.get(f"/client/{mandate.id}/medien?quelle=kunde"))
    assert "Remexian erweitert Lieferprogramm" in own and "Bundestag schränkt" not in own
    assert "Zu den Keywords · 2" in own

    radar = rendered(web.get(f"/client/{mandate.id}/medien?quelle=keywords"))
    assert "Bundestag schränkt Medizinalcannabis ein" in radar and "Remexian erweitert" not in radar
    assert "„Medizinalcannabis“" in radar

    one = rendered(web.get(f"/client/{mandate.id}/medien?quelle=keywords&keyword=Medizinalcannabis"))
    assert "Bundestag schränkt" in one and "Etwas anderes im Feld" not in one


def test_the_star_makes_one_thema_and_takes_it_back(web, session, mandate, monkeypatch):
    from newspulse.web.routes import themen_view

    started = []
    monkeypatch.setattr(themen_view, "start_or_release", lambda *a, **k: started.append(k["name"]))
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-003", radar=mandate)

    first = web.post(f"/api/v1/clients/{mandate.id}/themen", json={"article_id": article.id})
    again = web.post(f"/api/v1/clients/{mandate.id}/themen", json={"article_id": article.id})
    assert first.status_code == again.status_code == 201
    assert first.json()["context"] == again.json()["context"]
    assert first.json()["href"] == f'/client/{mandate.id}/themen?kind=developed&context={first.json()["context"]}&step=anlass'
    assert len(started) == 1, "the Deep Dive is written once"

    row = next(r for r in web.get(f"/api/v1/clients/{mandate.id}/opportunities").json()["opportunities"]
               if r["context_id"] == first.json()["context"])
    assert row["origin"] == "medien" and row["title"] == article.title
    assert web.get(f"/api/v1/clients/{mandate.id}/themen/starred").json()[str(article.id)]["context"] == row["context_id"]

    assert web.delete(f"/api/v1/clients/{mandate.id}/themen/{article.id}").status_code == 200
    assert web.get(f"/api/v1/clients/{mandate.id}/themen/starred").json() == {}
    open_rows = [r for r in web.get(f"/api/v1/clients/{mandate.id}/opportunities").json()["opportunities"]
                 if r["status"] != "closed"]
    assert open_rows == []


def test_only_an_article_medien_shows_can_be_starred(web, session, mandate):
    stranger = _article(session, "Fremd", "https://ex.de/strange-01")
    assert web.post(f"/api/v1/clients/{mandate.id}/themen", json={"article_id": stranger.id}).status_code == 404


def test_the_deep_dive_fills_the_thema_without_inventing_people(session, mandate):
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-004", radar=mandate)
    row = themen.star(session, mandate, article, by="lucas")
    seen = {}

    def invoke(prompt, timeout):
        seen["prompt"] = prompt
        return json.dumps({"situation": "Der Bundestag hat beschlossen.", "relevance": "Remexian beliefert Apotheken.",
                           "pitch": "Versorgung vor Debatte.", "storylines": ["Übergangsfrist fordern"]})

    themen.deep_dive(session, row.id, invoke=invoke)
    assert "Medizinalcannabis" in seen["prompt"] and "Remexian Pharma GmbH" in seen["prompt"]
    session.refresh(row)
    angle = session.get(Angle, row.context_id)
    assert row.data["deep_dive"] == "ready" and row.data["situation"] == "Der Bundestag hat beschlossen."
    assert angle.message == "Versorgung vor Debatte." and angle.statements[0] == "Versorgung vor Debatte."


def test_a_failed_deep_dive_leaves_the_thema_usable(session, mandate):
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-005", radar=mandate)
    row = themen.star(session, mandate, article)

    def invoke(prompt, timeout):
        raise RuntimeError("quota")

    themen.deep_dive(session, row.id, invoke=invoke)
    session.refresh(row)
    assert row.data["deep_dive"] == "failed" and row.data["situation"] == article.title


def test_a_deep_dive_that_cannot_start_is_not_left_pending(web,session,mandate,monkeypatch):
    from newspulse.web.routes import themen_view
    def cannot_start(*args,release,**kwargs):
        release()
        raise RuntimeError('cannot start new thread')
    monkeypatch.setattr(themen_view,'start_or_release',cannot_start)
    article=_article(session,'New regulation','https://ex.de/spawn-failed',radar=mandate)
    reply=web.post(f'/api/v1/clients/{mandate.id}/themen',json={'article_id':article.id})
    assert reply.status_code==201
    detail=web.get(f'/api/v1/clients/{mandate.id}/opportunities/developed/{reply.json()["context"]}').json()
    assert detail['deep_dive']=='failed'
    assert detail['status']=='draft'


@pytest.mark.parametrize('fails',[False,True])
def test_deep_dive_merges_latest_user_input_saved_while_model_runs(session,factory,mandate,fails):
    article=_article(session,'New regulation','https://ex.de/concurrent-dive',radar=mandate)
    row=themen.star(session,mandate,article)
    identity=row.id
    def invoke(prompt,timeout):
        with factory() as other:
            current=other.get(OpportunityWorkspace,identity)
            current.data={**current.data,'development_notes':'Human research guidance',
                'selected_storylines':['Human-selected angle']}
            current.storyline='The final human storyline'
            current.status='active'
            other.commit()
        if fails:
            raise RuntimeError('model unavailable')
        return json.dumps({'situation':'Fresh model background','relevance':'Useful context',
            'pitch':'An AI suggestion','storylines':['Another AI suggestion']})
    themen.deep_dive(session,identity,invoke=invoke)
    session.refresh(row)
    assert row.data['deep_dive']==('failed' if fails else 'ready')
    assert row.data['development_notes']=='Human research guidance'
    assert row.data['selected_storylines']==['Human-selected angle']
    assert row.storyline=='The final human storyline'
    assert row.status=='active'
    if not fails:
        assert row.data['situation']=='Fresh model background'
        assert session.get(Angle,row.context_id).message=='An AI suggestion'


def test_an_activated_thema_keeps_its_star(web, session, mandate):
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-006", radar=mandate)
    row = themen.star(session, mandate, article)
    row.status = "active"
    session.commit()
    assert web.delete(f"/api/v1/clients/{mandate.id}/themen/{article.id}").status_code == 409


# --- Export: Word, PDF and Drive -------------------------------------------------

import io
import zipfile

from newspulse import asset_export, drive_link
from newspulse.models import Asset


def _asset(session, mandate, angle_id, body="Erster Absatz.\n\nZweiter Absatz."):
    asset = Asset(client_id=mandate.id, angle_id=angle_id, kind="statement", title="Statement zur Verschreibung",
                  body=body)
    session.add(asset)
    session.commit()
    return asset


def test_an_asset_downloads_as_word_and_pdf(web, session, mandate):
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-007", radar=mandate)
    row = themen.star(session, mandate, article)
    asset = _asset(session, mandate, row.context_id)

    word = web.get(f"/api/v1/clients/{mandate.id}/assets/asset/{asset.id}/export.docx")
    assert word.status_code == 200 and word.headers["content-type"] == asset_export.DOCX
    assert "Remexian" in word.headers["content-disposition"]
    text = zipfile.ZipFile(io.BytesIO(word.content)).read("word/document.xml").decode()
    assert "Zweiter Absatz." in text and "Statement zur Verschreibung" in text

    pdf = web.get(f"/api/v1/clients/{mandate.id}/assets/asset/{asset.id}/export.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert web.get(f"/api/v1/clients/{mandate.id}/assets/asset/{asset.id}/export.txt").status_code == 422


def test_the_chosen_logo_heads_the_word_and_pdf(web, session, mandate):
    import base64 as b64

    from PIL import Image

    png = io.BytesIO()
    Image.new("RGB", (40, 10), "red").save(png, format="PNG")
    mandate.logo_url = "data:image/png;base64," + b64.b64encode(png.getvalue()).decode()
    session.commit()
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-017", radar=mandate)
    row = themen.star(session, mandate, article)
    asset = _asset(session, mandate, row.context_id)
    base = f"/api/v1/clients/{mandate.id}/assets/asset/{asset.id}"
    media = lambda r: [n for n in zipfile.ZipFile(io.BytesIO(r.content)).namelist() if n.startswith("word/media/")]
    assert media(web.get(f"{base}/export.docx?logo=kunde")) and media(web.get(f"{base}/export.docx?logo=raute"))
    assert not media(web.get(f"{base}/export.docx"))
    assert b"/Subtype /Image" in web.get(f"{base}/export.pdf?logo=kunde").content


def test_a_thema_exports_with_its_deep_dive(web, session, mandate):
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-008", radar=mandate)
    row = themen.star(session, mandate, article)
    word = web.get(f"/api/v1/clients/{mandate.id}/themen/developed/{row.context_id}/export.docx")
    text = zipfile.ZipFile(io.BytesIO(word.content)).read("word/document.xml").decode()
    assert "Was ist passiert?" in text and "Warum für Remexian Pharma GmbH relevant?" in text and "bitte ergänzen" in text


def test_drive_puts_the_file_into_the_mandates_folder_under_mandaten(session, mandate, tmp_path, monkeypatch):
    from newspulse import config

    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "db.sqlite")
    monkeypatch.setattr(config, "DRIVE_CLIENTS_FOLDER", "root-folder")
    drive_link._write({"refresh_token": "r", "access_token": "a", "expires_at": "2999-01-01T00:00:00+00:00"})
    calls = []

    def call(url, **kwargs):
        calls.append((url, kwargs))
        if "files?q=" in url:
            return {"files": []}
        if "upload" in url:
            return {"id": "f1", "webViewLink": "https://drive.google.com/file/d/f1/view"}
        return {"id": "folder-1"}

    file_id, url = drive_link.upload(session, mandate, "a.docx", asset_export.DOCX, b"bytes", call=call)
    assert (file_id, url) == ("f1", "https://drive.google.com/file/d/f1/view")
    made = json.loads(calls[1][1]["body"])
    assert made == {"name": "Remexian Pharma GmbH", "mimeType": "application/vnd.google-apps.folder", "parents": ["root-folder"]}
    assert b'"parents": ["folder-1"]' in calls[2][1]["body"] and "supportsAllDrives=true" in calls[2][0]
    assert mandate.drive_folder_id == "folder-1"


def test_without_a_drive_connection_the_export_says_so(web, session, mandate, tmp_path, monkeypatch):
    from newspulse import config

    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "db.sqlite")
    article = _article(session, "Bundestag schränkt Medizinalcannabis ein", "https://ex.de/radar-009", radar=mandate)
    asset = _asset(session, mandate, themen.star(session, mandate, article).context_id)
    asset.released_at = dt.datetime.now(dt.UTC)
    session.commit()
    refused = web.post(f"/api/v1/clients/{mandate.id}/assets/asset/{asset.id}/drive", json={"format": "pdf"})
    assert refused.status_code == 409 and "nicht verbunden" in refused.json()["detail"]


def test_drive_connects_through_the_gmail_callback_by_its_state(web, monkeypatch):
    from newspulse import config

    monkeypatch.setattr(config, "gmail_configured", lambda: True)
    monkeypatch.setattr(config, "gmail_client_id", lambda: "client-id")
    exchanged = []
    monkeypatch.setattr(drive_link, "exchange", lambda code: exchanged.append(code))

    start = web.get("/settings/drive/start", follow_redirects=False)
    assert start.status_code == 303 and "auth%2Fdrive" in start.headers["location"]
    state = web.cookies.get("newspulse_gmail_state")
    assert state.startswith(drive_link.STATE_PREFIX)

    back = web.get(f"/settings/gmail/callback?code=abc&state={state}", follow_redirects=False)
    assert back.headers["location"] == "/settings?drive=verbunden#drive"
    assert exchanged == ["abc"]


def test_suggestions_use_recent_client_news_once_and_keep_sources(session, mandate):
    from newspulse import topic_suggestions
    recent = _article(session, 'Neue Versorgungsstudie', 'https://ex.de/new-study', radar=mandate)
    old = _article(session, 'Alte Studie', 'https://ex.de/old-study', radar=mandate)
    old.published_at = dt.datetime.now(dt.UTC) - dt.timedelta(days=60)
    session.commit()
    calls = []
    def invoke(prompt, **kwargs):
        calls.append(prompt)
        assert 'Neue Versorgungsstudie' in prompt
        assert 'Alte Studie' not in prompt
        return json.dumps(dict(topics=[dict(title='Versorgung einordnen', pitch='Ein Vorschlag', evidence=[0], situation='Die neue Studie', relevance='Versorgung')]))
    lease = topic_suggestions.claim(session, mandate.id)
    assert lease and topic_suggestions.claim(session, mandate.id) is None
    topic_suggestions.generate(session, mandate.id, lease, invoke=invoke)
    assert topic_suggestions.state(session, mandate.id)['status'] == 'ready'
    angle = session.query(Angle).filter_by(client_id=mandate.id).one()
    assert angle.article_ids == [recent.id]
    assert len(calls) == 1
    # An archived suggestion must not be regenerated from the same news.
    angle.dismissed_at = dt.datetime.now(dt.UTC)
    session.commit()
    next_lease = topic_suggestions.claim(session, mandate.id, now=dt.datetime.now(dt.UTC)+dt.timedelta(hours=7))
    topic_suggestions.generate(session, mandate.id, next_lease, invoke=invoke)
    assert len(calls) == 1
    assert topic_suggestions.state(session, mandate.id)['status'] == 'empty'


def test_suggestions_do_not_invent_news_and_report_model_failure(session, mandate):
    from newspulse import topic_suggestions
    lease = topic_suggestions.claim(session, mandate.id)
    topic_suggestions.generate(session, mandate.id, lease, invoke=lambda *a, **kw: pytest.fail('No news: no model call'))
    assert topic_suggestions.state(session, mandate.id)['status'] == 'empty'
    article = _article(session, 'Neue Studie', 'https://ex.de/new-study', radar=mandate)
    article.published_at = dt.datetime.now(dt.UTC) - dt.timedelta(days=1)
    session.commit()
    next_lease = topic_suggestions.claim(session, mandate.id, now=dt.datetime.now(dt.UTC)+dt.timedelta(hours=7))
    def fail(*args, **kwargs):
        raise RuntimeError('Provider unavailable')
    topic_suggestions.generate(session, mandate.id, next_lease, invoke=fail)
    assert topic_suggestions.state(session, mandate.id)['status'] == 'failed'
    assert session.query(Angle).count() == 0


def test_suggestions_retry_a_malformed_model_reply_once(session, mandate):
    from newspulse import topic_suggestions
    _article(session, 'Neue Studie', 'https://ex.de/retry-study', radar=mandate)
    replies = iter(['{}\n{}', json.dumps(dict(topics=[dict(title='Thema', pitch='Pitch', evidence=[0], situation='Die Studie', relevance='Bezug')]))])
    lease = topic_suggestions.claim(session, mandate.id)
    topic_suggestions.generate(session, mandate.id, lease, invoke=lambda *a, **kw: next(replies))
    assert topic_suggestions.state(session, mandate.id)['status'] == 'ready'


@pytest.mark.parametrize('evidence,expected', [([0], 2), ([999], 0)])
def test_suggestions_limit_two_ideas_and_require_real_sources(session, mandate, evidence, expected):
    from newspulse import topic_suggestions
    article = _article(session, 'Neue Studie', 'https://ex.de/source-study', radar=mandate)
    article.published_at = dt.datetime.now(dt.UTC) - dt.timedelta(days=1)
    session.commit()
    payload = {'topics': [dict(title=title, pitch='Eine offene Frage', situation='Neue Studie',
        relevance='Bezug und offene Recherche', evidence=evidence) for title in ['Thema eins', 'Thema zwei']]}
    lease = topic_suggestions.claim(session, mandate.id)
    topic_suggestions.generate(session, mandate.id, lease, invoke=lambda *a, **kw: json.dumps(payload))
    assert session.query(Angle).count() == expected
    assert topic_suggestions.state(session, mandate.id)['status'] == ('ready' if expected else 'failed')


def test_new_news_bypasses_cooldown_and_existing_topics_with_actionable_agenda(session, mandate, web):
    from newspulse import topic_suggestions
    from newspulse.models import OpportunityWorkspace
    older = _article(session, 'Bisheriges Thema', 'https://ex.de/older', radar=mandate)
    session.add(Angle(client_id=mandate.id, subject='Vorhandener Vorschlag', message='Pitch', context='Kontext', article_ids=[older.id]))
    session.commit()
    lease = topic_suggestions.claim(session, mandate.id)
    topic_suggestions.generate(session, mandate.id, lease, invoke=lambda *a, **k: pytest.fail('Already used'))
    assert topic_suggestions.claim(session, mandate.id) is None
    fresh = _article(session, 'Banklizenz heute', 'https://ex.de/license', radar=mandate)
    steps = ['Umfang der Banklizenz anhand der Originalquelle prüfen', 'Fragen zu neuen Produkten für das Kundenbriefing sammeln']
    lease = topic_suggestions.claim(session, mandate.id)
    assert lease
    def invoke(prompt, **kwargs):
        assert 'Banklizenz heute' in prompt
        return json.dumps(dict(topics=[dict(title='Banklizenz einordnen', pitch='Produktfragen klären',
            evidence=[0], situation='Neue Lizenz', relevance='Neue Angebote', next_steps=steps)]))
    topic_suggestions.generate(session, mandate.id, lease, invoke=invoke)
    assert topic_suggestions.state(session, mandate.id)['status'] == 'ready'
    assert session.query(Angle).count() == 2
    workspace = session.query(OpportunityWorkspace).one()
    assert workspace.status == 'draft'
    assert workspace.data['sources'][0]['article_id'] == fresh.id
    item = web.get(f'/api/v1/clients/{mandate.id}/agenda').json()['items'][0]
    assert item['title'] == 'Banklizenz einordnen' and item['next_steps'] == steps
    assert item['day'] is None
    assert steps[0] in web.get(f'/client/{mandate.id}/plan').text
    assert topic_suggestions.claim(session, mandate.id) is None
    workspace.data = {**workspace.data, 'workflow': {'deactivated_at': dt.datetime.now(dt.UTC).isoformat()}}
    session.commit()
    assert topic_suggestions.agenda_steps(session, mandate.id) == []


@pytest.mark.parametrize('reply', ['empty', 'failure', 'invalid'])
def test_today_does_not_force_a_topic_when_relevance_is_missing_or_review_fails(session, mandate, reply):
    from newspulse import topic_suggestions, config
    article = _article(session, 'Neue Entscheidung', 'https://ex.de/today', radar=mandate)
    now = dt.datetime(2026, 11, 18, 12, tzinfo=dt.UTC)
    article.published_at = now - dt.timedelta(hours=1)
    session.commit()
    def invoke(*args, **kwargs):
        if reply == 'failure': raise RuntimeError('Provider unavailable')
        if reply == 'invalid': return '{}'
        return '{"topics": [], "note": "Kundenbezug offen"}'
    lease = topic_suggestions.claim(session, mandate.id, now=now)
    topic_suggestions.generate(session, mandate.id, lease, invoke=invoke)
    assert session.query(Angle).count() == 0
    assert topic_suggestions.agenda_steps(session, mandate.id) == []
    assert topic_suggestions.state(session, mandate.id)['status'] == ('empty' if reply == 'empty' else 'failed')


def test_topics_sort_by_visible_news_date_not_generation_time(session, mandate):
    from newspulse import workspaces
    now = dt.datetime.now(dt.UTC)
    for days, title in [(0, 'Heute'), (2, 'Vorgestern'), (1, 'Gestern')]:
        article = _article(session, title, f'https://ex.de/date-{days}', radar=mandate)
        article.published_at = now-dt.timedelta(days=days)
        session.add(Angle(client_id=mandate.id, subject=title, message='Pitch', context='Kontext',
            generated_at=now+dt.timedelta(seconds=days), article_ids=[article.id]))
    session.commit()
    assert [row['title'] for row in workspaces.listings(session, mandate.id)] == ['Heute', 'Gestern', 'Vorgestern']


def test_alert_digest_bundles_one_event_per_client_and_ignores_dismissed_copies(session, mandate, web):
    from newspulse import alert_digest
    first = _article(session, 'Qonto erhält Banklizenz', 'https://ex.de/a', about=mandate)
    second = _article(session, 'Qonto erhält die Banklizenz', 'https://other.de/b', about=mandate)
    duplicate = _article(session, first.title, 'https://ex.de/other-section', about=mandate)
    duplicate.published_at = first.published_at
    unrelated = _article(session, 'Qonto startet neues Kartenangebot', 'https://third.de/c', about=mandate)
    for row in session.query(Analysis).all(): row.is_alert = True
    session.commit()
    items = alert_digest.bundles(session, mandate.id)
    assert len(items) == 1 and items[0]['count'] == 2
    assert items[0]['title'] == 'Qonto erhält Banklizenz'
    assert items[0]['client_id'] == mandate.id
    assert unrelated.id not in [s['id'] for s in items[0]['sources']]
    reply = web.get(f'/api/v1/news-alerts?client_id={mandate.id}')
    assert reply.status_code == 200 and reply.headers['cache-control'] == 'no-store'
    assert reply.json()['items'][0]['count'] == 2
    assert alert_digest.bundles(session, 999) == []
    session.query(Analysis).filter_by(article_id=second.id).one().dismissed_at = dt.datetime.now(dt.UTC)
    session.commit()
    assert alert_digest.bundles(session, mandate.id) == []


def test_alert_digest_uses_shared_topic_sources_and_excludes_old_news(session, mandate):
    from newspulse import alert_digest
    first = _article(session, 'Banklizenz für Qonto und neue Pläne', 'https://a.de/one', about=mandate)
    second = _article(session, 'Qonto erhält die Banklizenz', 'https://b.de/two', about=mandate)
    for row in session.query(Analysis).all(): row.is_alert = True
    angle = Angle(client_id=mandate.id, subject='Was ändert sich?', message='Pitch', context='Kontext', article_ids=[first.id,second.id])
    session.add(angle);session.commit()
    items = alert_digest.bundles(session, mandate.id)
    assert len(items) == 1 and items[0]['href'].endswith(f'context={angle.id}')
    assert items[0]['title'] == second.title
    first.published_at -= dt.timedelta(days=2)
    session.commit()
    assert alert_digest.bundles(session, mandate.id) == []


def test_today_hides_section_url_duplicates_and_marks_both_copies(session, mandate, web):
    from newspulse.web.routes.today import _fetch_items, _local_tz
    from newspulse.models import TriageState
    first = _article(session, 'Qonto erhält Banklizenz', 'https://ex.de/banken/a', about=mandate)
    copy = _article(session, first.title, 'https://ex.de/unternehmen/a', about=mandate)
    copy.published_at = first.published_at
    other = _article(session, first.title, 'https://another.de/a', about=mandate)
    session.commit()
    day=first.published_at.astimezone(_local_tz()).date()
    items=_fetch_items(session,day)
    assert len(items)==2
    assert {item.url for item in items} & {first.url,copy.url}
    assert other.url in {item.url for item in items}
    first_analysis=session.query(Analysis).filter_by(article_id=first.id).one()
    response=web.post(f'/triage/{first_analysis.id}',data={'state':'gelesen','redirect_to':'/today'})
    assert response.status_code==200
    session.expire_all()
    assert session.query(Analysis).filter_by(article_id=copy.id).one().triage_state==TriageState.GELESEN


def test_forced_legacy_questions_are_hidden_but_deliberate_work_is_preserved(session, mandate):
    from newspulse import workspaces, desk, topic_suggestions
    from newspulse.models import OpportunityWorkspace, Asset
    angle=Angle(client_id=mandate.id,subject='Tagesanlass prüfen: Dortmunder Kultbar schließt',message='Bezug offen',context='Radar')
    session.add(angle);session.flush()
    workspace=OpportunityWorkspace(client_id=mandate.id,context_kind='developed',context_id=angle.id,angle_id=angle.id,
        status='draft',data={'daily_research_question':True,'next_steps':['Bezug prüfen']})
    session.add(workspace);session.commit()
    assert workspaces.listings(session, mandate.id) == []
    assert desk._chances(session,{mandate.id:mandate}) == []
    assert topic_suggestions.agenda_steps(session,mandate.id) == []
    assert session.get(Angle,angle.id) is not None
    # An automatic default draft does not qualify as deliberate development.
    asset=Asset(client_id=mandate.id,angle_id=angle.id,kind='statement',title='Entwurf',body='Text')
    session.add(asset);session.commit()
    assert workspaces.listings(session,mandate.id) == []
    asset.edited_at=dt.datetime.now(dt.UTC);session.commit()
    assert len(workspaces.listings(session,mandate.id)) == 1
    asset.edited_at=None;workspace.status='active';session.commit()
    assert len(workspaces.listings(session,mandate.id)) == 1


def test_weak_today_news_does_not_displace_substantive_yesterday_news(session,mandate):
    from newspulse import topic_suggestions
    now=dt.datetime(2026,12,22,12,tzinfo=dt.UTC)
    weak=_article(session,'Kultbar schließt','https://ex.de/bar',radar=mandate)
    strong=_article(session,'Neue Versorgungsstudie','https://ex.de/care-study',radar=mandate)
    weak.published_at=now-dt.timedelta(hours=1)
    strong.published_at=now-dt.timedelta(days=1)
    session.commit()
    def invoke(prompt,**kwargs):
        assert '[0]' in prompt and 'Kultbar schließt' in prompt
        assert '[1]' in prompt and 'Neue Versorgungsstudie' in prompt
        return json.dumps({'topics':[dict(title='Versorgung einordnen',pitch='Studie einordnen',situation='Versorgungsdaten',relevance='Medizinische Versorgung',evidence=[1])]})
    topic_suggestions.generate(session,mandate.id,topic_suggestions.claim(session,mandate.id,now=now),invoke=invoke)
    assert session.query(Angle).one().article_ids == [strong.id]


def _proposal(session, client, title, article, **data):
    from newspulse.models import OpportunityWorkspace
    angle = Angle(client_id=client.id, subject=title, message='Pitch', context='Kontext', article_ids=[article.id])
    session.add(angle)
    session.flush()
    session.add(OpportunityWorkspace(client_id=client.id, context_kind='developed', context_id=angle.id,
        angle_id=angle.id, status='draft', data={'origin': 'pitch', 'next_steps': ['Prüfen'], **data}))
    session.commit()
    return angle


def test_old_forced_proposals_leave_themen_but_topics_on_client_news_stay(session, mandate):
    """Medien led with the client's crisis while Themen led with a closing bar."""
    from newspulse import topic_suggestions, workspaces
    bar = _article(session, 'Kultbar schließt', 'https://ex.de/kultbar', radar=mandate)
    news = _article(session, 'Remexian meldet Vorfall', 'https://ex.de/vorfall', about=mandate)
    stale = _article(session, 'Alte Studie', 'https://ex.de/alt', radar=mandate)
    stale.published_at = dt.datetime.now(dt.UTC) - dt.timedelta(days=40)
    session.commit()
    _proposal(session, mandate, 'Kultbar: Gibt es einen Bezug?', bar)
    _proposal(session, mandate, 'Vorfall einordnen', news)
    _proposal(session, mandate, 'Zu alt', stale, relevance_policy=4)
    _proposal(session, mandate, 'Kultbar neu bewertet', bar, relevance_policy=4)
    _proposal(session, mandate, 'Mit Notiz', bar, development_notes='Idee von Lucas')
    expected = {'Vorfall einordnen', 'Kultbar neu bewertet', 'Mit Notiz'}
    assert {row['title'] for row in workspaces.listings(session, mandate.id)} == expected
    assert {item['title'] for item in topic_suggestions.agenda_steps(session, mandate.id)} == expected
    assert session.query(Angle).count() == 5


def test_a_retired_proposal_does_not_block_its_report_and_client_news_come_first(session, mandate, monkeypatch):
    from newspulse import topic_suggestions
    monkeypatch.setattr(topic_suggestions, 'MATERIAL', 2)
    now = dt.datetime.now(dt.UTC)
    first = _article(session, 'Marktbericht', 'https://ex.de/markt', radar=mandate)
    second = _article(session, 'Zweiter Bericht', 'https://ex.de/zwei', radar=mandate)
    news = _article(session, 'Remexian meldet Vorfall', 'https://ex.de/vorfall', about=mandate)
    first.published_at, second.published_at = now - dt.timedelta(hours=1), now - dt.timedelta(hours=2)
    news.published_at = now - dt.timedelta(days=20)
    session.commit()
    _proposal(session, mandate, 'Erzwungene Frage', first)
    seen = []
    def invoke(prompt, **kwargs):
        seen.append(prompt)
        return '{"topics": [], "note": "Kein Anlass"}'
    topic_suggestions.generate(session, mandate.id, topic_suggestions.claim(session, mandate.id), invoke=invoke)
    assert '[0] KUNDENNEWS | ' in seen[0] and 'Remexian meldet Vorfall' in seen[0]
    assert 'Marktbericht' in seen[0] and 'Zweiter Bericht' not in seen[0]
    assert 'Erzwungene Frage' not in seen[0]


def test_a_topic_can_be_waved_off_and_taken_back(web, session, mandate):
    article = _article(session, 'Marktbericht', 'https://ex.de/markt', radar=mandate)
    angle = _proposal(session, mandate, 'Preise', article, relevance_policy=4)
    base = f'/api/v1/clients/{mandate.id}/opportunities'
    def row():
        return web.get(base).json()['opportunities'][0]
    assert (row()['status'], row()['dismissed']) == ('draft', False)
    assert web.put(f'{base}/developed/{angle.id}/dismissal', json={'dismissed': True}).json() == {
        'dismissed': True, 'status': 'closed'}
    assert (row()['status'], row()['dismissed']) == ('closed', True)
    web.put(f'{base}/developed/{angle.id}/dismissal', json={'dismissed': False})
    assert row()['status'] == 'draft'
    from newspulse.models import OpportunityWorkspace
    session.query(OpportunityWorkspace).one().status = 'active'
    session.commit()
    assert web.put(f'{base}/developed/{angle.id}/dismissal', json={'dismissed': True}).status_code == 409
