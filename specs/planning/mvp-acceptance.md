---
id: acc
status: draft
phase: MVP
version: 1.18
updated: 2026-12-30
---

# MVP acceptance criteria

Tick `[x]` only with evidence (test/PR) recorded in the corresponding module.

| Criterion | Owner spec |
| --- | --- |
| [x] Admin creates organization, user and client; isolation between organizations proven | [AUTH](../modules/auth-organization.md), [SEC](../technical/security-privacy.md) |
| [x] Briefing creates a structured record with files and history (ONB-020; files are links, D-106) | [CLI](../modules/clients-briefing.md) |
| [x] Calendar creates and filters content by client, channel, state and date (evidence: `apps/production/tests/test_planning_filters.py`, `test_planned_date.py`) | [CAL](../modules/calendar-seasonal.md) |
| [x] Kanban changes state with permission checks and an audit trail | [PRO](../modules/production-approval.md) |
| [ ] Content has briefing, artwork/file, script, caption, CTA and versions | [PRO](../modules/production-approval.md) |
| [x] Client sees only their pieces, approves or requests changes, and comments | [POR](../modules/client-portal.md) |
| [x] Notifications work and don't duplicate events (evidence: `apps/notifications/tests/test_adapters.py` `test_the_same_event_is_never_written_twice`, `test_assignee_notifications.py` `test_a_creative_named_on_a_new_post_is_told_once`, `test_task_and_email_settings.py` `test_running_it_twice_sends_one_reminder`; the daily run in production is DLV-080) | [NTF](../modules/notifications.md) |
| [x] Report identifies source, dates and missing metrics; no fictitious numbers shown as real | [MET](../modules/metrics-reports.md) |
| [ ] Private upload and short-lived URLs respect permissions | [CLI](../modules/clients-briefing.md), [SEC](../technical/security-privacy.md) |
| [ ] Critical flows have tests, error handling and verified backup/restore | [ARC](../technical/architecture.md) |

## SocialMind simplification scope (decided 2026-12-15, D-52)

Added 2026-12-15 by D-52 (answer 1C by Igor Lisboa): this scope ships before go-live. Pending Beatriz's confirmation. Confirmed by Beatriz 2026-12-16; the ticks below say what is built.

