# RauteOS · Liquid Glass

The production UI applies the approved Liquid Glass direction to the existing
workspaces. Mode: Operate. Preserve real routes, forms, workflow state and data.

## Identity

Use `static/brand/raute-kopf-wordmark.svg` unchanged from the website's original
`website/public/beta/assets/raute-kopf-wordmark.svg`. Keep the product name
RauteOS as a separate label. Do not construct a substitute wordmark or plus.
The favicon is the original standalone `website/public/favicon.png`.
Document letterheads retain their original agency or customer artwork.

## Material and colour

`static/liquid-glass.css` is the final shared style layer, loaded after the page
and shell styles. Its fingerprint invalidates browser caches on changes.
Colours: coral #ff8b50 for actions, lime #bddf69 for selected navigation,
pink #ff65b7 and mint #e7f3ef as supporting brand colours. Reading surfaces are
opaque; navigation chrome uses gentle translucency. Dark mode has its own
surface, ink and status tokens. New visitors default to light; explicit theme
preferences remain respected.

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
