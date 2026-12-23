"""Google Drive for the mandates: a folder per mandate under "5. Mandaten".

Every mandate gets its own folder in the shared folder "5. Mandaten"
(:data:`config.DRIVE_CLIENTS_FOLDER`) the moment it is created
(:func:`provide_folder`), and exported assets land in it. A folder already
there under the mandate's name is taken over rather than doubled. The folder
is remembered by id on the client (``Client.drive_folder_id``), so renaming
either side does not lose it. Competitors are clients too and get no folder.

Connected once under Einstellungen, like Gmail, with the
same OAuth client and the same registered callback: the ``state`` of a Drive
consent starts with :data:`STATE_PREFIX`, which is how the shared callback
tells the two apart. Nothing new has to be registered in the Cloud console.

The scope is the full ``drive`` scope, and that is a decision, not a default:
``drive.file`` only reaches files the app created itself, and the asset folder
already exists in the shared drive, so a file could not be put into it. The
token sits beside the database, owner-only, like the Gmail token.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config

_log = logging.getLogger(__name__)

SCOPES: tuple[str, ...] = ("https://www.googleapis.com/auth/drive",)
STATE_PREFIX = "drive."
_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN = "https://oauth2.googleapis.com/token"
_REVOKE = "https://oauth2.googleapis.com/revoke"
_FILES = "https://www.googleapis.com/drive/v3/files"
_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
_ABOUT = "https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)"
_FOLDER = "application/vnd.google-apps.folder"
_TOKEN_FILENAME = "drive_token.json"
_TIMEOUT = 30.0
_SKEW = dt.timedelta(seconds=60)


class DriveError(RuntimeError):
    """Drive could not be reached, refused, or is not connected."""


class DriveAuthorizationError(DriveError):
    """The connection is missing or has explicitly been revoked."""


@dataclass(frozen=True)
class Link:
    email: str
    connected_at: str


def configured() -> bool:
    return config.gmail_configured() and bool(config.DRIVE_CLIENTS_FOLDER)


def token_path() -> Path:
    return config.DATABASE_PATH.parent / _TOKEN_FILENAME


def _read() -> dict[str, Any]:
    try:
        stored = json.loads(token_path().read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return stored if isinstance(stored, dict) else {}


def _write(data: dict[str, Any]) -> None:
    path = token_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_name(path.name + ".new")
    handle = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream)
        staged.chmod(0o600)
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def connected() -> Link | None:
    stored = _read()
    if not stored.get("refresh_token"):
        return None
    return Link(email=str(stored.get("email") or ""), connected_at=str(stored.get("connected_at") or ""))


def _call(url: str, **kwargs) -> dict[str, Any]:
    """Every Drive request goes through here, looked up when it is made, so a
    test that replaces :func:`_http` reaches no network through a default argument."""
    return _http(url, **kwargs)


def _http(url: str, *, form: dict | None = None, body: bytes | None = None, content_type: str = "",
          method: str = "", token: str = "") -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = body
        headers["Content-Type"] = content_type
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:  # noqa: S310 - fixed Google endpoints
            raw = response.read()
    except urllib.error.HTTPError as exc:
        raw = exc.read()[:4096]
        try:
            payload = json.loads(raw or b"{}")
        except ValueError:
            payload = {}
        if exc.code < 500 and isinstance(payload, dict):
            payload.setdefault("error", {"code": exc.code})
            return payload
        raise DriveError(f"Google Drive antwortete mit HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise DriveError("Google Drive ist gerade nicht erreichbar") from exc
    text = raw.decode("utf-8", "replace").strip()
    return json.loads(text) if text else {}


def _error(payload: dict) -> str:
    error = payload.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error.get("code") or "Fehler")
    return str(payload.get("error_description") or error or "")


def new_state() -> str:
    return STATE_PREFIX + secrets.token_urlsafe(32)


def authorize_url(state: str, *, login_hint: str = "") -> str:
    if not configured():
        raise DriveError("Google ist nicht eingerichtet (NEWSPULSE_GMAIL_CLIENT_ID)")
    params = {"client_id": config.gmail_client_id(), "redirect_uri": config.gmail_redirect_uri(),
              "response_type": "code", "scope": " ".join(SCOPES), "access_type": "offline",
              "prompt": "consent select_account", "state": state}
    if login_hint:
        params["login_hint"] = login_hint
    return f"{_AUTH}?{urllib.parse.urlencode(params)}"


def exchange(code: str, *, call=_call) -> Link:
    payload = call(_TOKEN, form={"code": code, "client_id": config.gmail_client_id(),
                                 "client_secret": config.gmail_client_secret(),
                                 "redirect_uri": config.gmail_redirect_uri(), "grant_type": "authorization_code"})
    access, refresh = str(payload.get("access_token") or ""), str(payload.get("refresh_token") or "")
    if payload.get("error") or not access or not refresh:
        raise DriveError(f"Google lehnte die Drive-Anmeldung ab ({_error(payload) or 'kein Refresh-Token'})")
    about = call(_ABOUT, token=access)
    email = str(((about.get("user") or {}).get("emailAddress")) or "")
    now = dt.datetime.now(dt.UTC)
    _write({"refresh_token": refresh, "access_token": access,
            "expires_at": (now + dt.timedelta(seconds=int(payload.get("expires_in") or 0))).isoformat(),
            "email": email, "connected_at": now.isoformat()})
    _log.info("Google Drive connected as %s", email)
    return Link(email=email, connected_at=now.isoformat())


def token(*, call=_call) -> str:
    stored = _read()
    refresh = str(stored.get("refresh_token") or "")
    if not refresh:
        raise DriveAuthorizationError("Google Drive ist nicht verbunden. Unter Einstellungen verbinden.")
    try:
        expires = dt.datetime.fromisoformat(str(stored.get("expires_at")))
    except ValueError:
        expires = None
    if stored.get("access_token") and expires and dt.datetime.now(dt.UTC) < expires - _SKEW:
        return str(stored["access_token"])
    payload = call(_TOKEN, form={"client_id": config.gmail_client_id(), "client_secret": config.gmail_client_secret(),
                                 "refresh_token": refresh, "grant_type": "refresh_token"})
    if payload.get("error") == "invalid_grant":
        token_path().unlink(missing_ok=True)
        raise DriveAuthorizationError("Die Drive-Anmeldung ist abgelaufen. Unter Einstellungen neu verbinden.")
    access = str(payload.get("access_token") or "")
    if not access:
        raise DriveError(f"Drive-Zugriff nicht erneuerbar ({_error(payload)})")
    stored.update(access_token=access, expires_at=(dt.datetime.now(dt.UTC)
                  + dt.timedelta(seconds=int(payload.get("expires_in") or 0))).isoformat())
    _write(stored)
    return access


def disconnect(*, call=_call) -> None:
    stored = _read()
    if stored.get("refresh_token"):
        try:
            call(_REVOKE, form={"token": stored["refresh_token"]})
        except DriveError:
            _log.warning("Drive token deleted locally but not confirmed revoked")
    token_path().unlink(missing_ok=True)


def _quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


ROOT_LABEL = "5. Mandaten"


def folder_name(name: str) -> str:
    """The folder's name for a mandate: its name, a pasted website as its domain."""
    text = " ".join(str(name or "").split())
    if re.match(r"(?i)^https?://", text):
        host = urllib.parse.urlsplit(text).hostname or text
        text = host.removeprefix("www.")
    return text.replace("/", "-").strip() or "Mandant"


