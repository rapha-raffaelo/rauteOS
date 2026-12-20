"""Every mandate gets its own folder under "5. Mandaten", made when it is created.

"wenn wir assets speichern, dann immer in dem google drive ordner unter
'Mandanten' und dann im jeweiligen Folder, wir sollten immer direkt einen folder
anlegen wenn wir einen Kunden anlegen."
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from newspulse import config, db, drive_link
from newspulse.models import Base, Client
from newspulse.web.app import create_app, get_db

_FOLDER = "application/vnd.google-apps.folder"


@pytest.fixture
def factory(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    made = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(db, "session_factory", lambda engine=None: made)
    return made


@pytest.fixture
def session(factory):
    with factory() as open_session:
        yield open_session


@pytest.fixture
def connected(monkeypatch):
    monkeypatch.setattr(config, "DRIVE_CLIENTS_FOLDER", "mandaten")
    monkeypatch.setattr(drive_link, "configured", lambda: True)
    drive_link._write({"refresh_token": "r", "access_token": "a", "expires_at": "2999-01-01T00:00:00+00:00"})


class FakeDrive:
    """Drive's files endpoint, enough of it: folders by id, a search by name, a create."""

    def __init__(self, folders: dict[str, dict] | None = None):
        self.folders = folders or {}
        self.created: list[dict] = []

    def __call__(self, url, **kwargs):
        if "files?q=" in url:
            from urllib.parse import parse_qs, urlsplit

            query = parse_qs(urlsplit(url).query)["q"][0]
            hits = [dict(id=key) for key, row in self.folders.items()
                    if f"name = '{row['name']}'" in query and not row.get("trashed")]
            return {"files": hits}
        if kwargs.get("body") is not None:
            made = json.loads(kwargs["body"])
            folder_id = f"new-{len(self.created) + 1}"
            self.created.append(made)
            self.folders[folder_id] = dict(name=made["name"])
            return {"id": folder_id}
        folder_id = url.split("/files/")[1].split("?")[0]
        row = self.folders.get(folder_id)
        if row is None:
            return {"error": {"code": 404}}
        return {"id": folder_id, "mimeType": _FOLDER, "trashed": bool(row.get("trashed"))}


def _mandate(session, name="Remexian Pharma GmbH", **fields) -> Client:
    client = Client(name=name, **fields)
    session.add(client)
    session.commit()
    return client


def test_a_new_mandate_gets_its_folder_under_mandaten(session, connected):
    drive = FakeDrive()
    client = _mandate(session)
    folder = drive_link.client_folder(session, client, call=drive)
    assert drive.created == [{"name": "Remexian Pharma GmbH", "mimeType": _FOLDER, "parents": ["mandaten"]}]
    assert client.drive_folder_id == folder == "new-1"


def test_a_folder_already_there_is_taken_over_not_doubled(session, connected):
    drive = FakeDrive({"cfg": dict(name="Carbon Farming Germany")})
    client = _mandate(session, "Carbon Farming Germany")
    assert drive_link.client_folder(session, client, call=drive) == "cfg"
    assert drive.created == [] and client.drive_folder_id == "cfg"


def test_a_renamed_mandate_keeps_its_folder(session, connected):
    drive = FakeDrive({"kept": dict(name="Zenchef")})
    client = _mandate(session, "Zenchef SAS", drive_folder_id="kept")
    assert drive_link.client_folder(session, client, call=drive) == "kept"
    assert drive.created == []


def test_a_folder_put_in_the_bin_is_replaced(session, connected):
    drive = FakeDrive({"gone": dict(name="Qonto", trashed=True)})
    client = _mandate(session, "Qonto", drive_folder_id="gone")
    assert drive_link.client_folder(session, client, call=drive) == "new-1"
    assert client.drive_folder_id == "new-1"


@pytest.mark.parametrize("name,folder", [("https://www.opentable.com/", "opentable.com"),
                                         ("https://canify.com/de/", "canify.com"),
                                         ("  IB-7  Beauty Tech Gmbh ", "IB-7 Beauty Tech Gmbh"),
                                         ("A/B Test", "A-B Test")])
