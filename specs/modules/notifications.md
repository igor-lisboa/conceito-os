---
id: ntf
status: partially-implemented
phase: MVP (basic) / P3 (digests and intelligence alerts)
version: 1.8
updated: 2026-12-10
---

# Notifications

New in the review: consolidates notification requirements from UC-14, the MVP acceptance criteria, cross-cutting features and the Updates engine.

## Requirements

- **NTF-001** In-app notifications and email (MVP).
- **NTF-002** Each notification states origin (what happened, which client, who) and links to the item (UC-14).
- **NTF-003** Delivery MUST be idempotent: one event produces at most one notification per recipient and channel.
- **NTF-004** Notifications respect permissions: a user is never notified about a client they can't access.
- **NTF-005** Per-user preferences by type and channel; organization defaults ([AUTH-014](auth-organization.md)). PROPOSAL, built 2026-12-10 (requested by Igor Lisboa): each person chooses, per kind, whether it shows in the inbox and whether it is also emailed (page `/notifications/settings/`, both on by default). A kind hidden from the inbox is still saved, so an event is never written twice (NTF-003). Not built: organization defaults. Pending Beatriz's confirmation.
- **NTF-006** Mentions in comments notify the mentioned person only if they are an internal member who can open the piece (decided 2026-11-16, D-31). Client-role members are never notified of internal comments. A person mentioned for the first time by an edit is notified (D-30).
- **NTF-007** MVP events: task assigned, review requested, client approved/requested changes, due date approaching, publishing failed, integration expired. Built 2026-12-10: task assigned (to the responsible person only, if they can see the task's client, NTF-004); due date approaching (`task_due_soon`, PROPOSAL: the company sets the days before the due date, default 3, between 1 and 30, see [AUTH-014](auth-organization.md); sent by the command `send_due_reminders`, once per task and due date); and the review, approval, publishing and mention events. Not built: the daily run of that command (the scheduling choice is open) and integration expired (no integrations exist yet; publishing is manual, see [TD-20](../../docs/technical-debt.md)).
- **NTF-008** (P3) Critical intelligence alerts per event; daily/weekly digests for Updates and Trends.
- **NTF-009** Notifications to end clients only go through the apps/portal/email and never include internal data.
- **NTF-011** While a version needs more client approvals (PRO-022), each client person who has not approved yet is told the count so far. One message per new count, never the same count twice; the people who approved are not told. Built 2026-12-09; pending Beatriz's confirmation (D-48).
- **NTF-010** The emails a person receives are written in the language they chose, English or pt-BR. Since 2026-12-09 that is the website language: the one language control in the header sets both, and there is no second control on the account page. When nothing was chosen, emails use pt-BR. Confirmed: the pt-BR default matches the welcome and invitation emails. *Changed 2026-12-09 from a separate choice on the account page, at the product team's request. Decided 2026-12-09 (answer 1A, Igor Lisboa); pending Beatriz's confirmation.*

## Data

`notifications`, notification preferences (PROPOSAL: `notification_preferences`).

## Acceptance criteria

- [ ] Notifications work and don't duplicate events (retry of the same event = no new notification).
- [ ] A user without access to client X receives no notification about client X.

## Evidence

- Recipients and idempotency: `apps/notifications/tests/test_adapters.py`
- Task assigned, due soon, and per-person inbox and email choices (NTF-005, NTF-007): `apps/notifications/tests/test_task_and_email_settings.py`
- Inbox, open and mark-read: `apps/notifications/tests/test_views.py`
- Which content events notify: `apps/production/tests/application/test_notifications_events.py`
- Email language per person (NTF-010): `apps/notifications/tests/test_email_language.py`, `apps/accounts/tests/test_website_language.py`

Not built yet: the daily run of the due-date reminders and integration expired (NTF-007, see above), organization-wide notification defaults (NTF-005), digests and intelligence alerts (NTF-008). See docs/technical-debt.md (TD-10, TD-27).
