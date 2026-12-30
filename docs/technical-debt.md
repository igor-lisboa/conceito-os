# Technical debt against the full specification

This document lists what the full specification (in `specs/`) requires and the code
does **not** yet do, plus shortcuts taken to reach a functional MVP. Each item says
which spec requirement it pays off, how urgent it is, and what it depends on.

The order in which this debt and the new MVP scope (SocialMind simplification, 2026-12-15) are delivered is the [delivery plan](../specs/planning/delivery-plan.md); each DLV item names the TD items it closes.

Use it to plan work. When an item is done, move it to the **Paid** section at the
bottom with the commit or PR and the test that proves it. Update the module spec
status and Evidence at the same time (see [specs/PROCESS.md](../specs/PROCESS.md)).

Sizes are rough guides for planning, not estimates: **S** is a few days of
work, **M** is one to two weeks, **L** is more than two weeks. Engineering confirms
them when the backlog is built (see [engineering deliverables](../specs/planning/engineering-deliverables.md)).

---

## Where the functional MVP stands

Working today, with tests on SQLite and PostgreSQL (the quality gate prints the current count):

- Sign-in by email, password recovery, welcome email, first administrator command.
- Organizations, memberships, the role matrix, and per-client visibility.
- Clients, archiving, and the brand briefing.
- Content lifecycle with versions, internal review, client approval through the
  portal, scheduling, manual publishing, and failure handling.
- Audit trail of every change (append-only).
- Notifications in the app and by email for the review events.
- Team invitations, access removal, organization settings with time zone, owner audit screen.
- Sign-in attempt limits, brand library as links, archived clients, published link per piece.
- Manual CRM (leads and proposals) and the monthly metrics report with N/D.
- Language choice (English and Portuguese), local Docker database and mail server.

Phase 1 code scope is complete except the items marked *partly* in the P1 table. What is left before go-live is external work (accounts, domain, backups, the production database) and the open P1 items.

---

## Priorities

| Priority | Meaning |
| --- | --- |
| **P0** | Needed before the first real agency uses the system. Safety, data, or the team cannot work without it. |
| **P1** | Needed to finish Phase 1 (the MVP as agreed in [phase-1-decisions](phase-1-decisions.md)). |
| **P2** | Phase 2: operations and strategy. |
| **P3** | Phase 3: advanced intelligence and automation. |
| **P4** | Phase 4: multi-agency SaaS. |

---

## P0: before real use