def test_the_folder_is_named_after_the_mandate_a_pasted_website_by_its_domain(name, folder):
    assert drive_link.folder_name(name) == folder


def test_provide_folder_makes_it_and_skips_competitors(factory, session, connected, monkeypatch):
    drive = FakeDrive()
    monkeypatch.setattr(drive_link, "_http", drive)
    monkeypatch.setattr(drive_link, "client_folder", lambda s, c, call=drive, access="": drive_link.ensure_folder(
        c.name, c.drive_folder_id, access="a", call=call) and _store(s, c, drive))
    mandate = _mandate(session, "Neu AG")
    rival = _mandate(session, "Rivale AG", is_competitor=True)
    drive_link.provide_folder(mandate.id)
    drive_link.provide_folder(rival.id)
    assert [row["name"] for row in drive.created] == ["Neu AG"]


def _store(session, client, drive):
    client.drive_folder_id = next(iter(drive.folders))
    session.commit()
    return client.drive_folder_id


def test_without_drive_nothing_is_attempted_and_nothing_breaks(session, monkeypatch):
    monkeypatch.setattr(drive_link, "_http", lambda *a, **k: pytest.fail("Drive was called without a connection"))
    drive_link.provide_folder(_mandate(session).id)


@pytest.mark.parametrize("path,data", [
    ("/mandant/neu", {"name": "Neu AG"}),
    ("/settings/clients", {"name": "Neu AG"}),
])
def test_creating_a_mandate_asks_for_its_folder_at_once(factory, monkeypatch, path, data):
    from newspulse.web.routes import settings as settings_routes

    app = create_app()

    def _db():
        with factory() as open_session:
            yield open_session

    app.dependency_overrides[get_db] = _db
    monkeypatch.setattr(settings_routes, "_start_onboarding", lambda cid, name: None)
    asked: list[int] = []
    monkeypatch.setattr(drive_link, "provide_folder_later", asked.append)
    TestClient(app).post(path, data=data, follow_redirects=False)
    with factory() as check:
        created = check.scalars(select(Client).where(Client.name == "Neu AG")).one()
    assert asked == [created.id]


# --- Released texts in Drive, and the client's changes read back ---------------

import datetime as dt

from newspulse import drive_documents
from newspulse.models import Asset, DriveDocument


class FakeDocs:
    """A Google Doc on the far side: its text, who touched it last, its comments."""

    def __init__(self):
        self.text = "Remexian Pharma GmbH\nSTATEMENT\nTitel\nErster Absatz."
        self.modified = "2026-12-20T10:00:00Z"
        self.by = dict(displayName="Raphael", me=True)
        self.comments: list[dict] = []
        self.gone = False
        self.uploads: list[bytes] = []

    def call(self, url, **kwargs):
        if "upload/drive" in url:
            self.uploads.append(kwargs["body"])
            return {"id": "doc-1", "webViewLink": "https://docs.google.com/document/d/doc-1/edit"}
        if "files?q=" in url:
            return {"files": [{"id": "folder-1"}]}
        if "/comments?" in url:
            return {"comments": self.comments}
        if "doc-1?" in url:
            if self.gone:
                return {"error": {"code": 404}}
            return {"trashed": False, "modifiedTime": self.modified, "lastModifyingUser": self.by}
        return {"id": "folder-1", "mimeType": _FOLDER}

    def fetch(self, url, *, access):
        return self.text.encode()


@pytest.fixture
def docs(connected, monkeypatch):
    fake = FakeDocs()
    monkeypatch.setattr(drive_link, "_http", fake.call)
    monkeypatch.setattr(drive_link, "_bytes", fake.fetch)
    return fake


def _text(session, client, released=True) -> Asset:
    asset = Asset(client_id=client.id, crisis_id=None, angle_id=None, kind="statement", title="Titel",
                  body="Erster Absatz.", released_at=dt.datetime.now(dt.UTC) if released else None)
    asset.angle_id = 1
    session.add(asset)
    session.flush()
    return asset


def test_a_draft_never_goes_to_drive(session, docs):
    client = _mandate(session)
    with pytest.raises(drive_documents.Refused):
        drive_documents.put(session, client, "asset", _text(session, client, released=False), "a.docx", b"x")
    assert docs.uploads == []


