---
id: acc
status: draft
phase: MVP
version: 1.4
updated: 2026-12-15
---

# MVP acceptance criteria

Tick `[x]` only with evidence (test/PR) recorded in the corresponding module.

| Criterion | Owner spec |
| --- | --- |
| [ ] Admin creates organization, user and client; isolation between organizations proven | [AUTH](../modules/auth-organization.md), [SEC](../technical/security-privacy.md) |
| [ ] Briefing creates a structured record with files and history | [CLI](../modules/clients-briefing.md) |
| [x] Calendar creates and filters content by client, channel, state and date (evidence: `apps/production/tests/test_planning_filters.py`, `test_planned_date.py`) | [CAL](../modules/calendar-seasonal.md) |
| [ ] Kanban changes state with permission checks and an audit trail | [PRO](../modules/production-approval.md) |
| [ ] Content has briefing, artwork/file, script, caption, CTA and versions | [PRO](../modules/production-approval.md) |
| [ ] Client sees only their pieces, approves or requests changes, and comments | [POR](../modules/client-portal.md) |
| [ ] Notifications work and don't duplicate events | [NTF](../modules/notifications.md) |
| [ ] Report identifies source, dates and missing metrics; no fictitious numbers shown as real | [MET](../modules/metrics-reports.md) |
| [ ] Private upload and short-lived URLs respect permissions | [CLI](../modules/clients-briefing.md), [SEC](../technical/security-privacy.md) |
| [ ] Critical flows have tests, error handling and verified backup/restore | [ARC](../technical/architecture.md) |

## SocialMind simplification scope (decided 2026-12-15, D-52)

Added 2026-12-15 by D-52 (answer 1C by Igor Lisboa): this scope ships before go-live. Pending Beatriz's confirmation. Nothing below is built.

