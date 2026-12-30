---
id: nfr
status: draft
phase: all
version: 1.11
updated: 2026-12-30
---

# Non-functional requirements

New in the review. The source spec states several qualities without targets; this file collects them. Items marked PROPOSAL or with a TBD target need the product owner/engineering to set the number (D-22).

## Locale

- **NFR-001** The UI is available in English (default), Brazilian Portuguese, European Portuguese, Spanish, French, Italian and German (D-218). Each visitor chooses the language on every page; the choice is kept per browser. Business messages are translated at the web edge, never in the domain. 
- **NFR-002** Every language has the same texts, all translated, with the same fields in place; an untranslated entry fails the test suite. Strings missing from the catalog are a review item, not a test failure. Error pages (404, 403, 500) are translated the same way. Evidence: `apps/core/tests/test_i18n.py`, `apps/core/tests/test_error_pages.py`. `apps/core/tests/test_languages.py`.
- **NFR-005** Somebody who never chose a language MUST get the one of their device, and English when the device asks for a language the site does not have or says nothing. For a signed-in person it becomes their language, used in their emails and on other devices, until they choose another (D-218). *Built 2026-12-30:* `apps/accounts/middleware.py`; test `apps/core/tests/test_languages.py`.
- **NFR-004** Currency BRL; Brazilian date/number formats in the UI. PROPOSAL. Date and month fields drawn by the browser MUST open with the saved date in both UI languages: their value is always written as `2026-12-30`, and the browser shows it in the person's format. *Built 2026-12-30:* `apps/core/date_inputs.py`; test `apps/core/tests/test_date_inputs.py`.
- **NFR-003** Timezone per organization, default `America/Sao_Paulo`; publishing date/time per channel. PROPOSAL for the default. Since 2026-12-15 (D-89) each user may also have their own time zone, and the list is the full IANA list ([AUTH-045 to AUTH-047](../modules/auth-organization.md)).

## Accessibility

- **NFR-010** Target WCAG 2.2 level AA. PROPOSAL — the source asks for "WCAG contrast", keyboard and touch targets without naming a level. *The main pages are checked at 360 px, with no sideways scroll, by `e2e/flow_pages.py` (2026-12-29).*
- **NFR-011** Full keyboard operation, visible focus, touch targets suitable for mobile, no meaning by color alone. *Partly built 2026-12-28:* controls under 44 px on phones fixed in the phone block of `web/static/css/app.css` (test: `apps/core/tests/test_ux_rework_styles.py`, PhoneTouchTargetTests). *2026-12-29:* a keyboard walk of seven main pages finds every stop visible (date fields had no outline inside them; fixed). Open: inline prose links, the login "Forgot your password?" link, footer links, one client list row and the social-network checkbox labels.

## Compatibility

- **NFR-020** Current Chrome, Safari, Edge, Firefox; tested on Safari iPhone and Chrome Android ([NAV-005](../ux/navigation-responsive.md)). *Not checked by a test: see NAV-005.*

## Performance (targets TBD)

- **NFR-030** Pages and lists remain usable on mobile networks; large lists paginate or virtualize.
- **NFR-031** Media uploads support large videos with progress and resume or retry. Limits (decided 2026-11-16, D-22): images 10 MB, documents 25 MB; video limits follow with TD-33 (Phase 3).
- **NFR-032** Target page-load latency (decided 2026-11-16, D-22): 95% of common pages load in under 1 second at expected load. Load test at twice the expected number of users: 10 expected users (decided 2026-11-16, answer 4), so the test runs at 20.

## Reliability

- **NFR-040** Backups with tested restore ([ARC-005](architecture.md)). Decided 2026-11-16 (D-22): daily backups kept 30 days; recovery point 24 hours; recovery time 4 hours.
- **NFR-041** No loss of drafts on network error, edit conflict or integration failure (UC-EXC-001/002).
- **NFR-042** Availability target (decided 2026-11-16, D-22): 99.5% per month. *Not checked by a test: it is measured on the hosting after go-live.*

## Cost and observability

- **NFR-050** AI cost tracked per task, client and organization ([AI-003](../modules/ai-intelligence.md)). *Not built: Phase 3, with the AI layer (DLV-301).*
- **NFR-051** Storage quotas per organization; video storage cost monitored. *Not built: there is no file storage (D-106).*
- **NFR-052** Structured logs and alerts for job, webhook and integration failures. *Built as logs only (D-100, D-120): `apps/core/tests/test_server_error_log.py`. Jobs, webhooks and integrations are not built.*
- **NFR-053** On phones the page MUST keep its size: focusing a field MUST NOT zoom, and no page is wider than the screen. The deliberate two-finger zoom MUST stay available (WCAG 1.4.4). (D-180.) *Built 2026-12-29: fields use 16 px text on phones; `e2e/flow_pages.py` checks the width at 360 px. Not checked on a real phone.*

## Open decisions

- D-22 Numeric targets (latency, availability, RPO/RTO, upload limits). D-24 Languages beyond pt-BR.