def folder_url(folder_id: str) -> str:
    return f"https://drive.google.com/drive/folders/{urllib.parse.quote(folder_id, safe='')}"


def _usable(folder_id: str, *, access: str, call) -> bool:
    """Whether a remembered folder still exists, out of the bin."""
    meta = call(f"{_FILES}/{urllib.parse.quote(folder_id, safe='')}?fields=id,trashed,mimeType&supportsAllDrives=true",
                token=access)
    return not meta.get("error") and not meta.get("trashed") and meta.get("mimeType") == _FOLDER


def ensure_folder(name: str, known: str = "", *, access: str, call=_call) -> str:
    """The mandate's folder under "5. Mandaten": the remembered one, else the one
    already there under its name, else a new one."""
    if known and _usable(known, access=access, call=call):
        return known
    root, wanted = config.DRIVE_CLIENTS_FOLDER, folder_name(name)
    query = (f"'{_quote(root)}' in parents and name = '{_quote(wanted)}' and mimeType = '{_FOLDER}' and trashed = false")
    found = call(f"{_FILES}?" + urllib.parse.urlencode({
        "q": query, "fields": "files(id,name)", "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true", "corpora": "allDrives"}), token=access)
    if found.get("error"):
        raise DriveError(f"Ordner „{ROOT_LABEL}“ nicht lesbar ({_error(found)})")
    if found.get("files"):
        return str(found["files"][0]["id"])
    made = call(f"{_FILES}?supportsAllDrives=true", body=json.dumps(
        {"name": wanted, "mimeType": _FOLDER, "parents": [root]}).encode(), content_type="application/json", token=access)
    if made.get("error") or not made.get("id"):
        raise DriveError(f"Mandantenordner nicht anlegbar ({_error(made)})")
    return str(made["id"])