def test_a_released_text_goes_as_a_google_doc_and_only_once(session, docs):
    client = _mandate(session)
    text = _text(session, client)
    first = drive_documents.put(session, client, "asset", text, "2026-12-20 Statement.docx", b"word")
    assert b'"mimeType": "application/vnd.google-apps.document"' in docs.uploads[0]
    assert b'"name": "2026-12-20 Statement"' in docs.uploads[0]
    assert first.baseline_text == docs.text
    assert drive_documents.view(first)["changed"] is False and drive_documents.view(first)["touched"] is False
    again = drive_documents.put(session, client, "asset", text, "2026-12-20 Statement.docx", b"word")
    assert again.id == first.id and len(docs.uploads) == 1


def test_the_clients_change_and_comments_are_read_back_and_the_release_stays(session, docs):
    client = _mandate(session)
    text = _text(session, client)
    stored = drive_documents.put(session, client, "asset", text, "a.docx", b"word")
    docs.text = docs.text.replace("Erster Absatz.", "Erster Absatz, vom Kunden geschärft.")
    docs.modified, docs.by = "2026-12-21T09:30:00Z", dict(displayName="Kundin Meier", me=False)
    docs.comments = [dict(id="c1", content="Bitte Zahl prüfen", quotedFileContent=dict(value="Erster Absatz"),
                          author=dict(displayName="Kundin Meier"), createdTime="2026-12-21T09:31:00Z", resolved=False,
                          replies=[dict(content="Mache ich", author=dict(displayName="Lucas"))]),
                     dict(id="c2", content="Passt", author=dict(displayName="Kundin Meier"), resolved=True)]
    shown = drive_documents.view(drive_documents.refresh(session, stored))
    assert shown["changed"] is True and shown["touched"] is True and shown["modified_by"] == "Kundin Meier"
    assert "vom Kunden geschärft" in shown["text"]
    assert [c["text"] for c in shown["comments"]] == ["Bitte Zahl prüfen"] and shown["resolved"] == 1
    assert shown["comments"][0]["quoted"] == "Erster Absatz" and shown["comments"][0]["replies"][0]["author"] == "Lucas"
    assert text.body == "Erster Absatz."


def test_a_document_deleted_in_drive_is_marked_and_no_longer_read(session, docs):
    client = _mandate(session)
    stored = drive_documents.put(session, client, "asset", _text(session, client), "a.docx", b"word")
    docs.gone = True
    assert drive_documents.refresh_all(session) == 1 and stored.gone
    assert drive_documents.refresh_all(session) == 0


def _web(factory):
    app = create_app()

    def _db():
        with factory() as open_session:
            yield open_session

    app.dependency_overrides[get_db] = _db
    return TestClient(app)


def test_the_page_refuses_a_draft_and_shows_a_released_texts_drive_state(factory, session, docs):
    web = _web(factory)
    client = _mandate(session)
    draft = _text(session, client, released=False)
    final = _text(session, client)
    session.commit()
    refused = web.post(f"/api/v1/clients/{client.id}/assets/asset/{draft.id}/drive", json={})
    assert refused.status_code == 409 and "freigegeben" in refused.json()["detail"]
    put = web.post(f"/api/v1/clients/{client.id}/assets/asset/{final.id}/drive", json={})
    assert put.status_code == 200 and put.json()["url"].startswith("https://docs.google.com/")
    assert put.json()["folder"] == "5. Mandaten › Remexian Pharma GmbH"
    docs.text += "\nNeuer Satz."
    docs.modified = "2026-12-22T08:00:00Z"
    state = web.get(f"/api/v1/clients/{client.id}/assets/asset/{final.id}/drive?fresh=1").json()
    assert state["drive"]["changed"] is True
    assert web.get(f"/api/v1/clients/{client.id}/assets/asset/{draft.id}/drive").json() == {"drive": None}


def test_a_thema_no_longer_goes_to_drive(factory, session):
    client = _mandate(session)
    answer = _web(factory).post(f"/api/v1/clients/{client.id}/themen/developed/1/drive", json={})
    assert answer.status_code in (404, 405)