| ID | Debt | Spec reference | Why it matters | Size | Depends on |
| --- | --- | --- | --- | --- | --- |
| TD-13 | Backups of the production database, with a restore test that is run and recorded. | ARC-005, NFR-040 | Losing agency content would be irreversible. | S | Production database provider |
| TD-39 | Deploy to Vercel and check it end to end against a real PostgreSQL server, with real SMTP. | PD-14, deployment guide | Only the local Docker setup has been exercised. | S | TD-13, TD-45 |
| TD-40 | Rotate the administrator password for production, and set every production secret only in the hosting settings. | PD-76, PD-94 | The local development password must not be used in production. | S | TD-39 |
| TD-45 | Verified email domain and SMTP account with the provider. | AUTH-002, PD-73, NTF-001 | Welcome and reset emails need a provider that delivers them. | S | Provider account |
| TD-47 | [done 2026-12-29 for people and leads: JSON export (`apps/core/data_export.py`, `apps/core/tests/test_data_export.py`). Open: the lawyer's view of the bases, waived for now by D-91, and data typed by link visitors] Personal data: export on request. Anonymization is done for team members (AUTH-024), leads and client-role contacts (the same as team members). Retention is decided: keep everything forever, anonymize (D-17). Legal basis per data type is still open. | SEC-009, SEC-011, DAT-011 | Required by LGPD. | M | Legal review of the bases (D-17) |
| TD-44 | Clear the two remaining HSTS warnings from `manage.py check --deploy` (subdomains and preload), once the domain is stable. | SEC-006 | Only worth doing after the domain is final, because preload is hard to undo. | S | TD-39 |

## P1: to finish Phase 1

| ID | Debt | Spec reference | Why it matters | Size | Depends on |
| --- | --- | --- | --- | --- | --- |
| TD-04 | [done for month view, agenda, duplicate, and drag to change a planned date (PRO-015, PRO-016). Scheduled pieces cannot be dragged (PD-46)] **Calendar views:** month, week, and a daily agenda on phones; filter by client, channel, stage, and date; duplicate a piece from the calendar; change a date with validation. | CAL-001..004, CAL-006, CAL-011 | The calendar is how the team plans. Today there is only a filtered list. | M | Timezone (TD-09) |
| TD-07 | [done for the bottom bar and the collapsible filters (NAV-014, D-29). The step-by-step piece editor moved to P2 as TD-51] **Phone navigation:** bottom bar (Home, Clients, Calendar, Tasks, More); filters in a collapsible panel; the piece editor in steps (text, media, date, review). | NAV-002, 15.1, 18.1 | The spec treats phones as a first-class target, not a shrunk desktop. Today the layout is responsive CSS only. | M | TD-04, TD-05 |
| TD-36 | [done for WCAG 2.2 AA automated checks (axe-core, 198 page views on 2026-12-29: 4 target-size reports left where a fixed bar covers part of a field), keyboard focus on the board and calendar (every focus stop visible), and the 200% zoom check (640 px, no horizontal scroll). Open: a screen reader pass, which needs a person with a screen reader] **Accessibility check** of the screens against WCAG 2.2 AA, with a keyboard and a screen reader pass. | NFR-010, NFR-011, DSG-003 | The spec makes AA the target; only colour contrast has been checked so far. | S | None |
| TD-14 | [done for logs. Alerts that page a person need an external service] **Logs and alerts** for failed emails, failed sign-ins and server errors. | ARC-006 | Today failures are logged to the console only. | S | TD-39 |

## P2: Phase 2 (operations and strategy)

| ID | Debt | Spec reference | Size |
| --- | --- | --- | --- |
| TD-16 | [checklist done: ONB-011 to ONB-019] Briefing with conditional questions, identity and onboarding checklist. | ONB-005, ONB-006 | M |
| TD-17 | [done 2026-12-30, DLV-208; the files of BRD-008 wait for D-14] Identity audit and redesign with moodboards and before/after comparison. | BRD-001..010, UC-15 | L |
| TD-18 | [done 2026-12-30, DLV-207] Strategy, DNA and per-network strategy with versions and approvals. | STR-001..008, UC-05 | L |
| TD-19 | Metrics imported from the networks through their APIs; charts; PDF export. | MET-001, MET-004, MET-006, MET-007 | L |
| TD-20 | Social network connections: OAuth, token renewal, publishing through the APIs, fallback to manual. | INT-001..009, PD-05 | L |
| TD-24 | [done 2026-12-30, DLV-205 and DLV-206] Agency finance: contracts, instalments, costs, hours, margin and overdue alerts. | FIN-001..009, UC-12 | L |
| TD-28 | [done 2026-12-30, DLV-209] Seasonal calendar with Brazilian dates and assisted 30-day planning. | CAL-007..010, UC-06 | M |
| TD-51 | [done 2026-12-30, DLV-214] Piece editor in steps on phones (text, media, date, review), moved from P1 by D-29. | NAV-002, 18.1 | M |
| TD-52 | Browser check of the 2026-12-23 batches (Agenda merge, post delete and its task check, undo of an approval, country picker, landscape board, back links, the People month view, the client rule for tasks, the Grid and List tabs, the links panel, boost currencies), with ui-flow-tester on the throwaway database. | D-137 to D-148, UXC-37 to UXC-57 | S |
| TD-54 | UI flow test of 2026-12-23 (throwaway database, five roles, two viewports) found items not yet fixed: breadcrumbs and phone tap targets, English option labels in the boosts form and report metrics, the audit log showing raw codes, calendar start-of-week and the view reset to the 1st, ISO dates on the lead page, usernames shown in assignee labels, archive without confirmation, the calendar legend taking most of a phone screen. Decisions D-154 and D-155 are open for the link page. Fixed in the same batch: New content shown to freelancers, CRM column titles in English, the no-login and link-expiry toggles, the breadcrumb trail hidden on desktop. | UXC-06, UXC-07, UXC-09, UXC-10, UXC-12, UXC-27, UXC-29, SCR-001, NFR-010 | M |
| TD-53 | Money in the finance module is still in reais only; the boosts have their own currencies (D-130, UXC-57). Finance entries need the same per-amount currency. | FIN-027, D-130 | M | D-130 confirmation of the finance rules |
| TD-35 | [done 2026-12-30, DLV-215; the logo is final, D-216] Formal design system: SVG logo, token validation, component states guide. | DSG-006, DSG-008 | M |
| TD-37 | [partly 2026-12-29: `e2e/`, 12 flows run by hand; run by hand by decision (D-178); role matrix check built, PRM-016] End-to-end browser tests of the main flows, and a check that the role matrix is complete. | section 12 | M |
| TD-38 | Performance targets and a load test. Script built (`scripts/load/latency_check.py`); the run against production PostgreSQL is pending (DLV-007, DLV-091). | NFR-030..032 | S |

## P3 and P4: later phases

| ID | Debt | Spec reference | Phase |
| --- | --- | --- | --- |
| TD-21 | AI engines: DNA memory, Lab experiments, Radar, Pulse, Trends, Updates; provider layer with cost per task. | section 4, AI-001..061, ARC-007 | P3 |
| TD-22 | Automations with triggers, safeguards and an execution log. | AUT-001..020 | P3 |
| TD-25 | Trend pipeline (collection, deduplication, classification) and platform update tracking. | AI-050..061 | P3 |
| TD-27 | Notification digests and intelligence alerts. | NTF-008 | P3 |
| TD-33 | File storage service for uploads, video processing and quotas. | ARC (media), NFR-031, D-14 | P3 |
| TD-46 | Idempotent jobs and webhooks with dead-letter handling. | ARC-003 | P3 |
| TD-23 | SaaS billing: plans, gateway, webhooks, grace periods, suspension, subscription dashboard. | BIL-001..016, section 3.8 | P4 |
| TD-50 | Self-service onboarding, plan limits and usage policies. | Phase 4 | P4 |

---

## Known shortcuts in the code (not spec items)

These are choices made to reach the MVP. They are fine now, but each one has a
cost later.

| ID | Shortcut | Risk | When to fix |
| --- | --- | --- | --- |
| TD-S6 (done 2026-11-16) | Publishing is marked by hand. The link is kept (TD-43) and the method is recorded as `manual` (2026-11-04). | Relies on people remembering to mark it. | With TD-20 |
| TD-S7 | The database has no `WHERE`-level row security; tenant isolation is in application code, tested. | A future bug in a query could leak data. | Consider with TD-37 |
| TD-S8 (done 2026-11-16, idle sign-out) | Session cookies and password reset links use the Django defaults (sessions in the database). | Fine for now; no session limit per device yet. | With TD-11 |
| TD-S10 | Monthly metrics are typed by hand. Nothing checks them against the network. | Wrong numbers can reach a report. | With TD-19 |
| TD-S15 | Country flags are emoji. Windows often shows the two letters instead of a flag. | A flag reads as letters; the country name next to it still tells the country. | When the phone selector is checked on Windows; then SVG flags |
| TD-S16 | The board side by side on tablets in landscape (D-140) conflicts with the rule "no tablet-specific layout" (CLAUDE.md, ui.md). | The rule and the build disagree until Igor confirms or changes one. | Igor's confirmation (open with D-140) |

---

## Paid

| ID | Done on | Evidence |
| --- | --- | --- |
| TD-10 | 2026-12-16 | Per-user preferences by type and channel (NTF-005, built 2026-12-10). Closed after a check (DLV-216, answer 10A): `apps/notifications/tests/test_task_and_email_settings.py` (NotificationChoicesTests) |
| TD-01 (manual minimum) | 2026-11-01 | `apps/crm/tests/test_crm.py`, `apps/reports/tests/test_reports.py` |
| TD-02 | 2026-11-01 | `apps/clients/tests/test_library.py` |
| TD-03 | 2026-11-01 | `apps/accounts/tests/test_team.py` |
| TD-08 | 2026-11-01 | `apps/core/tests/test_audit_view.py` |
| TD-09 | 2026-11-01 | `apps/accounts/tests/test_throttle_and_timezone.py` |
| TD-12 (counts in a shared database table, atomic per failure) | 2026-11-01, counter moved 2026-11-16 | `apps/accounts/tests/test_throttle_and_timezone.py`, `apps/accounts/tests/test_login_failures.py` |
| TD-34 (dark mode with the MVP, PROPOSAL palette; answer 10B) | 2026-11-16 | `web/static/css/app.css`; `apps/core/tests/test_theme_contrast.py` |
| TD-S6 (link required for a manual publication, answer 7A) | 2026-11-16 | `apps/production/tests/test_published_link.py` |
| TD-S8 (idle sign-out, PROPOSAL 8 hours, answer 6A) | 2026-11-16 | `apps/accounts/tests/test_idle_timeout.py`; `apps/accounts/middleware.py` (IdleTimeoutMiddleware) |
| TD-S9 (sign-in counters are atomic SQL increments in the `LoginFailure` table; no cache table needed) | 2026-11-16 | `apps/accounts/tests/test_login_failures.py`; migration `apps/accounts/migrations/0005_loginfailure.py`; parallel-request path not covered by a test (SQLite in-memory cannot run it), PostgreSQL run passed (2026-11-16) |
| TD-15 | 2026-11-01 | `apps/accounts/tests/test_throttle_and_timezone.py` |
| TD-43 | 2026-11-01 | `apps/production/tests/test_published_link.py` |
| Notifications (NTF-001..004, 006 partly) | 2026-11-01 | `apps/notifications/tests/`, `apps/production/tests/application/test_notifications_events.py` |
| Client archiving (CLI-005) | 2026-11-01 | `apps/clients/tests/test_services.py` |
| TD-04 (month, agenda, duplicate) | 2026-11-01 | `apps/production/tests/test_comments_and_planning.py` |
| TD-05 (board) | 2026-11-01 | `apps/production/tests/test_comments_and_planning.py` |
| TD-06 | 2026-11-01 | `apps/tasks/tests/test_tasks.py` |
| TD-07 (bottom bar) | 2026-11-01 | `web/templates/base.html` (checked by the page tests) |
| TD-11 (optional) | 2026-11-01 | `apps/accounts/tests/test_mfa.py` |
| TD-14 (logs) | 2026-11-01 | `config/settings/base.py` |
| TD-26 | 2026-11-01 | `apps/portal/tests/test_sections.py` |
| TD-29 | 2026-11-01 | `apps/production/tests/test_comments_and_planning.py`, `apps/portal/tests/test_sections.py` |
| TD-S1 (error pages) | 2026-11-02 | `apps/core/tests/test_error_pages.py`, `web/templates/403.html`, `web/templates/404.html`, `web/templates/500.html` |
| pt-BR catalog encoding (34 double-encoded lines repaired) | 2026-11-02 | `apps/core/tests/test_i18n.py` (catalog test) |
| TD-S3 (Mailpit pinned to `v1.28.2`) | 2026-11-02 | `docker-compose.yml`; tag verified by pulling it; container healthy |
| TD-48 (email language per person, NTF-010) | 2026-11-02 | `apps/notifications/tests/test_email_language.py`, `apps/accounts/tests/test_website_language.py` |
| Calendar drag of planned dates (PRO-015, PRO-016) | 2026-11-02 | `apps/production/tests/test_planned_date.py` |
| TD-S14 (board drag on manual moves, PRO-017) | 2026-11-02 | `apps/production/tests/test_board_drag.py` |
| TD-S11 (MFA secret encrypted at rest, key in `MFA_ENCRYPTION_KEY`; production refuses to start without it) | 2026-11-02 | `apps/accounts/tests/test_mfa_encryption.py`, `apps/accounts/tests/test_mfa_key_check.py`; migration `apps/accounts/migrations/0004_encrypt_mfa_secret.py` |
| TD-S4 (visibility rule in one `Scope` in policy.py; the read side applies it as a filter) | 2026-11-16 | `apps/production/tests/test_queries.py`; `apps/production/domain/policy.py` |
| CRM lead anonymization (DAT-011) | 2026-11-16 | `apps/crm/tests/test_lead_anonymize.py`; `apps/crm/anonymize.py` |
| CAL-001 campaign entity and campaign filter (decided 10A) | 2026-11-16 | `apps/clients/tests/test_campaigns.py`; `apps/clients/campaign_views.py`; `apps/production/planning.py` (PlanningFilterForm.campaign) |
| D-16 per-person CRM access (decided 4B) | 2026-11-16 | `apps/accounts/tests/test_crm_access.py`; migration `accounts/0007_membership_crm_access` (grants existing account managers) |
| TD-DAT (soft delete everywhere; team and comments soft deleted, anonymization of team members) | 2026-11-16 | `apps/accounts/tests/test_soft_delete_and_anonymize.py`; migrations `accounts/0006`, `clients/0002`, `production/0005` |
| SEC-017 client wall (every client screen checked for another client's data) | 2026-11-16 | `apps/core/tests/test_client_wall.py` |
| TD-S5 (sign-in by email only; usernames no longer sign in) | 2026-11-16 | `apps/accounts/tests/test_auth.py` (`test_username_no_longer_signs_in`); `apps/accounts/backends.py` |
| TD-S12 (QR code on the MFA setup screen; the typed key stays as fallback) | 2026-11-02 | `apps/accounts/tests/test_mfa_qr.py`; `apps/accounts/mfa.py` (`provisioning_svg`) |
| TD-49 (internal contracts for states, audit actions and notification kinds, checked by test; no public API or jobs exist yet) | 2026-11-16 | `docs/api-contracts.md`; `apps/production/tests/test_api_contracts.py` |
| TD-31 (compare two versions side by side, read-only, PRO-004 PROPOSAL) | 2026-11-16 | `apps/production/tests/test_version_compare.py`; `apps/production/views.py` (`ContentCompareView`); `web/templates/production/content_compare.html` |
| TD-S13 (comments editable and deletable by their author, PROPOSAL D-30) | 2026-11-02 | `apps/production/tests/test_comment_edit_delete.py`; migration `apps/production/migrations/0003_comment_edited_at.py` |
| Session gap in AUTH-012 (removal left open sessions signed in; found in review) | 2026-11-02 | `apps/accounts/tests/test_session_revocation.py`; `apps/accounts/sessions.py` |
| Calendar and board filters by channel, owner and state (CAL-001, NAV-014) | 2026-11-04 | `apps/production/tests/test_planning_filters.py`; campaign filter still open (no campaign entity) |
| TD-S2 (welcome email follows the person's chosen language, pt-BR by default) | 2026-11-02 | `apps/production/tests/test_task_follows_planned_date.py` (`WelcomeEmailLanguageTests`) |
| CAL-003 (open tasks follow the planned date) | 2026-11-02 | `apps/production/tests/test_task_follows_planned_date.py` |

---

## How to use this list

1. Pick the next **P0** item, then **P1**. Keep each change small enough to test.
2. A change that touches a rule starts in the spec, as in [PROCESS.md](../specs/PROCESS.md).
3. Add a line to [CHANGELOG](../specs/CHANGELOG.md) for each item done.
4. If you find new debt while working, add it here with an ID (`TD-NN`, or `TD-SN` for shortcuts), not in a comment in the code.