def client_folder(session, client, *, access: str = "", call=_call) -> str:
    """The mandate's folder id, made or found and remembered on the client."""
    access = access or token(call=call)
    folder = ensure_folder(client.name, client.drive_folder_id or "", access=access, call=call)
    if folder != client.drive_folder_id:
        client.drive_folder_id = folder
        session.commit()
    return folder


def provide_folder(client_id: int) -> None:
    """Make a new mandate's folder right away. Run on a worker thread after the
    mandate is created; quiet when Drive is not connected, because the folder is
    then made on the first export instead."""
    if not configured() or connected() is None:
        return
    from . import db
    from .models import Client

    with db.session_factory()() as session:
        client = session.get(Client, client_id)
        if client is None or client.is_competitor:
            return
        try:
            client_folder(session, client)
        except DriveError as exc:
            _log.warning("Drive folder for client %s not made: %s", client_id, exc)


def provide_folder_later(client_id: int) -> None:
    """:func:`provide_folder` on a daemon thread, so creating a mandate never waits on Drive."""
    import threading

    try:
        threading.Thread(target=provide_folder, args=(client_id,), daemon=True,
                         name=f"newspulse-drive-folder-{client_id}").start()
    except RuntimeError:
        _log.warning("Drive folder for client %s deferred to the first export", client_id)


DOC = "application/vnd.google-apps.document"


def upload(session, client, filename: str, mime: str, data: bytes, *, as_doc: bool = False,
           call=_call) -> tuple[str, str]:
    """Put one file into the mandate's folder; ``(file id, link to open it)``.

    ``as_doc`` has Drive turn a Word file into a Google Doc, which is what lets
    the client comment on it and change it in the browser.
    """
    access = token(call=call)
    folder = client_folder(session, client, access=access, call=call)
    boundary = f"rauteos-{uuid.uuid4().hex}"
    fields = {"name": filename.removesuffix(".docx") if as_doc else filename, "parents": [folder]}
    if as_doc:
        fields["mimeType"] = DOC
    meta = json.dumps(fields).encode()
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta
            + f"\r\n--{boundary}\r\nContent-Type: {mime}\r\n\r\n".encode() + data + f"\r\n--{boundary}--".encode())
    made = call(f"{_UPLOAD}?uploadType=multipart&supportsAllDrives=true&fields=id,webViewLink", body=body,
                content_type=f"multipart/related; boundary={boundary}", token=access)
    if made.get("error") or not made.get("id"):
        raise DriveError(f"Datei nicht hochgeladen ({_error(made)})")
    return str(made["id"]), str(made.get("webViewLink") or f"https://docs.google.com/document/d/{made['id']}/edit")


@dataclass(frozen=True)
class Revision:
    """What Drive says about a document now."""
    gone: bool
    modified_at: str = ""
    modified_by: str = ""
    by_us: bool = False


def file_state(file_id: str, *, call=_call) -> Revision:
    access = token(call=call)
    quoted = urllib.parse.quote(file_id, safe="")
    meta = call(f"{_FILES}/{quoted}?fields=trashed,modifiedTime,lastModifyingUser(displayName,emailAddress,me)"
                "&supportsAllDrives=true", token=access)
    error = meta.get("error")
    if isinstance(error, dict) and error.get("code") == 404:
        return Revision(gone=True)
    if error:
        raise DriveError(f"Dokument nicht lesbar ({_error(meta)})")
    user = meta.get("lastModifyingUser") or {}
    return Revision(gone=bool(meta.get("trashed")), modified_at=str(meta.get("modifiedTime") or ""),
                    modified_by=str(user.get("displayName") or user.get("emailAddress") or ""),
                    by_us=bool(user.get("me")))


