"""The Settings view: client CRUD, feeds, run status.

One page (``/settings``) that is the operator's whole control surface:

* **Clients** — add, edit and (soft-)deactivate portfolio companies through the
  NP-02 CRUD service; deactivation never touches the client's archive.
* **Feeds** — the registered feed list (``feeds_default.toml``) with a per-feed
  active toggle, the active set persisted to the ``settings`` table.
* **Runs** — the most recent ``runs`` rows (status, articles_found, errors) so the
  agent can see at a glance whether this morning's sweep succeeded.

Settings persistence lives here as small ``get_*``/``set_*`` helpers over the
key/value ``settings`` table; they are the read/write seam the daily job (NP-06)
uses for the active feeds.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import secrets
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import quote, urlparse

from ..react_pages import render as render_react

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import JSONResponse, HTMLResponse, PlainTextResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ... import (
    angles,
    brain,
    drive_guides,
    config,
    gmail_link,
    guide,
    industry,
    job,
    mailbox,
    media_reload,
    outreach,
    pitch,
    profile_refresh,
    rivals,
    themes,
    visibility,
)
from ...analyzer import get_analyzer
from ...db import get_session
from ...clients import (
    create_client,
    deactivate_client,
    list_clients,
    update_client,
)
from ...feeds import load_feeds
from ...outlets import tier_for
from ...logos import fetch_logo, normalize_website
from ...models import (
    DEFAULT_COUNTRY,
    BrainOverride,
    Category,
    Client,
    Run,
    Setting,
)
from .. import redirects, runlock, themework
from .. import spawn
from ..app import get_db

router = APIRouter()

# --- Named constants (the "why" lives next to each) ----------------------------

# settings-table keys. Kept here so the read/write helpers and any future consumer
# name a setting by constant, never by a bare string spread across the package.
# Feeds are persisted as the *deactivated* set (a deny-list), not the active set:
# storing which feeds the operator switched OFF means a feed later added to the
# registry is active by default — the operator never deselected it — instead of
# silently dropping off the moment the feed form was saved once.
_INACTIVE_FEEDS_KEY = "inactive_feeds"

# Recent runs shown in the history table — enough to eyeball a week-plus of daily
# sweeps without paging the whole (unbounded) runs history into one page.
_RUN_HISTORY_LIMIT = 10

# Rows rendered in the import preview. A large sheet parses fine, but rendering
# every row into one HTML table is unbounded; the preview only needs to let the
# operator eyeball that the mapping is right, so it is capped and the total noted.
_PREVIEW_ROW_LIMIT = 100

# POST-Redirect-GET status: a successful mutation redirects so a browser refresh
# re-GETs the page instead of re-submitting the form.
_SEE_OTHER = 303


class GmailNotice(StrEnum):
    """What the mailbox panel says after a round trip to Google.

    A typed set rather than free text in a query string: the value travels
    through the browser, so it decides which German sentence is rendered and must
    never be one an attacker gets to write.
    """

    CONNECTED = "verbunden"
    DECLINED = "abgelehnt"
    STATE = "state"
    FAILED = "fehler"
    DISCONNECTED = "getrennt"
    # Disconnected here, but Google did not confirm the revocation. Its own
    # notice, because "getrennt" would otherwise claim something that may not be
    # true of the token still sitting in the Google account.
    NOT_REVOKED = "widerruf-offen"
    # Nothing was connected, so there was nothing to revoke — a double-submitted
    # form or a stale tab. Its own notice too, and a calm one: reporting it as an
    # unconfirmed revocation sent the operator to search their Google account for
    # a permission that was already gone.
    NOTHING = "nichts-verbunden"


# What each revocation outcome says on the panel. A mapping rather than a chain
# of ifs, so a fourth outcome cannot silently fall through to "everything fine".
_REVOCATION_NOTICE: dict[gmail_link.Revocation, GmailNotice] = {
    gmail_link.Revocation.REVOKED: GmailNotice.DISCONNECTED,
    gmail_link.Revocation.REFUSED: GmailNotice.NOT_REVOKED,
    gmail_link.Revocation.NOTHING: GmailNotice.NOTHING,
}


# The one-attempt ``state``, held in a cookie for the length of the consent
# screen. A cookie rather than a module variable because it belongs to the
# browser that started the flow, and it must be there again when Google sends
# that same browser back — a restart in between correctly costs the attempt.
_GMAIL_STATE_COOKIE = "newspulse_gmail_state"
# Ten minutes: consent is one screen, and a stale state that outlives the tab it
# was issued for is a replay window for no benefit.
_GMAIL_STATE_MAX_AGE = 600
# Lax, not strict: Google's callback is a top-level GET from another site, and a
# strict cookie would not be sent with it — the flow would refuse every callback.
_GMAIL_COOKIE_SAMESITE = "lax"

# Google's own word for "the person pressed Abbrechen".
_GMAIL_DECLINED = "access_denied"

# A cross-site POST is refused with this rather than redirected: a redirect would
# tell the attacking page that the request was even routed, and the operator is
# not the one reading this response.
_FORBIDDEN = 403

# Where the panel points when the integration is not configured. The deployment
# note is a repository file rather than a page this app serves, so the link goes
# to the repository copy; there is nothing to read at runtime and pretending
# otherwise would be a dead link inside the product.
#
# The path is named separately and rendered *beside* the link, because the host
# and owner in this URL are the ones this repository happens to live under today:
# a fork or a rename turns the link into a 404, and then the file name is the only
# thing left that still leads anywhere.
DEPLOYMENT_DOC_PATH = "newspulse/docs/deployment.md"
DEPLOYMENT_DOC_URL = (
    f"https://github.com/rapha-raffaelo/rauteOS/blob/main/{DEPLOYMENT_DOC_PATH}"
    "#the-mailbox-gmail"
)

_log = logging.getLogger(__name__)

# Backfill windows offered in the dashboard. A sweep only widens which *fetched*
# items are accepted — a feed still returns only what it currently syndicates —
# so these are best-effort catch-up windows, not a guarantee of N days of history.
#
# 90 is the onboarding window. Adding a mandate is the one moment the archive is
# supposed to fill *backwards*, and a Google News search still lists a company's
# coverage for months: a newly added client's launch coverage was 79 days old, so
# every window on offer returned nothing and the mandate looked unmonitored. The
# upper bound stays a fixed choice rather than a free-text field because a sweep
# analyses everything it accepts, and a year would spend the subscription on
# coverage nobody asked to re-read.
BACKFILL_DAYS = (10, 15, 30, 90)

# One sweep at a time (see web.runlock for why the lock lives there now: the
# layout needs the same signal to draw the header spinner, and it cannot import a
# route to get it). Re-exported under the old name so the tests and call sites
# that reach for ``settings._run_guard`` keep working.
_run_guard = runlock.guard

# The categories a mandate may mute, as the analyzer stores them. Read off the
# enum so a new category cannot quietly become unmutable.
_CATEGORY_VALUES = tuple(c.value for c in Category)


# Which mandates are still being set up, and what happened to the ones that
# finished. Onboarding runs on a worker thread and takes minutes; the only signal
# was the global "Läuft…" in the header, which does not distinguish "the nightly
# sweep is running" from "the client I just created is being filled in". A person
# who has just submitted a form and sees nothing about it concludes the form did
# nothing. In memory rather than a schema change: it describes one background
# job, and forgetting it on restart is correct.
_onboarding: dict[int, str] = {}


def _onboard(client_id: int, name: str) -> None:
    """Fetch a newly created client's recent coverage on a worker thread.

    Waits for the guard rather than giving up on it: a mandate created while the
    daily sweep is running should still arrive with coverage, just a few minutes
    later. Blocking is safe here — this is a daemon thread, and the only thing
    waiting on it is the archive filling in.

    The industry is settled first, because everything after it depends on the
    field: the topic radar scopes its query with it, and the archive linking
    refuses to run without it. A mandate created with the field blank would
    otherwise be onboarded into exactly the state that produces no market
    material and no impulses.
    """
    _onboarding[client_id] = "wartet"
    try:
        with runlock.guard:
            _onboarding[client_id] = "läuft"
            with get_session() as session:
                client = session.get(Client, client_id)
                if client is None:  # deleted between creation and this thread
                    _onboarding.pop(client_id, None)
                    return
                _settle_industry(session, client)
                themes.settle(session, client)
                stored = job.backfill_client(session, client)
                _log.info("onboarding fetch for %r stored %d article(s)", name, stored)
                _onboarding[client_id] = "profil"
                _research_profile(session, client)
                _seed_visibility(session, client)
                _onboarding[client_id] = "entwürfe"
                _first_drafts(session, client)
                _onboarding[client_id] = f"fertig:{stored}"
    except Exception as exc:  # noqa: BLE001 — a worker thread must never die silently
        # A failed setup must not read as "this mandate simply has no press".
        _onboarding[client_id] = f"fehler:{exc}"
        _log.exception("onboarding fetch for %r failed", name)


def _research_profile(session: Session, client: Client) -> None:
    """Read the mandate's profile once, here, and write in what it found.

    "der gesamte Content bereits beim Onboarding gescraped." It used to wait for
    the nightly pass's own clock: a mandate created on a Tuesday had a blank
    profile until it came round, and every text written in between was written
    off nothing. The consultant creating it is standing there — that is the
    moment to spend the call.

    Written in, not merely proposed, under the same rule the portfolio pass
    uses: only sourced values, and never over something a person typed.

    Guarded and swallowed like the two steps above it. A mandate must still be
    onboarded when the research is unavailable, and an empty profile is a
    smaller problem than a half-created client.
    """
    from ...models import CustomerOnboardingJob
    if session.get(CustomerOnboardingJob, client.id):
        return  # The durable public-research workflow owns this new mandate.
    try:
        profile_refresh.refresh(session, client, now=dt.datetime.now(dt.UTC))
        written = profile_refresh.adopt(
            session, client, proposed_by=config.review_model()
        )
        _log.info(
            "onboarding profile for %r: %d field(s) filled", client.name, len(written)
        )
    except Exception as exc:  # noqa: BLE001 — onboarding must not depend on it
        session.rollback()
        _log.warning("onboarding profile research for %r failed: %s", client.name, exc)


def _seed_visibility(session: Session, client: Client) -> None:
    """Give the new mandate a question set, so the KI-Sichtbarkeit page measures.

    "die KI-Sichtbarkeit bei jedem Setup automatisch zeigen." Without an accepted
    question :func:`newspulse.visibility.due` answers False, so the sweep passes
    the mandate over every morning and the page stands empty — measured, five of
    seven mandates had zero questions and zero runs. The nightly sweep seeds too;
    here it happens while the consultant is still standing there, rather than
    waiting for the clock to come round.

    After the profile, because the questions are built from it: seeded before,
    they would be built from an empty record and would have to be thrown away.

    Guarded and swallowed like every other step in this thread. A mandate must
    still be onboarded when the proposer is unavailable, and the sweep will seed
    it the next morning.
    """
    try:
        seeded = visibility.seed(session, client)
        _log.info(
            "onboarding visibility for %r: %d question(s) seeded",
            client.name,
            len(seeded),
        )
    except Exception as exc:  # noqa: BLE001 — onboarding must not depend on it
        session.rollback()
        _log.warning("onboarding visibility seed for %r failed: %s", client.name, exc)


def _settle_industry(session: Session, client: Client) -> None:
    """Give a new mandate a searchable industry if it arrived without one.

    The step itself is :func:`newspulse.industry.settle`, shared with the sweep:
    living only here it ran exactly once, down one path, and everything created
    any other way kept an empty field forever. Failures are logged and swallowed
    — a mandate must still be onboarded if the classifier is unavailable.
    """
    try:
        industry.settle(session, client)
    except Exception as exc:  # noqa: BLE001 — onboarding must not depend on it
        _log.warning("industry classification for %r failed: %s", client.name, exc)


def _first_drafts(session: Session, client: Client) -> None:
    """Give a brand-new mandate a position and a message to send it as.

    "Sobald ein Mandant angelegt ist, sollte eigentlich immer ein Impuls und eine
    Empfehlung platziert sein — das sollte nie leer sein."

    Until now the page was empty until the next nightly sweep, which is a poor
    first impression of a tool whose whole promise is "here is what to say". The
    steps run in the order their inputs arrive: the archive is linked to the
    client's themes first (the backfill has just stored coverage and the industry
    is settled, so there is finally something to match against), then the
    positioning from that market material, then the letter that carries it to the
    first recipient the pitch list can name.

    That last step used to be a separate "recommendation" read off the client's
    own press. It is the same material — the coverage is what makes a stranger's
    pitch credible — doing a job instead of describing one.

    Attempted, not guaranteed. With no market material the model has nothing to
    position against and says so, and manufacturing an opening to fill the panel
    is the one thing this feature must never do. Each step is isolated: a mandate
    must still arrive if one of them fails.
    """
    now = dt.datetime.now(dt.UTC)
    try:
        linked = job.link_archive_to_themes(
            session, [client], now - job.IMPULSE_LOOKBACK, now
        )
        _log.info("onboarding linked %d archived article(s) for %r", linked, client.name)
    except Exception:  # noqa: BLE001 — one step must not take the others with it
        _log.exception("archive linking during onboarding failed for %r", client.name)

    try:
        job._refresh_impulses(session, [client], [], now=now)
    except Exception:  # noqa: BLE001
        _log.exception("first impulse for %r failed", client.name)

    try:
        # Only if there is a position to carry. Without an impulse there is
        # nothing to personalise, and a letter with no thesis in it is a form.
        first = angles.latest(session, client.id)
        if first is not None:
            targets = pitch.targets_for(session, client, first)
            target = targets[0] if targets else None
            message = outreach.draft(session, client, first, target)
            review = reviewed_by = None
            try:
                review, reviewed_by = outreach.crosscheck(
                    session, client, first, message, target
                )
            except Exception as exc:  # noqa: BLE001 — no key, no network, no loss
                _log.info("first message for %r not cross-checked: %s", client.name, exc)
            # And against the client's own guide, the same pass the advisory
            # worker runs. Today a mandate created by ``_parse_client_form`` has
            # no ``comms_guide``, so this costs nothing — ``guide_check`` returns
            # the not-checked state without reaching a model. It is wired anyway
            # because the day a mandate does arrive with a guide on it (an import,
            # a template, a re-onboarding) this letter would otherwise be the one
            # nobody ever read against it, and the page would say so about a
            # mandate that had a guide all along. A comment cannot enforce that;
            # the call can.
            guide_verdict, guide_checked_by = outreach.guide_check(client, message)
            outreach.store(
                session, client, first, message, target,
                review=review, reviewed_by=reviewed_by or "",
                guide_verdict=guide_verdict, guide_checked_by=guide_checked_by,
            )
            _log.info("first message for %r written", client.name)
    except Exception:  # noqa: BLE001
        _log.exception("first message for %r failed", client.name)


def _start_onboarding(client_id: int, name: str) -> None:
    """Kick off the onboarding fetch without holding up the form response.

    A new mandate is empty until something is fetched for it, and fetching plus
    analysing takes minutes — far too long to leave a form submission hanging. The
    header's spinner covers the wait, because this holds the same guard a sweep
    does.
    """
    threading.Thread(
        target=_onboard,
        args=(client_id, name),
        daemon=True,
        name=f"newspulse-onboard-{client_id}",
    ).start()


def _execute_run(since_days: int | None) -> None:
    """Run one sweep on a worker thread; always release the guard.

    A sweep takes minutes (40+ feed fetches plus a `claude` call per batch), far
    longer than a request should hold a connection open, so the route starts this
    and returns immediately. It opens its own session: the request-scoped one is
    closed the moment the response is sent.
    """
    try:
        job.setup_logging()
        since = job.lookback_since(since_days) if since_days is not None else None
        with get_session() as session:
            report = job.run(session, analyzer=get_analyzer(), since=since)
        _log.info(
            "dashboard-triggered run finished: status=%s new_articles=%d",
            report.status.value,
            report.new_articles,
        )
    except Exception:  # noqa: BLE001 — a worker thread must never die silently
        _log.exception("dashboard-triggered run failed before it could report")
    finally:
        _run_guard.release()

# A country is an ISO 3166-1 alpha-2 code (the model column is String(2)); the CRUD
# form enforces the width the same way the import does, since SQLite ignores it.
_COUNTRY_CODE_LEN = 2

# A delimited CRUD-form cell (aliases/keywords/alert_topics) splits on comma or
# semicolon — the same rule the sheet importer uses — so the agent types whichever.
_LIST_DELIMITER = re.compile(r"[;,]")


# --- settings-table service ----------------------------------------------------
#
# Small helpers over the key/value ``settings`` table. Writing a setting touches
# only that table, never any ``analyses`` row.


def _upsert_setting(session: Session, key: str, value: str) -> None:
    """Insert or update one settings row in place (no duplicate keys)."""
    setting = session.get(Setting, key)
    if setting is None:
        session.add(Setting(key=key, value=value))
    else:
        setting.value = value


def get_active_feed_names(session: Session, all_feeds: Iterable) -> set[str]:
    """The set of feed names currently active: every registered feed minus the ones
    the operator has explicitly deactivated.

    Storing the *deactivated* set (see ``_INACTIVE_FEEDS_KEY``) means the default —
    no stored value, or a corrupt one — is "all feeds active", and a feed added to
    the registry after the last save is active by default rather than silently off.
    """
    all_names = {feed.name for feed in all_feeds}
    setting = session.get(Setting, _INACTIVE_FEEDS_KEY)
    if setting is None or setting.value is None:
        return all_names
    try:
        inactive = json.loads(setting.value)
    except json.JSONDecodeError:
        return all_names
    if not isinstance(inactive, list):
        return all_names
    return all_names - set(inactive)


def set_active_feed_names(
    session: Session, active_names: Iterable[str], all_names: Iterable[str]
) -> None:
    """Persist which feeds are active by storing their *complement* — the feeds the
    operator switched off — as a sorted JSON list (stable, diff-friendly).

    ``active_names`` is intersected with ``all_names`` first so a stale name from an
    old form can't linger, and the stored deny-list is exactly the registered feeds
    the operator left unchecked.
    """
    known = set(all_names)
    inactive = sorted(known - (set(active_names) & known))
    _upsert_setting(session, _INACTIVE_FEEDS_KEY, json.dumps(inactive))
    session.commit()


# --- View models ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RunView:
    """One row in the run-history table (times stored UTC, rendered local)."""

    started_at: dt.datetime
    finished_at: dt.datetime | None
    status: str
    articles_found: int
    errors: list[str]

    @property
    def is_running(self) -> bool:
        return self.finished_at is None


@dataclass(frozen=True, slots=True)
class FeedView:
    """One registered feed plus whether it is currently active."""

    name: str
    url: str
    industry: str | None
    active: bool


@dataclass(frozen=True, slots=True)
class _HeaderRun:
    """The base-template header's last-run summary (base.html field contract)."""

    ran_at: dt.datetime
    is_running: bool
    status: str
    articles_checked: int
    feed_errors: int


