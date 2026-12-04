# Workflow audit — 4 December 2026

The client communication journey had working backend capabilities that were not
consistently reachable from the interface. This review fixes the confirmed
handoff, state, and data-loss problems without changing the product's design.

## Reviewed journey

Media or customer overview → topic exploration / Deep Dive → Blickwinkel and
user input → explicit activation → assets → version-specific approval → optional
media outreach → follow-up → result and review date.

Deep Dive and Blickwinkel remain available before activation. Activation is the
explicit transition into production. A general pitch can be drafted without a
journalist; sending requires a recipient and separate confirmation. The visible
workflow tabs allow returning to earlier work and inspecting completed records.

## Confirmed issues corrected

| Area | Previous behavior | Result |
| --- | --- | --- |
| Overview and legacy topic links | Could skip exploration or lose the new-topic request | Drafts open their Deep Dive; active topics open their Assets; `develop=1` opens the form |
| Starred media | Linked to the entire topic list | Opens the exact topic's Deep Dive |
| Media filters | Switching source/keyword or dismissing an article lost filters | Search, dates, publisher and category persist; changing source resets pagination |
| Deep Dive | Pending responses remained visible indefinitely | Polls until ready/failed; preserves typed input; failed worker startup is reported |
| Deactivation | Expired news windows could make a previously active topic impossible to reactivate in the UI | Deactivated topics remain resumable; completed topics remain closed |
| Standalone Assets | No contextual continuation; misleading “Senden · bald” | Visible links to topic development, approvals and Pitches & Versand |
| Exact text navigation | Pitch tasks lost the selected text in legacy redirects | Existing workspaces open the exact asset/pitch; legacy texts without a workspace open their topic safely |
| Unsaved edits | Asset/topic switches, generation completion or topic completion could discard edits | Switch/close confirmation; newly generated assets do not replace a dirty editor; drafts survive workflow tab changes |
| Approval → editor | Repeated requests could show the previously selected asset | Each request opens the exact requested asset |
| Claims checking | Progress claimed a new draft was being written | Separate checking operation and progress text |
| Approval labels | Customer-approved text still appeared as a draft | Version-aware approval status, stale approval and actual delivery remain distinct |
| Generic pitch | Missing recipient led to an unusable send form | Explicit route to contact selection and instructions for a personal pitch |
| Exclusive delivery | Could not change/cancel the choice before sending | Choice remains editable until a send starts; send/expiry locks remain intact |
| Completed topics | Effective closed status could hide pitch history | Assets and pitch history remain readable; reopening is available from Ergebnis |
| Follow-up / review dates | Dates were stored only inside the topic | Idempotent dated tasks appear in Aufgaben and Desk and link to their originating step |
| Waiting overview | Count linked only to the first waiting pitch | Expandable list exposes every waiting item |
| Ask RAUTE | Themen context was omitted | Current topic identity is passed through |
| Task deletion | Confirmation said permanent deletion | Explains the recoverable 12-week trash |
| Overview KPI link | Linked to a nonexistent route | Links to the available KI-Sichtbarkeit monitoring view |

Reminder refreshes retain assignments, task stages and user edits. Source dates
are edited in the topic. Existing Done tasks stay Done when a source is reactivated;
refreshing does not reopen user-completed work. Resolved follow-ups close their
derived task. Reopening a completed topic closes its previous review task.

## Validation

- All 238 frontend tests passed across 48 files.
- 246 backend integration tests passed across topic workflow, automation,
  activation, Desk, Themen, opportunities, tasks, workbench and agenda routes.
- Reminder/worklist checks passed (55 tests, overlapping the integration suite).
- Production frontend build passed.
- Headless Chrome with synthetic API fixtures verified exploration → development
  → activation, retained topic input, cancelled dirty-editor switching, preserved
  edits across workflow steps, standalone Assets → approval, and the CTA fitting
  a narrow layout. No browser exceptions. Desktop and narrow layouts inspected.
- Backend tests use mocked delivery. No real customer emails were sent.

## Remaining scope and limitations

- Monitoring → KPIs is still explicitly a placeholder, not a completed KPI workflow.
- Existing profile, strategy and main navigation were reviewed for continuity;
  this does not certify every integration, account state or historical record.
- Gmail delivery, external publishing and AI writing quality were not exercised
  against live recipients/providers in this audit. Existing version, recipient,
  duplicate-send and exclusive-delivery safeguards pass backend tests.
- The eight-step workflow primarily describes media outreach. Other asset formats
  can be exported/copied and their result recorded; this audit does not add new
  publishing channels.