def doc_text(file_id: str, *, call=_call, fetch=None) -> str:
    """A Google Doc's text as it stands, suggestions not yet accepted left out."""
    access = token(call=call)
    quoted = urllib.parse.quote(file_id, safe="")
    raw = (fetch or _bytes)(f"{_FILES}/{quoted}/export?mimeType=text%2Fplain", access=access)
    return raw.decode("utf-8-sig", "replace").replace("\r\n", "\n").strip()


def comments(file_id: str, *, call=_call) -> list[dict]:
    """The comments on a document, each with its replies, oldest first."""
    access = token(call=call)
    quoted = urllib.parse.quote(file_id, safe="")
    fields = ("comments(id,content,resolved,createdTime,quotedFileContent/value,author/displayName,"
              "replies(content,createdTime,author/displayName)),nextPageToken")
    found: list[dict] = []
    page = ""
    for _ in range(10):
        query = {"fields": fields, "pageSize": "100", "includeDeleted": "false"}
        if page:
            query["pageToken"] = page
        answer = call(f"{_FILES}/{quoted}/comments?" + urllib.parse.urlencode(query), token=access)
        if answer.get("error"):
            raise DriveError(f"Kommentare nicht lesbar ({_error(answer)})")
        for row in answer.get("comments") or ():
            found.append(dict(
                id=str(row.get("id") or ""), author=str((row.get("author") or {}).get("displayName") or ""),
                text=str(row.get("content") or ""), quoted=str((row.get("quotedFileContent") or {}).get("value") or ""),
                resolved=bool(row.get("resolved")), at=str(row.get("createdTime") or ""),
                replies=[dict(author=str((reply.get("author") or {}).get("displayName") or ""),
                              text=str(reply.get("content") or ""), at=str(reply.get("createdTime") or ""))
                         for reply in row.get("replies") or ()]))
        page = str(answer.get("nextPageToken") or "")
        if not page:
            break
    return found


def _bytes(url: str, *, access: str) -> bytes:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {access}"})
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:  # noqa: S310 - fixed Google endpoint
            return response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise DriveError("Datei aus Drive nicht ladbar") from exc


#: Google's own formats have no bytes of their own; a mail gets them as these.
_EXPORTS = {"application/vnd.google-apps.document": ("application/pdf", ".pdf"),
            "application/vnd.google-apps.spreadsheet": ("application/pdf", ".pdf"),
            "application/vnd.google-apps.presentation": ("application/pdf", ".pdf")}


def client_files(session, client, *, call=_call) -> list[dict]:
    """The files in the mandate's folder under "5. Mandaten", newest first."""
    access = token(call=call)
    folder = client_folder(session, client, access=access, call=call)
    found = call(f"{_FILES}?" + urllib.parse.urlencode({
        "q": f"'{_quote(folder)}' in parents and trashed = false and mimeType != '{_FOLDER}'",
        "fields": "files(id,name,mimeType,size,modifiedTime,webViewLink)", "orderBy": "modifiedTime desc",
        "pageSize": "100", "supportsAllDrives": "true", "includeItemsFromAllDrives": "true", "corpora": "allDrives"}),
        token=access)
    if found.get("error"):
        raise DriveError(f"Kundenordner nicht lesbar ({_error(found)})")
    return [dict(id=f["id"], name=f["name"], mime=f.get("mimeType", ""), size=int(f.get("size") or 0),
                 modified=f.get("modifiedTime", ""), url=f.get("webViewLink", "")) for f in found.get("files") or ()]


def download(file_id: str, *, call=_call, fetch=None) -> tuple[str, str, bytes]:
    """``(filename, mime, bytes)`` of one Drive file, Google formats as PDF."""
    access = token(call=call)
    quoted = urllib.parse.quote(file_id, safe="")
    meta = call(f"{_FILES}/{quoted}?fields=name,mimeType&supportsAllDrives=true", token=access)
    if meta.get("error"):
        raise DriveError(f"Datei nicht gefunden ({_error(meta)})")
    name, mime = str(meta.get("name") or "Anhang"), str(meta.get("mimeType") or "application/octet-stream")
    read = fetch or _bytes
    if mime in _EXPORTS:
        target, suffix = _EXPORTS[mime]
        data = read(f"{_FILES}/{quoted}/export?" + urllib.parse.urlencode({"mimeType": target}), access=access)
        return (name if name.endswith(suffix) else name + suffix), target, data
    return name, mime, read(f"{_FILES}/{quoted}?alt=media&supportsAllDrives=true", access=access)