| Criterion | Owner spec |
| --- | --- |
| [x] A new organization's board has the 12 standard columns; the owner renames, reorders, adds and removes work columns and restores the standard; removed columns' cards show in Unset; Publicado is locked (D-54) | [PRO](../modules/production-approval.md), [DAT](../technical/data-model.md) |
| [x] Every drag is logged (who, when, from, to, note); a manual move into Ajuste or Aprovado needs a reason; a creative's drop outside the work columns is refused by the server (D-55, G-04) | [PRO](../modules/production-approval.md), [PRM](../product/01-roles-permissions.md) |
| [x] A failed publication shows in Ajuste with "Publishing failed" and its reason, keeps its approval, notifies, and never shows as published (D-85) | [PRO](../modules/production-approval.md), [states](../technical/states-events.md) |
| [x] A post needs a date, at least one network, at least one format per network (D-170) and at least one assignee, and is edited in the four-tab modal; the client never receives card text, art reference, internal notes, moves or assignees (D-56 to D-60) | [PRO](../modules/production-approval.md) |
| [x] Approval by login applies the client's rule; the card shows "X of N approved" and how many saw it, and the post page shows who approved, who asked for changes and who saw it (D-55, D-61) | [PRO](../modules/production-approval.md), [POR](../modules/client-portal.md) |
| [x] Approval by link (no login) approves with one decision and records typed name, time, IP, device, link and version; an expired or revoked link shows the "no longer valid" page; the link reaches one client only (D-61, D-62, G-08 to G-10) | [POR](../modules/client-portal.md), [SEC](../technical/security-privacy.md) |
| [x] The post chat and the client's general chat are shared by the client and the team members who see that client; internal notes never reach the client; chats refresh every `REALTIME_POLL_SECONDS` (D-63, D-64) | [POR](../modules/client-portal.md), [ARC](../technical/architecture.md) |
| [x] Finance (entries, recurring entries, categories, cash flow, annual view, opening balance) shows Realized and Forecast and is reachable by the owner only; the client's fee creates its recurring income (D-38, D-67 to D-71) | [FIN](../modules/agency-finance.md), [CLI](../modules/clients-briefing.md) |
| [x] The team agenda has people × days and month views, six tagged colours with labels, person and client filters, and a one-click done tick. Tasks show on the calendar on their dates (D-133, D-141, D-161, Igor 2026-12-28). The done tick is on the people × days grid, in the day pop-up (desktop) and in the agenda's Details (phones) (evidence: `apps/production/tests/test_calendar_tasks.py`, `test_calendar_people.py`, `apps/production/tests/test_calendar_status_icons.py`) | [CAL](../modules/calendar-seasonal.md), [DSG](../ux/design-system.md) |
| [x] The content calendar has month, week (Sunday to Saturday) and five-day views, the client filter and "More filters", stage colours with a legend, "+N more" and the day pop-up (D-73) (evidence: `apps/production/tests/test_calendar_views.py`, `test_calendar_status_icons.py`) | [CAL](../modules/calendar-seasonal.md) |
| [x] Onboarding starts when a client is created; the owner starts offboarding; steps in four areas are ticked by the owner or the client's account managers, with who, when, note and progress (D-75, G-23) | [ONB](../modules/proposals-contracts-onboarding.md) |
| [x] Each client has a Brand X-ray (five cards and an action plan) seen only by team members with access; the old briefing text is carried over (D-78, G-27) | [CLI](../modules/clients-briefing.md) |
| [x] The boosts ledger filters by month and client, computes new results and cost per result (`N/D` when not computable) and a totals row; only the owner and the client's account managers reach it (D-79, G-25) | [BST](../modules/paid-boosts.md) |
| [ ] The CRM board has six columns with counts, free drag with a move log, opt-out still blocks contact, and Contrato fechado offers "make a client and start onboarding" (D-74) | [CRM](../modules/crm-prospecting.md) |
| [x] Every new account gets an activation email to set its own password (7 days, once); nobody sets a password for anyone; no social network or tool password is stored anywhere (D-80, G-26) | [AUTH](../modules/auth-organization.md), [SEC](../technical/security-privacy.md) |
| [x] The WhatsApp support button shows bottom right for team users only, from `SUPPORT_WHATSAPP_NUMBER`, hidden when empty and in the portal (D-66, G-14) (evidence: `apps/core/tests/test_whatsapp_placement.py`, `apps/accounts/tests/test_support_and_legend.py`) | [NAV](../ux/navigation-responsive.md) |
| [x] People profiles (job title, birthday day and month, phone, responsibilities, notes) are edited by the person and the owner; client people never see team phones or birthdays; the team page shows the role legend (D-76, D-77, G-24) | [AUTH](../modules/auth-organization.md), [PRM](../product/01-roles-permissions.md) |
| [x] Each person may set their own time zone; times show in the viewer's zone (named when it differs), date-only rules follow the company's; the list is the full IANA list (D-89). *Evidence 2026-12-28: `apps/accounts/tests/test_profile_time_zones_birthdays.py`, `test_time_zone_note.py`, `test_throttle_and_timezone.py` (ran, passing).* | [AUTH](../modules/auth-organization.md) |
| [x] On a person's birthday they see the celebration (static with reduce motion, "Stop for today"), and allowed viewers see a 🎂 after their name (D-87). *Evidence 2026-12-28: `apps/accounts/tests/test_profile_time_zones_birthdays.py` (celebration, cake, client viewers get none, "Stop for today" in the page); `apps/core/tests/test_reduced_motion.py`.* | [AUTH](../modules/auth-organization.md) |
| [x] The dashboard shows the greeting and date, five counters, today's posts with a quick preview, my agenda tasks today with the overdue count and today's birthdays, all within the client wall (D-65, G-13) | [SCR](../ux/screens.md) |
| [x] The sidebar is one flat list in the NAV-021 order (Agenda after Approvals; Onboarding not a sidebar item, D-162) with the current look; the phone bottom bar is Home, Clients, Agenda, More (D-53, G-01, D-141, D-149, D-162) (evidence: `apps/core/tests/test_navigation_flat.py` `test_owner_sees_the_built_items_in_spec_order`, `test_phone_bar_is_home_clients_agenda_then_more`) | [NAV](../ux/navigation-responsive.md) |
| [x] Every new screen has empty, loading, success, recoverable-error and forbidden states (SCR-001) (evidence 2026-12-30: empty `apps/core/tests/test_empty_states.py`, loading `test_sending_state.py`, errors and forbidden `test_error_pages.py`, refusals and successes `use_cases/`) | [SCR](../ux/screens.md) |

