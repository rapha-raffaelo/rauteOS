# RauteOS · Liquid Glass

The production UI applies the approved Liquid Glass direction to the existing
workspaces. Mode: Operate. Preserve real routes, forms, workflow state and data.

## Identity

Use `static/brand/raute-kopf-wordmark.svg` unchanged from the website's original
`website/public/beta/assets/raute-kopf-wordmark.svg`. The header shows the wordmark alone, without product labels, page names or customer breadcrumbs. Do not construct a substitute wordmark or plus.
The favicon is the original standalone `website/public/favicon.png`.
Document letterheads retain their original agency or customer artwork.

## Material and colour

`static/liquid-glass.css` is the final shared style layer, loaded after the page
and shell styles. Its fingerprint invalidates browser caches on changes.
Colours: coral #ff8b50 for actions, lime #bddf69 for selected navigation,
pink #ff65b7 and mint #e7f3ef as supporting brand colours. Reading surfaces are
opaque; navigation chrome uses gentle translucency. Dark mode has its own
surface, ink and status tokens. The approved design starts light, independently of the old prototype setting.
Explicit choices in this design use the new `raute-glass-theme` preference.

Cards use 22px radii, CRM cards 18px, fields 14px, buttons 24px. No decorative
link arrows. Directional pagination and state movement keep their affordances.
The original system typography supports the requested Apple-like application
character. Keep text readable and glass effects subordinate to the work.

## Responsive implementation

The mobile header keeps the original wordmark and full-navigation menu. The
bottom quick navigation floats above the safe area. Never put a backdrop filter
on its sidebar ancestor: that creates a containing block for fixed positioning
and incorrectly moves the bottom bar over the logo.

## Validation

Desktop/mobile renders: Desk, Intelligence, Sales CRM, briefing dialog and login.
Dark-mode Desk checked separately. Regression suites cover themes, navigation,
authentication, CRM activities, Desk, assets and topics. Artwork equality is
checked against the original website files.

## Composition and entry point

The shared rounded application window has a full-width header, a 224px sidebar,
and an inset reading surface. The root route renders the Desk; the original
portfolio remains at `/portfolio`. The Desk uses the approved split focus panel,
open task list and a calendar with today's planned CRM meetings, bounded by the
configured local timezone. All counters and agenda entries come from live data.
The original logo is in the shared header, including mobile. Legacy page
headers use the same surface token in both themes.

## Automatic decision support and coverage

The Desk requests a structured decision template after fresh data arrives, when
there is a decision or task to address. The response includes the decision,
options, recommendation and missing information. It is advisory, never a customer
approval. Server caching and per-key locking avoid duplicate generation for the
same person, local day and facts. Model failures leave the factual overview
usable. There are no manual rephrase or briefing-deepening controls.

Top news prefers today's relevant coverage. When none is available, it shows
the latest relevant coverage with the original dates and a clear latest-available
heading. Profiles and Desk share the local publication-day query, including nominal
feed timestamps later within today. While a news run is active, a lightweight
endpoint refreshes the list every ten seconds without restarting decision support.
Temporary request failures retain the articles already displayed.
The large open-opportunities total is no longer shown in the focus area.

Task cards and counters exclude automatic topic drafts and onboarding pitches.
Only explicitly requested, edited or approved/released texts qualify for the
asset/approval list; moving or starring an automatic card does not qualify it.
Existing hidden card history is preserved, and manually created tasks remain
visible. The same eligibility rule filters Desk approval decisions.

Decision support shows a three-line recommendation preview by default. Native
details exposes the full decision, options and missing facts on demand. New
recommendations use at most two short sentences and plain language.

Assets display original topic sources before the asset list, and separately the
source snapshot stored for each asset. Missing historical snapshots are explicit;
topic links are not retroactively presented as asset evidence. The Desk generates
decision support silently without a generation-status message.

Topic selection no longer forces a daily research question after an empty or
failed relevance review. Quality criteria require a concrete client connection,
substantial news value and a distinct contribution. Current weak news cannot
displace all older recent material. Untouched legacy forced questions are hidden
from topic recommendations and counts; deliberate activation or text work remains
accessible and stored records are retained.