def _fetch_runs(session: Session, limit: int) -> list[RunView]:
    """The most recent ``limit`` runs, newest first, times as stored (UTC)."""
    runs = (
        session.execute(select(Run).order_by(Run.started_at.desc()).limit(limit))
        .scalars()
        .all()
    )
    return [
        RunView(
            # Left in UTC: the template's de_datetime/de_time filters convert to
            # the reader's zone, so the conversion lives in exactly one place
            # (see web.app._local) instead of once per view that renders a time.
            started_at=run.started_at,
            finished_at=run.finished_at,
            status=run.status.value,
            articles_found=run.articles_found,
            errors=list(run.errors),
        )
        for run in runs
    ]


def _header_from_runs(runs: list[RunView]) -> _HeaderRun | None:
    """Derive the header last-run summary from the already-fetched run history."""
    if not runs:
        return None
    latest = runs[0]
    return _HeaderRun(
        ran_at=latest.finished_at or latest.started_at,
        is_running=latest.is_running,
        status=latest.status,
        articles_checked=latest.articles_found,
        feed_errors=len(latest.errors),
    )


@dataclass(frozen=True, slots=True)
class BlockView:
    """One brain block as the settings panel shows it.

    ``text`` is what a prompt composes today, whichever source it came from, so
    the panel cannot show one thing while the model reads another.
    """

    key: str
    text: str
    is_override: bool
    #: An override whose shipped default is gone — a block renamed in the
    #: repository while an override for the old key was still live. Shown rather
    #: than hidden: it is the one state in which an edit nobody can find is still
    #: in force.
    is_orphan: bool
    changed_at: dt.datetime | None
    changed_by: str
    #: Whether ``changed_by`` is the sentinel rather than a person's name, so the
    #: template knows which of the two to put through the translation lookup.
    #: See :func:`_author_is_sentinel`.
    changed_by_is_sentinel: bool
    #: The brain version this text has been in force since, or None if the block
    #: has never been changed and is simply what the repository ships.
    version: int | None