## Responsive screens

- [x] Login and dashboard work on desktop and mobile without unnecessary horizontal scrolling. *Evidence 2026-12-28: browser audit (`scripts/audit/ux_audit.py`, throwaway DB): overflow 0 px on the dashboard at iPhone SE (375) and desktop (1920), and on the visitor login page at both. Open for touch targets: the phone login page has 3 controls under 44 px.*
- [x] Desktop Kanban with columns; on phones, the same columns side by side, dragged after a press and hold; lists show as cards (D-140, D-164). *Evidence 2026-12-29: D-140 and D-164 replaced the second half: Igor chose columns side by side on phones, dragged after a press and hold. Checked in a browser at 390 px; lists show as cards.*
- [ ] A client approves/requests a revision on mobile in a few steps, with readable art/video and caption. *The flow was checked in a browser at 360 px. Not ticked: the art is a link (D-106), so it is not readable on the page itself.*
- [x] Calendar: month/week on desktop; daily agenda and compact filters on mobile. *Evidence 2026-12-29: D-172 changed the phone part: the month shows how many items each day has and a tap opens the day. `test_calendar_views.py`, and checked in a browser at 390 px.*
- [x] A user without permission gets access denied even calling the API directly. *Evidence: `apps/core/tests/use_cases/`, `apps/core/tests/test_route_audit.py`.*
- [x] Navigation keeps the client context and allows going back. *Evidence 2026-12-29: `apps/clients/tests/test_focus_mode.py`, `apps/core/tests/test_breadcrumbs.py`.*
- [ ] Forms, uploads, alerts and confirmations work by touch and keyboard. *Forms, questions and drag were checked by keyboard and emulated touch. There are no uploads (D-106). Not ticked: a real phone.*
- [x] An integration error doesn't delete content being edited nor shows as a completed publication. *Evidence 2026-12-28: `apps/production/tests/domain/test_content.py` (failure needs a reason and is never published; keeps the approval), `apps/production/tests/test_board_failed_card.py`, `apps/production/tests/application/test_content_service.py` (failure then retry keeps history; a refused change saves nothing). Ran, passing.*

## Verification notes (2026-12-28, DLV-086)

- Still open, needs a person or a real account: the backup and restore test (TD-13, production database), Resend and real email delivery, a real client run.
- Still open, not built: private file upload with short-lived URLs (CLI-007, PD-03); briefing and artwork as file uploads (PRO-002).
- Answered by D-161: the bottom-bar row and the content-calendar row were rewritten.
- Browser audit (throwaway DB, iPhone SE and desktop): no horizontal overflow on the main pages; 44 px touch targets still missing on the phone forms, the calendar and the content forms.
- Browser approval flow on a phone (client, demo DB): open post, Approve, confirm; the decision is recorded. The media is only a link, not readable art on the page.

## Billing (P4, not MVP)

See [saas-billing](../modules/saas-billing.md) acceptance criteria.

## Open decisions

- SocialMind simplification decided 2026-12-15: D-52 MVP scope, D-53 to D-80 ([plan](simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