| Criterion | Owner spec |
| --- | --- |
| [ ] A new organization's board has the 12 standard columns; the owner renames, reorders, adds and removes work columns and restores the standard; removed columns' cards show in Unset; Publicado is locked (D-54) | [PRO](../modules/production-approval.md), [DAT](../technical/data-model.md) |
| [ ] Every drag is logged (who, when, from, to, note); a manual move into Ajuste or Aprovado needs a reason; a creative's drop outside the work columns is refused by the server (D-55, G-04) | [PRO](../modules/production-approval.md), [PRM](../product/01-roles-permissions.md) |
| [ ] A failed publication shows in Ajuste with "Publishing failed" and its reason, keeps its approval, notifies, and never shows as published (D-85) | [PRO](../modules/production-approval.md), [states](../technical/states-events.md) |
| [ ] A post needs a date, at least one network, one format and at least one assignee, and is edited in the four-tab modal; the client never receives card text, art reference, internal notes, moves or assignees (D-56 to D-60) | [PRO](../modules/production-approval.md) |
| [ ] Approval by login applies the client's rule and the card shows "X of N approved", who approved, who asked for changes and who saw it (D-55, D-61) | [PRO](../modules/production-approval.md), [POR](../modules/client-portal.md) |
| [ ] Approval by link (no login) approves with one decision and records typed name, time, IP, device, link and version; an expired or revoked link shows the "no longer valid" page; the link reaches one client only (D-61, D-62, G-08 to G-10) | [POR](../modules/client-portal.md), [SEC](../technical/security-privacy.md) |
| [ ] The post chat and the client's general chat are shared by the client and the team members who see that client; internal notes never reach the client; chats refresh every `REALTIME_POLL_SECONDS` (D-63, D-64) | [POR](../modules/client-portal.md), [ARC](../technical/architecture.md) |
| [ ] Finance (entries, recurring entries, categories, cash flow, annual view, opening balance) shows Realized and Forecast and is reachable by the owner only; the client's fee creates its recurring income (D-38, D-67 to D-71) | [FIN](../modules/agency-finance.md), [CLI](../modules/clients-briefing.md) |
| [ ] The team agenda has people × days and month views, six tagged colours with labels, person and client filters, and a one-click done tick; the content calendar shows no tasks (D-72, D-73) | [CAL](../modules/calendar-seasonal.md), [DSG](../ux/design-system.md) |
| [ ] The content calendar has month, week (Sunday to Saturday) and five-day views, the client filter and "More filters", stage colours with a legend, "+N more" and the day pop-up (D-73) | [CAL](../modules/calendar-seasonal.md) |
| [ ] Onboarding starts when a client is created; the owner starts offboarding; steps in four areas are ticked by the owner or the client's account managers, with who, when, note and progress (D-75, G-23) | [ONB](../modules/proposals-contracts-onboarding.md) |
| [ ] Each client has a Brand X-ray (five cards and an action plan) seen only by team members with access; the old briefing text is carried over (D-78, G-27) | [CLI](../modules/clients-briefing.md) |
| [ ] The boosts ledger filters by month and client, computes new results and cost per result (`N/D` when not computable) and a totals row; only the owner and the client's account managers reach it (D-79, G-25) | [BST](../modules/paid-boosts.md) |
| [ ] The CRM board has six columns with counts, free drag with a move log, opt-out still blocks contact, and Contrato fechado offers "make a client and start onboarding" (D-74) | [CRM](../modules/crm-prospecting.md) |
| [ ] Every new account gets an activation email to set its own password (7 days, once); nobody sets a password for anyone; no social network or tool password is stored anywhere (D-80, G-26) | [AUTH](../modules/auth-organization.md), [SEC](../technical/security-privacy.md) |
| [ ] The WhatsApp support button shows bottom right for team users only, from `SUPPORT_WHATSAPP_NUMBER`, hidden when empty and in the portal (D-66, G-14) | [NAV](../ux/navigation-responsive.md) |
| [ ] People profiles (job title, birthday day and month, phone, responsibilities, notes) are edited by the person and the owner; client people never see team phones or birthdays; the team page shows the role legend (D-76, D-77, G-24) | [AUTH](../modules/auth-organization.md), [PRM](../product/01-roles-permissions.md) |
| [ ] Each person may set their own time zone; times show in the viewer's zone (named when it differs), date-only rules follow the company's; the list is the full IANA list (D-89) | [AUTH](../modules/auth-organization.md) |
| [ ] On a person's birthday they see the celebration (static with reduce motion, "Stop for today"), and allowed viewers see a 🎂 after their name (D-87) | [AUTH](../modules/auth-organization.md) |
| [ ] The dashboard shows the greeting and date, five counters, today's posts with a quick preview, my agenda tasks today with the overdue count and today's birthdays, all within the client wall (D-65, G-13) | [SCR](../ux/screens.md) |
| [ ] The sidebar is one flat list in the G-01 order with the current look; the phone bottom bar is Home, Clients, Calendar, Agenda, More (D-53, G-01) | [NAV](../ux/navigation-responsive.md) |
| [ ] Every new screen has empty, loading, success, recoverable-error and forbidden states (SCR-001) | [SCR](../ux/screens.md) |

## Responsive screens

- [ ] Login and dashboard work on desktop and mobile without unnecessary horizontal scrolling.
- [ ] Desktop Kanban with columns; mobile lists filterable by stage, no horizontal dragging.
- [ ] A client approves/requests a revision on mobile in a few steps, with readable art/video and caption.
- [ ] Calendar: month/week on desktop; daily agenda and compact filters on mobile.
- [ ] A user without permission gets access denied even calling the API directly.
- [ ] Navigation keeps the client context and allows going back.
- [ ] Forms, uploads, alerts and confirmations work by touch and keyboard.
- [ ] An integration error doesn't delete content being edited nor shows as a completed publication.

## Billing (P4, not MVP)

See [saas-billing](../modules/saas-billing.md) acceptance criteria.

## Open decisions

- SocialMind simplification decided 2026-12-15: D-52 MVP scope, D-53 to D-80 ([plan](simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