@dataclass(frozen=True, slots=True)
class BlockChange:
    """One entry in a block's history, with the wording it put in force."""

    version: int
    changed_at: dt.datetime
    changed_by: str
    changed_by_is_sentinel: bool
    #: The wording this change put in force, or "" for a revert whose shipped
    #: default no longer exists — the one case where there is nothing to show and
    #: the template says so rather than rendering an empty box.
    text: str
    is_revert: bool


def _author_is_sentinel(name: str) -> bool:
    """Whether an author is the no-named-user fallback rather than a person.

    The panel used to render every author through the translation lookup, which
    works for "mensch" — that is why the entry exists — and is wrong for
    everything else. ``NEWSPULSE_AUTH_USER`` is a value an operator chooses, and
    one that happened to collide with a German UI key would show the author of a
    change as an unrelated English word: a user named "Vorgabe" appearing in the
    history as "Shipped". Only the sentinel is chrome.
    """
    return name == brain._ANONYMOUS_EDITOR


def _brain_blocks(session: Session) -> list[BlockView]:
    """Every block the tool has: what it says, where it came from, when it moved."""
    shipped = brain.shipped()
    overrides = brain.stored(session)
    changes = brain.latest(session)
    views: list[BlockView] = []
    for key in [*sorted(shipped), *brain.orphaned(overrides)]:
        change = changes.get(key)
        author = change.edited_by if change is not None else ""
        views.append(
            BlockView(
                key=key,
                text=overrides[key] if key in overrides else shipped.get(key, ""),
                is_override=key in overrides,
                is_orphan=key not in shipped,
                changed_at=change.edited_at if change is not None else None,
                changed_by=author,
                changed_by_is_sentinel=_author_is_sentinel(author),
                version=change.version if change is not None else None,
            )
        )
    return views


def _brain_history(session: Session, key: str) -> list[BlockChange]:
    """One block's recorded changes, newest first, each with its own wording.

    A revert carries no text of its own — it is the absence of an override — so
    it renders the shipped wording it restored. A date alone would say a change
    happened and nothing about what the house believed afterwards, which is the
    only question anyone opens a history to answer.

    Two honest limits. The shipped text is today's, not the one that shipped on
    the day of the revert: the file's wording at that moment is not stored
    anywhere this can read, and git holds the lineage. And for an orphan there is
    no shipped text at all, which used to render as an empty ``<pre>`` — a
    version, a date and an author with nothing readable beside them. That case is
    now empty on purpose and the template names it.
    """
    shipped_text = brain.shipped().get(key, "")
    return [
        BlockChange(
            version=row.version,
            changed_at=row.edited_at,
            changed_by=row.edited_by,
            changed_by_is_sentinel=_author_is_sentinel(row.edited_by),
            text=row.text if row.text is not None else shipped_text,
            is_revert=row.text is None,
        )
        for row in brain.history(session, key)
    ]


def _block_exists(session: Session, key: str) -> bool:
    """Whether a block has a page: it ships, or something has overridden it.

    One rule, asked in two places. The three block verbs 404 on it and the stamp
    resolver decides whether to send a reader to that page or fall back to the
    list — and if the two ever disagreed, the disagreement would show up as a
    stored letter linking to a 404, or as a fallback away from a page that is
    perfectly readable.
    """
    return key in brain.shipped() or key in brain.stored(session)


def _require_block(session: Session, key: str) -> None:
    """404 for a key that neither ships nor has an override.

    A block is addressed by name in the URL, so without this a typo renders the
    whole settings page with an editor for a block that does not exist and a save
    button that would refuse it.
    """
    if not _block_exists(session, key):
        raise HTTPException(status_code=404, detail="Brain block not found")


def _fetch_feed_views(session: Session) -> list[FeedView]:
    """The registered feeds with their active flag resolved from settings."""
    feeds = load_feeds()
    active = get_active_feed_names(session, feeds)
    return [
        FeedView(name=f.name, url=f.url, industry=f.industry, active=f.name in active)
        for f in feeds
    ]


# --- Form parsing --------------------------------------------------------------


def _split_list(raw: str) -> list[str]:
    """Split a delimited CRUD-form cell into a clean list: trim, drop blanks."""
    return [part.strip() for part in _LIST_DELIMITER.split(raw or "") if part.strip()]


# The country names an operator actually types instead of the code, in both
# interface languages. Rejecting "Deutschland" is technically correct and
# practically silly: the field wants a fact, the person supplied it, and only the
# encoding differed. Deliberately short — the editions the tool supports plus the
# neighbours it is likeliest to be asked for, not a world atlas whose long tail
# would be maintained by nobody.
_COUNTRY_NAMES = {
    "deutschland": "DE", "germany": "DE",
    "österreich": "AT", "oesterreich": "AT", "austria": "AT",
    "schweiz": "CH", "switzerland": "CH", "suisse": "CH",
    "frankreich": "FR", "france": "FR",
    "italien": "IT", "italy": "IT",
    "niederlande": "NL", "netherlands": "NL",
    "spanien": "ES", "spain": "ES",
    "polen": "PL", "poland": "PL",
    "vereinigtes königreich": "GB", "grossbritannien": "GB",
    "großbritannien": "GB", "united kingdom": "GB", "england": "GB",
    "usa": "US", "vereinigte staaten": "US", "united states": "US",
}


def _clean_country(raw: str) -> str:
    """Normalize a country field to an uppercase 2-letter ISO code (default DE).

    Accepts the country's name as well as its code: typing "Deutschland" into a
    field labelled "Land" is the obvious thing to do, and being told after
    submitting that it is "kein 2-Buchstaben-ISO-Code" is a rule the form never
    stated. Anything still unrecognised raises ``ValueError`` (surfaced inline)
    so a full name cannot silently overflow the ``String(2)`` column on SQLite.
    """
    value = (raw or "").strip()
    if not value:
        return DEFAULT_COUNTRY
    named = _COUNTRY_NAMES.get(value.casefold())
    if named:
        return named
    code = value.upper()
    if len(code) != _COUNTRY_CODE_LEN or not code.isalpha():
        raise ValueError(f"Land {raw!r} ist kein 2-Buchstaben-ISO-Code (z. B. 'DE').")
    return code


def _optional_count(raw: str) -> int | None:
    """A whole number from a form field, or ``None`` for blank or nonsense.

    Nonsense becomes ``None`` rather than an error: this is one field on a form
    with eight, and refusing the whole edit because somebody typed "zehn" into
    the quota would lose the seven fields they got right.
    """
    text = (raw or "").strip()
    if not text:
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= 0 else None


def _parse_client_form(
    *,
    name: str,
    aliases: str,
    industry: str,
    country: str,
    keywords: str,
    alert_topics: str,
    excluded_terms: str = "",
    required_terms: str = "",
    actions_per_quarter: str = "",
) -> dict[str, object]:
    """Validate and shape a client CRUD form into service kwargs.

    Raises ``ValueError`` (with a German message) on an empty name or bad country,
    which the routes surface inline rather than 500ing.
    """
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Name ist erforderlich.")
    return {
        "name": clean_name,
        "aliases": _split_list(aliases),
        "industry": industry.strip() or None,
        "country": _clean_country(country),
        "keywords": _split_list(keywords),
        "alert_topics": _split_list(alert_topics),
        # Both default to "" and therefore to [], which is what "no narrowing"
        # is: a form that does not carry these fields — the competitor row, the
        # sheet importer — must leave the match exactly as wide as it was.
        "excluded_terms": _split_list(excluded_terms),
        "required_terms": _split_list(required_terms),
        # None, not zero, for a field left blank: the Desk draws "owes nothing"
        # and "nobody entered a figure" differently, and reading a blank as zero
        # would put every unconfigured mandate permanently on target.
        "actions_per_quarter": _optional_count(actions_per_quarter),
    }


# --- Rendering -----------------------------------------------------------------


def _page_context(session: Session) -> dict[str, object]:
    """Shared context for every settings render (GET and the re-render paths).

    Template-facing extras (errors, preview rows, echoed mapping) default here so
    the template never touches an undefined variable; a route overrides them.
    """
    runs = _fetch_runs(session, _RUN_HISTORY_LIMIT)
    return {
        "clients": list_clients(session, include_inactive=True),
        "feeds": _fetch_feed_views(session),
        # Grouped by tier: 58 checkboxes in one block is a wall, and the
        # question an operator actually has is "are the Leitmedien on?" — which
        # a flat list cannot answer at a glance.
        "feed_tiers": _feeds_by_tier(_fetch_feed_views(session)),
        "runs": runs,
        # None means "not asked for". The one route that offers the survey
        # overrides it; every other render leaves the panel as an invitation.
        "last_run": _header_from_runs(runs),
        # The shared header dates every page; this view has no viewed-day of its
        # own, so it shows today — in the reader's zone, like every other page.
        "header_date": dt.datetime.now(config.local_zone()).date(),
        "backfill_days": BACKFILL_DAYS,
        "reload_preferences": media_reload.read(session, media_reload.KEY, {}),
        "reload_status": media_reload.read(session, media_reload.STATUS, None),
        "run_error": None,
        "run_started": None,
        # Whether a backup provider is armed. Shown rather than assumed: a
        # fallback nobody can see is one nobody knows has stopped working, and
        # its absence only becomes visible on the morning the subscription runs
        # out — which is the morning it mattered.
        "ai": _ai_context(session),
        # The mailbox. Three separable facts, because the panel has three states
        # and conflating them is how a person ends up pressing a button that
        # cannot work: whether an OAuth client exists at all, what is connected
        # right now (read off the local file, never the network), and what the
        # last round trip to Google came back with.
        "gmail_configured": config.gmail_configured(),
        "drive": _drive_state(),
        "drive_guides": drive_guides.status(include_text=True),
        "gmail": gmail_link.connected(),
        "gmail_scopes": gmail_link.scope_words(),
        "mail_signature": mailbox.signature(session),
        "gmail_notice": None,
        "gmail_doc_url": DEPLOYMENT_DOC_URL,
        "gmail_doc_path": DEPLOYMENT_DOC_PATH,
        "default_country": DEFAULT_COUNTRY,
        # Per-client setup status, so a mandate created a minute ago says so on
        # its own row instead of leaving the reader to infer it from a global
        # spinner that means several different things.
        "onboarding": dict(_onboarding),
        # The theme proposal for whichever client was last asked about, with the
        # measurement behind each one.
        "themes": dict(themework.state),
        "rival_work": dict(themework.rivals_job.state),
        "industry_work": dict(themework.industry_job.state),
        # Offered as mutable categories in the edit form.
        "categories": _CATEGORY_VALUES,
        # What the house believes, block by block, and how often it has moved.
        # Read on every settings render rather than cached: this is the page the
        # edit lands on, and a panel that shows the previous wording after a save
        # is worse than one that shows nothing.
        "brain_blocks": [] if drive_guides.enabled() else _brain_blocks(session),
        "brain_version": brain.version(session),
        # Which block is open for editing, its history, and any refused edit.
        # None means "the panel is a list", which is every render but the one
        # reached through /settings/brain/<key>.
        "brain_open": None,
        "brain_history": [],
        "brain_error": None,
        "client_error": None,
    }


