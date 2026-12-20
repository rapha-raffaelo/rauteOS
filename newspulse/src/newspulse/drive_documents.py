"""Released texts in the client's hands: put into Drive, read back from it.

"wichtig ist dass nur finale assets in der drive gespeichert werden ... dass ein
kunde dann im Gdrive kommentare hinzufügen kann oder änderungen macht, und dann
rauteOS die neusten stand erkennt."

So a text goes to Drive only once it is released, and as a Google Doc, because
that is what the client can comment on and change in a browser. It goes once:
asking again returns the same document, since that is the one the client is
working in. What happens there afterwards is read back, never written over the
released text: that row is the record of what raute+kopf released. The page
shows both, and says when the client's version has moved away from it.
"""
from __future__ import annotations

import datetime as dt
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import drive_link
from .asset_export import DOCX
from .models import Asset, Client, DriveDocument, Outreach

_log = logging.getLogger(__name__)

#: How long a reading counts as current when the page asks.
FRESH = dt.timedelta(minutes=1)
#: How long after the upload the scheduler keeps reading a document back.
WATCHED_FOR = dt.timedelta(days=120)

ONLY_RELEASED = "Nur freigegebene Assets kommen in Drive. Erst freigeben, dann ablegen."


class Refused(ValueError):
    """The text may not go to Drive."""


def find(session: Session, text_type: str, text_id: int) -> DriveDocument | None:
    return session.scalars(select(DriveDocument).where(
        DriveDocument.text_type == text_type, DriveDocument.text_id == text_id)).first()


def put(session: Session, client: Client, text_type: str, row: Asset | Outreach, filename: str, docx: bytes,
        *, call=None) -> DriveDocument:
    """The text's Google Doc in the mandate's folder: the one already there, or a new one."""
    if row.released_at is None:
        raise Refused(ONLY_RELEASED)
    existing = find(session, text_type, row.id)
    if existing is not None and not existing.gone:
        return existing
    kwargs = {"call": call} if call else {}
    file_id, url = drive_link.upload(session, client, filename, DOCX, docx, as_doc=True, **kwargs)
    if existing is not None:
        session.delete(existing)
        session.flush()
    document = DriveDocument(client_id=client.id, text_type=text_type, text_id=row.id, file_id=file_id, url=url,
                             uploaded_at=dt.datetime.now(dt.UTC), comments=[])
    session.add(document)
    session.commit()
    try:
        document.baseline_text = drive_link.doc_text(file_id, **kwargs)
        refresh(session, document, call=call)
    except drive_link.DriveError as exc:
        _log.warning("Drive document %s stored but not read back: %s", file_id, exc)
    session.commit()
    return document


def _when(stamp: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")) if stamp else None
    except ValueError:
        return None


def refresh(session: Session, document: DriveDocument, *, call=None) -> DriveDocument:
    """Read the document's state, text and comments back from Drive."""
    kwargs = {"call": call} if call else {}
    now = dt.datetime.now(dt.UTC)
    state = drive_link.file_state(document.file_id, **kwargs)
    document.checked_at = now
    if state.gone:
        document.gone = True
        session.commit()
        return document
    modified = _when(state.modified_at)
    if modified is None or document.drive_modified_at is None or modified != _aware(document.drive_modified_at):
        document.drive_text = drive_link.doc_text(document.file_id, **kwargs)
        document.drive_modified_at = modified
        document.drive_modified_by = "" if state.by_us else state.modified_by
    if not document.baseline_text:
        # The read right after the upload failed: the first one that works is
        # the baseline, or nothing could ever count as changed.
        document.baseline_text = document.drive_text
    document.comments = drive_link.comments(document.file_id, **kwargs)
    session.commit()
    return document


def _aware(stamp: dt.datetime) -> dt.datetime:
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=dt.UTC)


def refresh_if_stale(session: Session, document: DriveDocument) -> DriveDocument:
    checked = document.checked_at
    if checked is not None and dt.datetime.now(dt.UTC) - _aware(checked) < FRESH:
        return document
    return refresh(session, document)


def refresh_all(session: Session) -> int:
    """The scheduler's pass: every document still in the client's hands. One that
    fails is logged and skipped, so a deleted file cannot hold up the rest."""
    if not drive_link.configured() or drive_link.connected() is None:
        return 0
    since = dt.datetime.now(dt.UTC) - WATCHED_FOR
    read = 0
    for document in session.scalars(select(DriveDocument).where(
            DriveDocument.gone.is_(False), DriveDocument.uploaded_at >= since)).all():
        try:
            refresh(session, document)
            read += 1
        except drive_link.DriveError as exc:
            session.rollback()
            _log.warning("Drive document %s not read back: %s", document.file_id, exc)
    return read


def _plain(text: str) -> str:
    return "\n".join(line.strip() for line in (text or "").splitlines() if line.strip())


def view(document: DriveDocument | None) -> dict | None:
    """What the page shows: where the document is, whether the client changed it,
    and the comments still open."""
    if document is None:
        return None
    open_comments = [c for c in document.comments or () if not c.get("resolved")]
    return dict(
        url=document.url, uploaded_at=_iso(document.uploaded_at), checked_at=_iso(document.checked_at),
        gone=document.gone,
        changed=bool(document.baseline_text) and _plain(document.drive_text) != _plain(document.baseline_text),
        # Someone other than RauteOS's own account worked on it: a suggestion or
        # a format change leaves the exported text as it was, and still matters.
        touched=bool(document.drive_modified_by),
        modified_at=_iso(document.drive_modified_at), modified_by=document.drive_modified_by,
        text=document.drive_text, comments=open_comments,
        resolved=len(document.comments or ()) - len(open_comments))


def _iso(stamp: dt.datetime | None) -> str:
    return _aware(stamp).isoformat() if stamp else ""