# Tier labels for the feed panel, in reading order. Same tiers the archive
# filter uses, so "Tier 1" means one thing across the app.
_FEED_TIERS = (
    (1, "Tier 1 — Leitmedien"),
    (2, "Tier 2 — Fach- & Regionalpresse"),
    (3, "Tier 3 — Finanz-Ticker"),
)


def _feeds_by_tier(feeds) -> list[tuple[str, list]]:
    """``[(label, feeds)]`` for the feed panel, empty tiers omitted."""
    buckets: dict[int, list] = {tier: [] for tier, _ in _FEED_TIERS}
    for feed in feeds:
        buckets.setdefault(tier_for(feed.name), []).append(feed)
    return [
        (label, buckets[tier]) for tier, label in _FEED_TIERS if buckets.get(tier)
    ]


def _drive_state() -> dict[str, object]:
    """Spec 12: whether mandates get their folder under "5. Mandaten" and exports go there."""
    from ... import drive_link
    link = drive_link.connected()
    return {"configured": drive_link.configured(), "connected": link is not None,
            "email": link.email if link else "", "connected_at": link.connected_at if link else "",
            "notice": None}


def _ai_context(session: Session) -> dict[str, object]:
    """KI-Modelle: which providers are connected and which answers in each role."""
    from ... import ai_models, ai_usage, claude_login

    claude_account = claude_login.status() if not ai_models.api_key(session, "claude") else {"state":"api_key"}
    usage = ai_usage.overview(session)
    return {
        "providers": [
            {"key": key, "label": meta["label"], "vendor": meta["vendor"],
             "usage": usage.get(key, {}),
             **({"account": claude_account} if key == "claude" else {}),
             "default_model": meta["model"] or ("" if key in ai_models.SUBSCRIPTION_ONLY else config.GEMINI_MODEL),
             "models": ai_models.model_options(session, key),
             "subscription_only": key in ai_models.SUBSCRIPTION_ONLY,
             "login_command": ai_models.LOGIN_COMMAND.get(key, ""),
             **{k: v for k, v in vars(ai_models.status(session, key)).items() if k != "provider"}}
            for key, meta in ai_models.PROVIDERS.items()
        ],
        "roles": [
            {"key": key, "label": label, "description": text, "order": ai_models.order(session)[key],
             "models": ai_models.role_models(session).get(key, {})}
            for key, (label, text) in ai_models.ROLES.items()
        ],
        "secret_ready": bool(config.session_secret()),
        "error": None,
        "notice": None,
    }


def _render_ai(request: Request, session: Session, *, error: str | None = None,
               notice: str | None = None) -> HTMLResponse:
    context = _ai_context(session)
    context.update(error=error, notice=notice)
    return _render_settings(request, session, ai=context)


def _render_settings(
    request: Request, session: Session, **extra: object
) -> HTMLResponse:
    """Render the settings page with the shared context plus any per-route extras."""
    context = _page_context(session)
    context.update(extra)
    return render_react(request, 'settings', context)


# --- Routes --------------------------------------------------------------------


@router.get("/settings", response_class=HTMLResponse)
def settings_view(
    request: Request,
    edit: int | None = None,
    started: int | None = None,
    gmail: str | None = None,
    drive: str | None = None,
    session: Session = Depends(get_db),
) -> HTMLResponse:
    """Render the settings page. ``?edit=<client_id>`` opens that one client's
    row as an edit form.

    Editing is opt-in per row so the portfolio reads as a scannable table: a
    30-client portfolio is 30 rows to skim, not 180 always-open input boxes.
    Which row is open lives in the URL, so it survives a reload and the
    validation-error re-render below without any client-side state.
    """
    extra: dict[str, object] = {}
    if edit is not None:
        extra["edit_id"] = edit
    if started is not None:
        extra["run_started"] = started
    if gmail is not None:
        # Only a value this module issued is honoured; anything else is dropped
        # rather than rendered, so the query string cannot put words on the page.
        try:
            extra["gmail_notice"] = GmailNotice(gmail)
        except ValueError:
            _log.info("ignoring unknown gmail notice %r", gmail)
    if drive in {"verbunden", "getrennt", "fehler", "abgelehnt"}:
        extra["drive"] = {**_drive_state(), "notice": drive}
    return _render_settings(request, session, **extra)


# --- The brain: what the house believes, and who last changed it ---------------


@router.post("/settings/guides/sync")
def sync_drive_guides(request: Request) -> Response:
    drive_guides.sync(force=True)
    return RedirectResponse("/settings#brain", status_code=_SEE_OTHER)


@router.get("/settings/guides/export")
def export_drive_guides() -> Response:
    # Covered by the same application authentication as all settings routes.
    return JSONResponse(drive_guides.status(include_text=True),
        headers={"Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="raute-guides.json"'})


@router.get("/settings/guides/versions/{version}")
def export_drive_guide_version(version: str) -> Response:
    result = drive_guides.archive(version)
    if result is None:
        raise HTTPException(status_code=404, detail="Guide-Fassung nicht gefunden.")
    return JSONResponse(result, headers={"Cache-Control": "no-store"})
#
# The standards live in the repository and are overridden here, which is the
# whole of DEC-1 option C: a fresh install thinks correctly on day one, git keeps
# the lineage, and a consultant does not need a deployment to change a sentence
# about tone. Every block is its own form on purpose. A change to tonality is a
# different act from a change to what counts as evidence, and one textarea
# holding everything would make them the same act.


@router.get("/settings/brain/{key}", response_class=HTMLResponse)
def brain_block_view(
    key: str,
    request: Request,
    fassung: int | None = None,
    session: Session = Depends(get_db),
) -> HTMLResponse:
    """The settings page with one block open for editing, and its history.

    A URL of its own rather than a panel that only opens on click, because a
    version has to be citable: BRN-03 stamps every generated text with the brain
    version it was written under, and that stamp is only worth something if it
    links to the wording it names.

    ``?fassung=`` says the reader arrived from such a stamp, and the page then
    states what that number does and does not cover. The version is
    portfolio-wide — how many changes the standards have had across every block —
    while what it can be resolved to is the *one* change that produced it. So the
    history below names the wording in force for this block at that moment, and
    every other block on the page shows what it says today. Without the note the
    page would read as "the standards at version N", which it is not.
    """
    if drive_guides.enabled():
        return RedirectResponse("/settings#brain", status_code=_SEE_OTHER)
    _require_block(session, key)
    return _render_settings(
        request,
        session,
        brain_open=key,
        brain_history=_brain_history(session, key),
        brain_from_change=_arrived_from_version(session, key, fassung),
    )


def _arrived_from_version(
    session: Session, key: str, wanted: int | None
) -> BrainOverride | None:
    """The change the reader followed here, if this page can vouch for it.

    A hand-typed ``?fassung=`` must not put a sentence on the page that the
    history below it does not support — "Fassung 3 is the change marked below"
    is false if version 3 was a change to another block, and version 0 was never
    a change at all. Only a version this block actually produced is echoed.

    The row and not the number, because a revert is a change too and the sentence
    reads differently for one: a text stamped with a revert was written under the
    *shipped* wording, because somebody had just put it back. The template asks
    ``.text`` which change it is looking at.
    """
    if wanted is None:
        return None
    change = brain.change_at(session, wanted)
    return change if change is not None and change.key == key else None


@router.get("/settings/brain/version/{wanted}")
def brain_version_view(
    wanted: int, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Send a stamped text's version number to the wording it names.

    Every generated angle, letter and brief carries the brain version it was
    written under, and a number the reader cannot open is not provenance. So the
    stamp links here and this resolves it: the change that produced that version
    names a block, and the block page carries that version in its history with
    the wording it put in force.

    Falls back to the block list rather than a 404 for the three cases where
    there is no single change to point at — version 0, which is every install
    where nothing has ever been changed; a version whose row went missing with a
    restored dump; and a change to a block the repository has since renamed away,
    whose page the other two verbs already answer 404 for. In all three the
    current standards are still the honest thing to show, and a dead link on a
    letter is not.

    Two path segments, so a block that were ever named ``version`` would live at
    ``/settings/brain/version`` and not collide with this.
    """
    change = brain.change_at(session, wanted)
    if change is None or not _block_exists(session, change.key):
        return RedirectResponse("/settings#brain", status_code=_SEE_OTHER)
    # Quoted, because the key reaches this as data: it comes off a stored row and
    # goes into a Location header, where a space or an umlaut would produce a
    # redirect nothing can follow. Belt and braces — the keys are file stems
    # today — but the cost of being wrong here is a dead link on a stored letter.
    key = quote(change.key, safe="")
    # The fragment carries the version alone and not the key. Versions are unique
    # across the whole table (``uq_brain_overrides_version``), so it identifies
    # the entry on its own — and the key would have to be encoded here to survive
    # the header while the ``id`` in the template is emitted raw, which is a
    # mismatch that silently lands the reader at the top of the page for exactly
    # the keys the quoting above was added to protect.
    return RedirectResponse(
        f"/settings/brain/{key}?fassung={wanted}#brain-v{wanted}",
        status_code=_SEE_OTHER,
    )


@router.post("/settings/brain/{key}")
def edit_brain_block_route(
    key: str,
    request: Request,
    text: str = Form(...),
    session: Session = Depends(get_db),
) -> Response:
    """Store an override for one block; it governs the next generated text.

    A refused edit re-renders with the block still open and the error above it,
    rather than redirecting to a page that says nothing about what happened. The
    box comes back holding the wording still in force, because the only edit this
    refuses is an empty one and there is nothing in it worth echoing.

    Guarded by ``_require_block`` like the other two verbs, rather than leaning on
    ``brain.edit`` to raise: one function deciding what exists is what keeps a GET
    and a POST for the same URL from giving different answers.
    """
    if drive_guides.enabled():
        raise HTTPException(status_code=409, detail="Guides werden ausschließlich in Google Docs bearbeitet.")
    _require_block(session, key)
    try:
        brain.edit(session, key, text)
    except brain.UnknownBlock:
        raise HTTPException(status_code=404, detail="Brain block not found") from None
    except ValueError as exc:
        return _render_settings(
            request,
            session,
            brain_open=key,
            brain_history=_brain_history(session, key),
            brain_error=str(exc),
        )
    return RedirectResponse(f"/settings/brain/{key}", status_code=_SEE_OTHER)


@router.post("/settings/brain/{key}/revert")
def revert_brain_block_route(
    key: str, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Put the shipped wording back, as its own recorded change.

    Lands back on the block unless the revert was the last thing keeping an
    orphan alive, in which case there is no block left to land on.
    """
    if drive_guides.enabled():
        raise HTTPException(status_code=409, detail="Guides werden ausschließlich in Google Docs bearbeitet.")
    _require_block(session, key)
    brain.revert(session, key)
    back = f"/settings/brain/{key}" if key in brain.shipped() else "/settings#brain"
    return RedirectResponse(back, status_code=_SEE_OTHER)


def _execute_media_reload(days, choices):
    try:
        with get_session() as session:
            media_reload.execute(session, days, choices)
    except Exception:
        _log.exception("Targeted media reload failed")
        with get_session() as session:
            media_reload.write(session, media_reload.STATUS, {"state":"failed", "results":[]})
    finally:
        _run_guard.release()


@router.get("/settings/reload/status")
def media_reload_status(session: Session = Depends(get_db)):
    return {"active": _run_guard.locked(), "status": media_reload.read(session, media_reload.STATUS, None)}


@router.post("/settings/reload")
async def reload_media_route(request: Request, session: Session = Depends(get_db)):
    form = await request.form()
    try:
        choices = json.loads(str(form.get("choices", "[]")))
        days, selected = media_reload.validate(session, form.getlist("days"), choices)
    except (ValueError, TypeError) as exc:
        return _render_settings(request, session, run_error=str(exc))
    if not _run_guard.acquire(blocking=False):
        return _render_settings(request, session, run_error="Es läuft bereits ein Lauf")
    try:
        saved = media_reload.read(session, media_reload.KEY, {})
        saved.update({str(key): value for key, value in selected.items()})
        media_reload.write(session, media_reload.KEY, saved)
        media_reload.write(session, media_reload.STATUS, {"state":"running", "results":[]})
    except Exception:
        _run_guard.release()
        raise
    spawn.start_or_release(_execute_media_reload, args=(days, selected), name="newspulse-media-reload", release=_run_guard.release)
    return RedirectResponse("/settings#media-reload", status_code=_SEE_OTHER)


@router.get("/api/v1/news-run")
def news_run_status(session: Session = Depends(get_db)):
    run = session.scalar(select(Run).order_by(Run.id.desc()).limit(1))
    return {"active": _run_guard.locked(), "run": None if run is None else {
        "id": run.id, "status": run.status.value, "finished_at": run.finished_at,
        "articles": run.articles_found, "errors": len(run.errors or [])}}


@router.post("/api/v1/news-run", status_code=202)
def start_news_run():
    if not _run_guard.acquire(blocking=False):
        raise HTTPException(409, "Es läuft bereits ein Nachrichtenlauf")
    spawn.start_or_release(_execute_run, args=(None,), name="newspulse-run", release=_run_guard.release)
    return {"active": True}


@router.post("/settings/run")
def trigger_run_route(
    request: Request,
    since_days: str = Form(""),
    redirect_to: str = Form(""),
    session: Session = Depends(get_db),
) -> Response:
    """Start a sweep from the dashboard — the only way to fetch news without a
    terminal. ``since_days`` empty means the normal "since the last run" window.
    """
    raw = (since_days or "").strip()
    days: int | None = None
    if raw:
        if not raw.isdigit() or int(raw) not in BACKFILL_DAYS:
            return _render_settings(
                request, session, run_error=f"Ungültiger Zeitraum: {raw!r}"
            )
        days = int(raw)

    # Non-blocking: a run already in flight is reported, not queued.
    if not _run_guard.acquire(blocking=False):
        return _render_settings(
            request, session, run_error="Es läuft bereits ein Lauf."
        )
    # daemon=True: a local single-user tool should not refuse to shut down because
    # a sweep is mid-flight. An interrupted run leaves its `runs` row unfinished,
    # which the header already renders as "Lauf läuft…".
    #
    # Through the helper, because the guard is already taken by the line above and
    # only the worker gives it back: a thread that refuses to start would hold it
    # for the life of the process and every later run would be refused with "Es
    # läuft bereits ein Lauf", correctly and uselessly.
    spawn.start_or_release(
        _execute_run,
        args=(days,),
        name="newspulse-run",
        release=_run_guard.release,
    )
    # Return to where the click came from — the header button is on every page,
    # and bouncing the reader to Settings would lose their place. Only ever a
    # same-app path: the value comes from a form field, so an absolute URL here
    # would make this an open redirect.
    return RedirectResponse(
        redirects.local_target(redirect_to, f"/settings?started={days or 0}"),
        status_code=_SEE_OTHER,
    )


@router.post("/settings/clients/{client_id}/competitor")
def toggle_competitor_route(
    client_id: int, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Flip a client between mandate and competitor.

    A competitor is monitored identically — matched, analysed, archived — but is
    excluded from the digest and reported *about* rather than *to*. Toggling is
    non-destructive: the archive is untouched either way.
    """
    client = session.get(Client, client_id)
    if client is not None:
        client.is_competitor = not client.is_competitor
        session.commit()
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}/logo")
def fetch_logo_route(
    client_id: int, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Fetch this client's logo from its own website and store it locally.

    Runs inline rather than on a thread: it is a single small request with a
    short timeout, and the operator clicked it expecting a result on the next
    page. A failure is silent-but-logged — a missing logo is cosmetic, and the
    monogram already stands in.
    """
    client = session.get(Client, client_id)
    if client is not None and client.website:
        logo = fetch_logo(client.website)
        if logo:
            client.logo_url = logo
            session.commit()
        else:
            _log.info("no usable logo found at %s", client.website)
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


# --- Theme suggestions ----------------------------------------------------------
# What a mandate's radar searches decides whether it ever has anything to say, and
# the terms an operator types describe the company rather than its field: a
# beauty-tech mandate carried "KI in der Kosmetik", which reads perfectly and
# returns nothing, because no journalist writes that phrase. Proposing themes is
# only half the answer — a proposal reads plausible whether or not the press
# covers it — so each one is put through the real radar query before it is offered,
# and the operator sees what it actually returns.
#
# The work is a model call plus one feed fetch per proposal, which is far too long
# to hold a form submission open. It runs on a worker thread and the page polls,
# the same shape the impulse uses.
@router.post("/settings/clients/{client_id}/themes")
def suggest_themes_route(
    client_id: int, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Start the theme proposal for one client and return to the page."""
    themework.start(session, client_id)
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}/themes/accept")
def accept_theme_route(
    client_id: int,
    term: str = Form(...),
    redirect_to: str = Form(""),
    session: Session = Depends(get_db),
) -> RedirectResponse:
    """Add one proposed theme to the client's search terms and search it now.

    Immediately rather than at the next nightly sweep: the person just decided
    this theme is worth watching, and making them wait a day to find out whether
    it brought anything back is how a configuration screen stops being trusted.
    """
    # Same-site paths only: the value comes from a form field, and a redirect that
    # accepts anything is an open redirect.
    back = redirects.local_target(redirect_to, "/settings")
    client = session.get(Client, client_id)
    chosen = (term or "").strip()
    if client is None or not chosen:
        return RedirectResponse(back, status_code=_SEE_OTHER)
    if chosen.casefold() not in {k.casefold() for k in (client.keywords or [])}:
        update_client(session, client_id, keywords=[*(client.keywords or []), chosen])

    # Drop it from the offered list so the panel reflects what is left to decide.
    stored = themework.state.get(client_id)
    if stored and stored.get("state") == "fertig":
        stored["probes"] = [
            probe
            for probe in stored.get("probes", [])  # type: ignore[union-attr]
            if probe.term.casefold() != chosen.casefold()
        ]

    threading.Thread(
        target=_run_theme_radar,
        args=(client_id,),
        daemon=True,
        name=f"newspulse-radar-{client_id}",
    ).start()
    return RedirectResponse(back, status_code=_SEE_OTHER)


def _run_theme_radar(client_id: int) -> None:
    """Search a newly added theme straight away, so its hits are there to see."""
    try:
        with runlock.guard:
            with get_session() as session:
                client = session.get(Client, client_id)
                if client is None:
                    return
                linked = job.refresh_radar(session, client)
                _log.info("radar refresh for %r linked %d item(s)", client.name, linked)
    except Exception:  # noqa: BLE001 — a worker thread must never die silently
        _log.exception("radar refresh for client %s failed", client_id)


@router.post("/settings/clients/{client_id}/industry")
def suggest_industry_route(
    client_id: int, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Propose a better industry term for one client, measured before offered."""
    themework.industry_job.start(session, client_id)
    return RedirectResponse(f"/settings?edit={client_id}", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}/industry/accept")
def accept_industry_route(
    client_id: int,
    term: str = Form(...),
    session: Session = Depends(get_db),
) -> RedirectResponse:
    """Adopt a measured industry term — added to what is there, never replacing it.

    Additive because the operator's own word is usually the accurate one and the
    measured one is merely the searchable one: "Beauty Tech" describes the mandate
    better than "Kosmetikindustrie" does, and the field takes both (it is split on
    semicolons and OR-joined). Overwriting what someone typed to make a search
    work is a trade they never agreed to.
    """
    client = session.get(Client, client_id)
    chosen = (term or "").strip()
    if client is not None and chosen:
        existing = [t for t in (client.industry or "").split(";") if t.strip()]
        if chosen.casefold() not in {t.strip().casefold() for t in existing}:
            update_client(
                session,
                client_id,
                industry="; ".join([*(t.strip() for t in existing), chosen]),
            )
    return RedirectResponse(f"/settings?edit={client_id}", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}/rivals")
def suggest_rivals_route(
    client_id: int, redirect_to: str = Form(""), session: Session = Depends(get_db)
) -> RedirectResponse:
    """Propose competitors for one client, on a worker thread.

    Synchronous before, which meant a `claude -p` call inside the request: tens
    of seconds of a page doing nothing, and the operator's verdict was that it
    "funktioniert im Grunde gar nicht". The panel polls itself instead.

    Competitors are managed per mandate under Strategie › Wettbewerb & Markt,
    so that is where the proposal opens and where the button returns to.
    """
    themework.rivals_job.start(session, client_id)
    back = redirects.local_target(redirect_to, f"/client/{client_id}/wettbewerb#wettbewerber")
    return RedirectResponse(back, status_code=_SEE_OTHER)


@router.post("/client/{client_id}/competitors/accept")
def accept_rival_route(
    client_id: int,
    name: str = Form(...),
    website: str = Form(""),
    industry: str = Form(""),
    aliases: str = Form(""),
    redirect_to: str = Form(""),
    session: Session = Depends(get_db),
) -> RedirectResponse:
    """Turn one accepted proposal into a monitored competitor and link it.

    Creates the company as a competitor — monitored exactly like a mandate, which
    is what makes its mention count comparable — and links it to this client. An
    existing company of the same name is reused rather than duplicated, so a name
    proposed for two mandates ends up as one row watched by both.

    ``website`` and ``industry`` come from the proposal and are stored with it.
    They used to be dropped here, and the competitor was created as a bare name:
    the analyzer's client profile is name, industry, aliases and alert topics, so
    a competitor accepted this way arrived with three empty lines out of four.

    That is not a cosmetic loss. "G-20" — a crypto market maker at g20.group —
    was created from a proposal that knew exactly what it was, and then handed an
    article about the 2017 Hamburg G20 summit riots as coverage of itself, marked
    relevant. The matcher did its job; it is a loose recall filter by design. The
    model that had to decide was asked whether an article about "G-20" concerned
    "G-20", with no field on the record that could tell the two apart.

    Empty on the hand-typed path, where the form has no such fields and the
    person typing knows what they meant. Never written over a company that
    already exists: an accepted proposal is a weaker source than whatever a
    person has already recorded.
    """
    # Same posture as the run trigger's redirect: only a same-site path is
    # honoured, so a crafted form cannot bounce the operator off the host.
    back = redirects.local_target(redirect_to, f"/client/{client_id}")
    client = session.get(Client, client_id)
    proposed = (name or "").strip()
    if client is None or not proposed:
        return RedirectResponse(back, status_code=_SEE_OTHER)

    existing = session.scalars(
        select(Client).where(func.lower(Client.name) == proposed.lower())
    ).first()
    other = existing
    if other is None:
        # create_client owns the name/uniqueness rules; the role is a separate
        # field it does not take, so it is set immediately after — before the
        # company can appear anywhere as a mandate.
        # The spellings the proposal knew, carried in as a newline-separated
        # field. Without them a competitor matches its own name and nothing
        # else, which is how "TradeRepublic" scored zero articles in three
        # months: the press writes "Trade Republic".
        spellings = [
            line.strip()
            for line in (aliases or "").splitlines()
            if line.strip() and line.strip().casefold() != proposed.casefold()
        ]
        other = create_client(
            session,
            name=proposed,
            industry=(industry or "").strip() or None,
            aliases=spellings or None,
        )
        # Through the same normaliser the operator's own typed website goes
        # through, so a proposal that answers "g20.group" and a person who pastes
        # "https://g20.group/" land on one stored value.
        update_client(
            session,
            other.id,
            is_competitor=True,
            website=normalize_website(website),
        )
        _log.info(
            "created %r as a competitor of %r (industry=%r, website=%r)",
            proposed,
            client.name,
            other.industry,
            other.website,
        )
    if other.id != client.id and other not in client.competitors:
        client.competitors.append(other)
        session.commit()
    return RedirectResponse(back, status_code=_SEE_OTHER)


@router.post("/client/{client_id}/competitors")
def add_competitor_route(
    client_id: int, competitor_id: str = Form(...), session: Session = Depends(get_db)
) -> RedirectResponse:
    """Add a company to this client's comparison set.

    One-directional on purpose: benchmarking a mandate against a market leader
    should not put the mandate into the leader's own comparison.
    """
    client = session.get(Client, client_id)
    raw = (competitor_id or "").strip()
    if client is not None and raw.isdigit():
        other = session.get(Client, int(raw))
        # The schema forbids a self-link; refuse it here too so the operator
        # gets a no-op rather than a 500 from the CHECK constraint.
        if other is not None and other.id != client.id and other not in client.competitors:
            client.competitors.append(other)
            session.commit()
    return RedirectResponse(f"/client/{client_id}", status_code=_SEE_OTHER)


@router.post("/client/{client_id}/competitors/{competitor_id}/remove")
def remove_competitor_route(
    client_id: int,
    competitor_id: int,
    redirect_to: str = Form(""),
    session: Session = Depends(get_db),
) -> RedirectResponse:
    """Remove a company from this client's comparison set. The company itself and
    its archive are untouched — only the link is dropped.

    Returns to wherever the link was cut: the client page reads share of voice,
    the settings row configures it, and being thrown to the other one is a small
    but real way to lose your place. Same-site paths only.
    """
    back = redirects.local_target(redirect_to, f"/client/{client_id}")
    client = session.get(Client, client_id)
    if client is not None:
        other = session.get(Client, competitor_id)
        if other is not None and other in client.competitors:
            client.competitors.remove(other)
            session.commit()
    return RedirectResponse(back, status_code=_SEE_OTHER)


def _set_legal_name(session: Session, client_id: int, value: str) -> None:
    """The company behind the brand. Its own write: the CRUD service predates it."""
    legal = " ".join((value or "").split())
    if len(legal) > 255:
        raise ValueError("Der Name des Unternehmens ist zu lang.")
    client = session.get(Client, client_id)
    if client is not None:
        client.legal_name = legal
        session.commit()


def _mask_context(
    *, name: str = "", website: str = "", country: str = "DE", error: str = "",
    legal_name: str = "", **contact
) -> dict:
    """The creation mask's context, plus the one thing the shell asks of every
    page: ``header_date``, which the toolbar's run meta prints."""
    return {
        "prefill_name": name,
        "prefill_website": website,
        "prefill_legal_name": legal_name,
        "prefill_country": country,
        "contact": contact,
        "error": error,
        "header_date": dt.datetime.now(config.local_zone()).date(),
    }


@router.get("/mandant/neu", response_class=HTMLResponse)
def new_client_form(request: Request) -> Response:
    """The mask for creating a mandate.

    "das linked direkt zu den Einstellungen nicht aber zu einer Maske die uns
    hilft daten zum neuen Mandanten einzugeben." The sidebar's button pointed at
    a collapsed <details> in Settings, which is a settings row and not a way in.

    Three fields, because onboarding now does the rest: it settles the industry,
    proposes and measures the themes, reads the profile off the website, fetches
    the archive and drafts the first impulse. Asking for the search terms and
    the alert topics here would be asking the consultant to do work the tool has
    already been taught to do, and to do it before he has seen a single article.
    """
    return render_react(
        request, "new_client", _mask_context()
    )


@router.post("/mandant/neu")
def create_client_from_mask(
    request: Request,
    name: str = Form(...),
    website: str = Form(""),
    legal_name: str = Form(""),
    country: str = Form(""),
    contact_name: str = Form(""),
    contact_email: str = Form(""),
    contact_role: str = Form(""),
    contact_phone: str = Form(""),
    session: Session = Depends(get_db),
) -> Response:
    """Create the mandate and land on it, not back in a settings table.

    The redirect is the difference that makes this a way in rather than a form:
    the consultant arrives on the mandate he just created, where the onboarding
    he started is visibly running.
    """
    from .customer_onboarding import ContactInput
    from ... import onboarding_workflow
    from pydantic import ValidationError
    raw_contact = dict(contact_name=contact_name, contact_email=contact_email,
                       contact_role=contact_role, contact_phone=contact_phone)
    try:
        contact = ContactInput(**raw_contact)
        if len(website) > 512:
            raise ValueError('Die Website ist zu lang.')
        legal = " ".join(legal_name.split())
        if len(legal) > 255:
            raise ValueError('Der Name des Unternehmens ist zu lang.')
        site = normalize_website(website)
        if website.strip() and not site:
            raise ValueError('Bitte eine gültige Website eingeben.')
        if site:
            from urllib.parse import urlsplit
            parsed = urlsplit(site)
            if parsed.username or parsed.password or not parsed.hostname or parsed.hostname in {'localhost', 'localhost.localdomain'}:
                raise ValueError('Bitte eine öffentliche Unternehmenswebsite eingeben.')
        fields = _parse_client_form(
            name=name, aliases="", industry="", country=country,
            keywords="", alert_topics="",
        )
        created = create_client(session, **fields, commit=False)
        created.website = site
        created.legal_name = legal
        from ... import people
        people.update_onboarding_contact(session, created, contact.model_dump())
        onboarding_workflow.enqueue(session, created)
        session.commit()
    except (ValueError, ValidationError) as exc:
        session.rollback()
        return render_react(
            request,
            "new_client",
            _mask_context(name=name, website=website, country=country, legal_name=legal_name,
                          error='Bitte Ansprechpartner und E-Mail prüfen.' if isinstance(exc, ValidationError) else str(exc), **raw_contact),
        )
    _start_onboarding(created.id, created.name)
    from ... import drive_link
    drive_link.provide_folder_later(created.id)
    return RedirectResponse(f"/client/{created.id}/twin#kunden-onboarding", status_code=_SEE_OTHER)


@router.post("/settings/clients")
def add_client_route(
    request: Request,
    name: str = Form(...),
    aliases: str = Form(""),
    industry: str = Form(""),
    country: str = Form(""),
    keywords: str = Form(""),
    alert_topics: str = Form(""),
    website: str = Form(""),
    legal_name: str = Form(""),
    session: Session = Depends(get_db),
) -> Response:
    """Add a client through the NP-02 CRUD service, with its logo if reachable."""
    try:
        fields = _parse_client_form(
            name=name,
            aliases=aliases,
            industry=industry,
            country=country,
            keywords=keywords,
            alert_topics=alert_topics,
        )
        created = create_client(session, **fields)
        _set_legal_name(session, created.id, legal_name)
        site = normalize_website(website)
        if site:
            created.website = site
            # Best-effort and inline: a new client should look finished
            # immediately, and the monogram covers the case where it fails.
            created.logo_url = fetch_logo(site)
            session.commit()
        from ... import onboarding_workflow
        onboarding_workflow.enqueue(session, created)
        session.commit()
        _start_onboarding(created.id, created.name)
        from ... import drive_link
        drive_link.provide_folder_later(created.id)
    except ValueError as exc:
        return _render_settings(request, session, client_error=str(exc))
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}")
def edit_client_route(
    client_id: int,
    request: Request,
    name: str = Form(...),
    aliases: str = Form(""),
    industry: str = Form(""),
    country: str = Form(""),
    keywords: str = Form(""),
    alert_topics: str = Form(""),
    excluded_terms: str = Form(""),
    required_terms: str = Form(""),
    actions_per_quarter: str = Form(""),
    legal_name: str = Form(""),
    muted_categories: list[str] = Form(default=[]),
    session: Session = Depends(get_db),
) -> Response:
    """Edit an existing client through the NP-02 CRUD service."""
    try:
        fields = _parse_client_form(
            name=name,
            aliases=aliases,
            industry=industry,
            country=country,
            keywords=keywords,
            alert_topics=alert_topics,
            excluded_terms=excluded_terms,
            required_terms=required_terms,
            actions_per_quarter=actions_per_quarter,
        )
        # Checkboxes: an unchecked box sends nothing, so the empty list is a real
        # answer ("mute nothing") and must be written rather than skipped.
        fields["muted_categories"] = [
            value for value in muted_categories if value in _CATEGORY_VALUES
        ]
        update_client(session, client_id, **fields)
        _set_legal_name(session, client_id, legal_name)
    except (ValueError, LookupError) as exc:
        # Keep this row open so the rejected edit is still on screen to correct,
        # rather than collapsing back to the read-only row and losing it.
        return _render_settings(
            request, session, client_error=str(exc), edit_id=client_id
        )
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}/deactivate")
def deactivate_client_route(
    client_id: int, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Soft-deactivate a client. The archive (articles, analyses) stays intact."""
    try:
        deactivate_client(session, client_id)
    except LookupError:
        # Already gone / bad id: nothing to do, land back on the page.
        pass
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/archive/purge")
def purge_archive_route(session: Session = Depends(get_db)) -> RedirectResponse:
    """Delete every archived mandate now, with all its data ("Alle löschen").

    The daily sweep does this after ``ARCHIVE_DAYS``; this is the same delete
    without the wait. Competitors are not touched.
    """
    from ...clients import purge_archived
    purge_archived(session, everything=True)
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/ai/key")
def save_ai_key_route(
    request: Request,
    provider: str = Form(...),
    api_key: str = Form(""),
    model: str = Form(""),
    session: Session = Depends(get_db),
) -> Response:
    """Connect a provider: the key is stored encrypted and never shown again."""
    from ... import ai_models

    if provider not in ai_models.PROVIDERS:
        return _render_ai(request, session, error="Unbekannter Anbieter.")
    try:
        ai_models.save_key(session, provider, api_key[:500], model[:100])
    except (ai_models.NoSecret, ValueError) as exc:
        session.rollback()
        return _render_ai(request, session, error=str(exc))
    return RedirectResponse("/settings#ki-modelle", status_code=_SEE_OTHER)


@router.post("/settings/ai/forget")
def forget_ai_key_route(provider: str = Form(...), session: Session = Depends(get_db)) -> Response:
    from ... import ai_models

    if provider in ai_models.PROVIDERS:
        ai_models.forget_key(session, provider)
    return RedirectResponse("/settings#ki-modelle", status_code=_SEE_OTHER)


@router.post("/settings/ai/test")
def test_ai_route(request: Request, provider: str = Form(...), session: Session = Depends(get_db)) -> Response:
    """One tiny call, so "verbunden" means it answered, not that a key is on file."""
    from ... import ai_models
    from ...analyzer import AnalyzerError

    if provider not in ai_models.PROVIDERS:
        return _render_ai(request, session, error="Unbekannter Anbieter.")
    label = ai_models.PROVIDERS[provider]["label"]
    inline = request.query_params.get("inline") == "1"
    started = time.monotonic()
    try:
        reply = ai_models.test(session, provider)
        if not reply:
            raise AnalyzerError("Leere Antwort")
    except (ai_models.NotConnected, AnalyzerError) as exc:
        _log.info("ai test %s failed: %s", provider, exc)
        if inline:
            detail = str(exc).lower()
            message = ("Zeitlimit erreicht – bitte erneut testen" if "time" in detail else
                       "Kontingent erschöpft – bitte beim Anbieter prüfen" if "429" in detail or "quota" in detail else
                       "Anmeldung prüfen oder Zugang erneuern" if isinstance(exc, ai_models.NotConnected) or "401" in detail or "403" in detail else
                       "Keine gültige Antwort – bitte Modell und Verbindung prüfen")
            return JSONResponse({"ok": False, "message": message}, status_code=422)
        return _render_ai(request, session, error=f"{label} antwortet nicht: {str(exc)[:200]}")
    if inline:
        from ... import ai_usage
        session.expire_all()
        usage = ai_usage._load(session, provider)
        return JSONResponse({"ok": True, "usage": usage, "message": f"{label} antwortet", "model": ai_models.model_for(session, provider) or "Standard des Abos",
                             "seconds": round(time.monotonic() - started, 1)})
    return _render_ai(request, session, notice=f"{label} antwortet.")


@router.post("/settings/ai/order")
async def save_ai_order_route(request: Request, session: Session = Depends(get_db)) -> Response:
    """Each role's providers, from the 1./2./3. choice fields (``designer_1`` …)."""
    from ... import ai_models

    form = await request.form()
    roles = {role: [str(form.get(f"{role}_{n}") or "") for n in (1, 2, 3)] for role in ai_models.ROLES}
    try:
        models = {role: {str(form.get(f"{role}_{n}") or ""): str(form.get(f"{role}_model_{n}") or "")
                         for n in (1, 2, 3)} for role in ai_models.ROLES}
        ai_models.save_order(session, roles, models=models if any("_model_" in k for k in form) else None)
    except ValueError as exc:
        session.rollback()
        return _render_ai(request, session, error=str(exc))
    return RedirectResponse("/settings#modelle-rollen", status_code=_SEE_OTHER)


@router.post("/settings/clients/{client_id}/reactivate")
def reactivate_client_route(
    client_id: int, request: Request, session: Session = Depends(get_db)
) -> Response:
    """Reactivate a soft-deactivated client (an edit that flips ``active`` back).

    Reactivation can violate the "one active client per name" invariant if another
    active client already holds this name; ``update_client`` rejects that and the
    conflict is surfaced inline rather than silently creating a duplicate.
    """
    try:
        update_client(session, client_id, active=True)
    except LookupError:
        # Already gone / bad id: nothing to do, land back on the page.
        return RedirectResponse("/settings", status_code=_SEE_OTHER)
    except ValueError as exc:
        return _render_settings(request, session, client_error=str(exc))
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


@router.post("/settings/feeds")
async def set_feeds_route(
    request: Request, session: Session = Depends(get_db)
) -> RedirectResponse:
    """Persist the active feed set (the checked ``feed`` boxes) to settings.

    The full registry is passed so the stored deny-list is the exact complement of
    what the operator checked, keeping newly-added feeds active by default.
    """
    form = await request.form()
    all_names = [feed.name for feed in load_feeds()]
    set_active_feed_names(session, form.getlist("feed"), all_names)
    return RedirectResponse("/settings", status_code=_SEE_OTHER)


def _state_matches(given: str, expected: str) -> bool:
    """Whether the callback carries the state this browser was issued.

    Encoded before comparing: ``compare_digest`` raises TypeError on a str with
    a non-ASCII character, and this value comes straight off the query string —
    so a crafted callback would be a 500 rather than the refusal it deserves.
    """
    if not given or not expected:
        return False
    return secrets.compare_digest(given.encode("utf-8"), expected.encode("utf-8"))


def _back_to_panel(notice: GmailNotice) -> RedirectResponse:
    """Return to the settings page with one sentence about what just happened."""
    return RedirectResponse(
        f"/settings?gmail={notice.value}#gmail", status_code=_SEE_OTHER
    )


def _over_tls(request: Request) -> bool:
    """Whether the browser reached this app over https.

    Read off the request rather than from ``BASE_URL``: the deployed app is behind
    a TLS-terminating proxy and is started with ``forwarded_allow_ips`` set for
    exactly that reason (see web.app.forwarded_allow_ips), so the scheme here is
    the browser's. A plain-http local run must still be able to complete the flow,
    and a ``Secure`` cookie would simply never come back.
    """
    return request.url.scheme == "https"


def _same_origin(request: Request) -> bool:
    """Whether this POST was submitted from a page of this app.

    The app authenticates with HTTP Basic, so a browser attaches the operator's
    credentials to a form POST from *any* site — and the state the disconnect
    route changes is a revocation at a third party. There is no CSRF token
    anywhere in this app to reuse, so this is the tokenless check: a POST whose
    ``Origin`` (or, failing that, ``Referer``) names another host is refused.

    A request carrying neither header is allowed through. It cannot be judged, and
    a browser sends ``Origin`` on exactly the cross-site POST this is guarding
    against; refusing the headerless case instead would only break curl and the
    test client while stopping nothing.
    """
    claimed = request.headers.get("origin") or request.headers.get("referer") or ""
    if not claimed:
        return True
    host = request.headers.get("host") or request.url.netloc
    return urlparse(claimed).netloc == host


@router.get("/settings/gmail/start")
def gmail_start_route(request: Request) -> Response:
    """Send the operator to Google's consent screen for exactly the DEC-4 scopes."""
    if not config.gmail_configured():
        # The panel never renders the button in this state; a hand-typed URL
        # lands here and is told the same thing the panel says.
        return _back_to_panel(GmailNotice.FAILED)
    from ... import mail_identity
    owner = mail_identity.owner.get()
    state = (owner + "." if owner else "") + gmail_link.new_state()
    # The address this person signed in to RauteOS with, so Google opens on that
    # account rather than whichever one the browser was last used for. Empty
    # under basic auth, where nobody has told us who is asking.
    response = RedirectResponse(
        gmail_link.authorize_url(state, login_hint=request.scope.get("user_email", "")),
        status_code=_SEE_OTHER,
    )
    response.set_cookie(
        _GMAIL_STATE_COOKIE,
        state,
        max_age=_GMAIL_STATE_MAX_AGE,
        httponly=True,
        # The one value that gates the callback: on the deployment, where the whole
        # flow is https anyway, keeping it off the plaintext path costs nothing.
        secure=_over_tls(request),
        samesite=_GMAIL_COOKIE_SAMESITE,
        path="/settings",
    )
    return response


@router.get("/settings/gmail/callback")
def gmail_callback_route(
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
) -> Response:
    """Take Google's answer: store the connection, or say why there is none.

    Checked in this order, and the order is the point. The ``state`` gate comes
    first because a callback that fails it is not this browser's flow at all, so
    nothing it says about consent is worth reading. A genuine refusal carries the
    state it was issued and reaches the second branch, which is why "Abbrechen"
    reads as a plain German line rather than as a security failure.

    Every path ends at the panel. An exception from the exchange would otherwise
    render a stack trace on the one screen whose job is to be honest about
    whether a mailbox is connected.
    """
    expected = request.cookies.get(_GMAIL_STATE_COOKIE, "")
    response: Response
    from ... import drive_link
    if state.startswith(drive_link.STATE_PREFIX) and _state_matches(state, expected):
        # Spec 12: Drive shares this registered callback; its state says so.
        if error or not code:
            notice = "abgelehnt" if error == _GMAIL_DECLINED else "fehler"
        else:
            try:
                drive_link.exchange(code)
                notice = "verbunden"
            except drive_link.DriveError as exc:
                _log.error("Drive connection failed: %s", exc)
                notice = "fehler"
        response = RedirectResponse(f"/settings?drive={notice}#drive", status_code=_SEE_OTHER)
        response.delete_cookie(_GMAIL_STATE_COOKIE, path="/settings")
        return response
    from ... import mail_identity
    owner = mail_identity.owner.get()
    if not _state_matches(state, expected) or (owner and not state.startswith(owner + ".")):
        _log.warning("Gmail callback refused: state did not match")
        response = _back_to_panel(GmailNotice.STATE)
    elif error:
        if error != _GMAIL_DECLINED:
            _log.warning("Gmail consent failed at Google: %s", error)
        response = _back_to_panel(
            GmailNotice.DECLINED if error == _GMAIL_DECLINED else GmailNotice.FAILED
        )
    elif not code:
        _log.warning("Gmail callback carried neither a code nor an error")
        response = _back_to_panel(GmailNotice.FAILED)
    else:
        try:
            # The code is single-use and never logged; only the address it
            # resolves to is (see gmail_link.exchange).
            gmail_link.exchange(code)
            response = _back_to_panel(GmailNotice.CONNECTED)
        except gmail_link.GmailError as exc:
            _log.error("Gmail connection failed: %s", exc)
            response = _back_to_panel(GmailNotice.FAILED)
    # One attempt, one state: it is spent whichever way this went.
    response.delete_cookie(_GMAIL_STATE_COOKIE, path="/settings")
    return response


@router.get("/settings/drive/start")
def drive_start_route(request: Request) -> Response:
    """Google's consent screen for Drive, through the same callback as Gmail."""
    from ... import drive_link
    if not drive_link.configured():
        return RedirectResponse("/settings?drive=fehler#drive", status_code=_SEE_OTHER)
    state = drive_link.new_state()
    response = RedirectResponse(drive_link.authorize_url(state, login_hint=request.scope.get("user_email", "")),
                                status_code=_SEE_OTHER)
    response.set_cookie(_GMAIL_STATE_COOKIE, state, max_age=_GMAIL_STATE_MAX_AGE, httponly=True,
                        secure=_over_tls(request), samesite=_GMAIL_COOKIE_SAMESITE, path="/settings")
    return response


@router.post("/settings/drive/disconnect")
def drive_disconnect_route(request: Request) -> Response:
    from ... import drive_link
    if not _same_origin(request):
        return PlainTextResponse("Diese Anfrage kam nicht von dieser Anwendung.", status_code=_FORBIDDEN)
    drive_link.disconnect()
    return RedirectResponse("/settings?drive=getrennt#drive", status_code=_SEE_OTHER)


@router.post("/settings/gmail/disconnect")
def gmail_disconnect_route(request: Request) -> Response:
    """Revoke the access at Google and delete the local token file.

    Letters, replies and contacts are untouched — this route holds no session and
    reaches no table. Disconnecting a mailbox is not a reason to lose the record
    of what was sent from it.
    """
    if not _same_origin(request):
        _log.warning("Gmail disconnect refused: the form came from another site")
        return PlainTextResponse(
            "Diese Anfrage kam nicht von dieser Anwendung.", status_code=_FORBIDDEN
        )
    outcome = gmail_link.disconnect()
    if outcome is gmail_link.Revocation.REFUSED:
        # The local credential is gone either way; say so in the log *and* on the
        # panel, since the token may still be live at Google and only the person
        # holding that account can finish the job.
        _log.warning("Gmail token deleted locally but not confirmed revoked")
    return _back_to_panel(_REVOCATION_NOTICE[outcome])


__all__ = [
    "GmailNotice",
    "get_active_feed_names",
    "router",
    "set_active_feed_names",
]


# The application's authentication and same-origin middleware protect these routes.
def _login_owner(request):
    return str(request.scope.get('user_email') or request.scope.get('user') or 'authenticated-workspace')


@router.get('/settings/ai/claude/status')
def claude_login_status(session: Session = Depends(get_db)):
    from ... import ai_models, claude_login
    if ai_models.api_key(session, 'claude'):
        result = {'state':'api_key'}
    else:
        result = claude_login.status()
    return JSONResponse(result, headers={'Cache-Control':'no-store'})


@router.post('/settings/ai/claude/disconnect')
def claude_disconnect(session: Session = Depends(get_db)):
    from ... import ai_models, claude_login
    if ai_models.api_key(session, 'claude'):
        return JSONResponse({'message':'Claude verwendet einen API-Schlüssel. Bitte den Schlüssel in der Verbindungskonfiguration entfernen.'}, status_code=409)
    try:
        result = claude_login.disconnect()
    except ValueError as exc:
        return JSONResponse({'message':str(exc)}, status_code=409)
    except RuntimeError as exc:
        return JSONResponse({'message':str(exc)}, status_code=503)
    return JSONResponse(result, headers={'Cache-Control':'no-store'})


@router.post('/settings/ai/claude/login')
def claude_login_start(request: Request):
    from ... import claude_login
    try:
        result = claude_login.start(_login_owner(request))
    except ValueError as exc:
        return JSONResponse({'message':str(exc)}, status_code=409)
    return JSONResponse(result, headers={'Cache-Control':'no-store'})


@router.get('/settings/ai/claude/login/{login_id}')
def claude_login_poll(login_id: str, request: Request):
    from ... import claude_login
    try: result = claude_login.poll(login_id, _login_owner(request))
    except KeyError: raise HTTPException(404, 'Anmeldung abgelaufen. Bitte erneut starten.') from None
    return JSONResponse(result, headers={'Cache-Control':'no-store'})


@router.post('/settings/ai/claude/login/{login_id}/{action}')
def claude_login_action(login_id: str, action: str, request: Request, code: str = Form('')):
    from ... import claude_login
    try:
        if action == 'code': result = claude_login.submit(login_id, _login_owner(request), code.strip())
        elif action == 'cancel': result = claude_login.cancel(login_id, _login_owner(request))
        else: raise HTTPException(404)
    except KeyError: raise HTTPException(404, 'Anmeldung abgelaufen. Bitte erneut starten.') from None
    except ValueError as exc: return JSONResponse({'message':str(exc)},status_code=422)
    return JSONResponse(result, headers={'Cache-Control':'no-store'})


@router.post('/settings/ai/gemini/cash')
def save_gemini_cash_route(amount: str = Form(...), currency: str = Form(...), session: Session = Depends(get_db)):
    from ... import ai_usage
    try:
        result = ai_usage.save_gemini_cash(session, amount, currency)
    except ValueError as exc:
        return JSONResponse({'message': str(exc)}, status_code=422)
    return JSONResponse(result, headers={'Cache-Control': 'no-store'})


@router.get('/settings/ai/gemini/spending')
def gemini_spending_read(session: Session = Depends(get_db)):
    from ... import gemini_spending
    return JSONResponse(gemini_spending.refresh(session), headers={'Cache-Control':'no-store'})


@router.post('/settings/ai/gemini/spending/config')
def gemini_spending_config(table: str = Form(...), project: str = Form(...), services: str = Form(...),
                           location: str = Form(...), session: Session = Depends(get_db)):
    from ... import gemini_spending
    try:
        return JSONResponse(gemini_spending.save_config(session, table, project, services, location))
    except ValueError as exc:
        return JSONResponse({'message':str(exc)}, status_code=422)
