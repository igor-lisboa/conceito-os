---
id: ntf
status: partially-implemented
phase: MVP (basic) / P3 (digests and intelligence alerts)
version: 1.17
updated: 2026-12-30
---

# Notifications

New in the review: consolidates notification requirements from UC-14, the MVP acceptance criteria, cross-cutting features and the Updates engine.

## Requirements

- **NTF-001** In-app notifications and email (MVP).
- **NTF-002** Each notification states origin (what happened, which client, who) and links to the item (UC-14).
- **NTF-003** Delivery MUST be idempotent: one event produces at most one notification per recipient and channel.
- **NTF-004** Notifications respect permissions: a user is never notified about a client they can't access.
- **NTF-005** Per-user preferences by type and channel; organization defaults ([AUTH-014](auth-organization.md)). PROPOSAL, built 2026-12-10 (requested by Igor Lisboa): each person chooses, per kind, whether it shows in the inbox and whether it is also emailed (page `/notifications/settings/`, both on by default). A kind hidden from the inbox is still saved, so an event is never written twice (NTF-003). Not built: organization defaults. Pending Beatriz's confirmation. *Changed 2026-12-30 (D-219): each role sees only the kinds that can reach it (`kinds_for`): late payments for the owner; briefing, strategy and visual identity answers for the owner and account managers; client people also get the switches of the chats, the strategy and the visual identity. A notification of a post that was deleted, or that the person can no longer open, stays on the list with "This post is not available." Tests: `apps/notifications/tests/test_views.py`.*
- **NTF-006** Mentions in comments notify the mentioned person only if they are an internal member who can open the piece (decided 2026-11-16, D-31). Client-role members are never notified of internal comments. A person mentioned for the first time by an edit is notified (D-30).
- **NTF-007** MVP events: task assigned, review requested, client approved/requested changes, due date approaching, publishing failed, integration expired. Built 2026-12-10: task assigned (to the responsible person only, if they can see the task's client, NTF-004); due date approaching (`task_due_soon`, PROPOSAL: the company sets the days before the due date, default 3, between 1 and 30, see [AUTH-014](auth-organization.md); sent by the command `send_due_reminders`, once per task and due date); and the review, approval, publishing and mention events. Daily run built 2026-12-16 (DLV-080, D-102): the first GET request of each day runs `send_due_reminders` once, claimed in the database (`ScheduledRun`, `apps/core/daily.py`); the command stays for manual runs. Not built: integration expired (no integrations exist yet; publishing is manual, see [TD-20](../../docs/technical-debt.md)). *Changed 2026-12-15 by D-57: events that went to the piece's responsible person now go to every assignee (NTF-013). Task reminders stay for the team agenda tasks (G-20).*
- **NTF-008** (P3) Critical intelligence alerts per event; daily/weekly digests for Updates and Trends.
- **NTF-009** Notifications to end clients only go through the apps/portal/email and never include internal data. *Note 2026-12-15 (D-60, D-63): chat notifications to client people never include internal notes, card text, art reference, moves or assignees.*
- **NTF-011** While a version needs more client approvals (PRO-022), each client person who has not approved yet is told the count so far. One message per new count, never the same count twice; the people who approved are not told. Built 2026-12-09; pending Beatriz's confirmation (D-48). *Note 2026-12-15 (D-61, G-03): manual approvals count toward the new count. With approval without login the rule is one approval, so no progress message is sent.*
- **NTF-012** (built 2026-12-21: kind `piece_assigned`, on create and when assignees change, once per post) A person added as an assignee of a post MUST be notified, once per post (D-57).
- **NTF-013** (built 2026-12-21: the assignees who can open the piece are added to every content event's recipients) Every event sent today to a piece's responsible person, and every client decision on a piece (approved, changes requested, from the portal, the link or recorded by hand), MUST notify all of the piece's assignees, as well as today's recipients. The person who caused the event is not notified, and an assignee who cannot see the client is not notified (NTF-004). (D-57: "all of them are notified"; Claude's reading, pending Beatriz's confirmation.)
- **NTF-014** (built 2026-12-21: post chat and, from DLV-045, the general chat) A new chat message MUST create an in-app notification for the other side (G-11): a message from a client person (signed in or through the link) notifies the post's assignees and the client's account managers (the general chat has no post: account managers only); a message from a team member notifies the client people with a login and access to that client. The author is never notified. People writing through the link have no account and get no notification; they see replies on the link page. A new kind `chat_message` appears on the settings page (NTF-005).
- **NTF-015** (built 2026-12-21, post chat) Chat email MUST go out at most once per chat (one post chat, or the client's general chat) per person per hour, whatever the number of messages; the in-app notification is created for each message. Email follows the person's choice (NTF-005). (G-11.)
- **NTF-016** (built 2026-12-21: the message ends with "Recorded by X, manual." or "X, via approval link."; a portal decision has no note) A decision recorded by hand or through the link uses the same notification kinds as a portal decision; the message names how it was given ("recorded by Ana, manual" or "Maria, via link"). A view of a post (POR-027) notifies nobody (PROPOSAL). The platform never sends the approval link to the client; the team copies it (G-09). (D-55, D-61, G-03.)
- **NTF-010** The emails a person receives are written in the language they chose, one of the site's languages (NFR-001). Since 2026-12-09 that is the website language: the one language control in the header sets both, and there is no second control on the account page. When nothing was chosen, emails use pt-BR. Confirmed: the pt-BR default matches the welcome and invitation emails. *Changed 2026-12-09 from a separate choice on the account page, at the product team's request. Decided 2026-12-09 (answer 1A, Igor Lisboa); pending Beatriz's confirmation.*
- **NTF-017** Every email the platform sends MUST be kept: recipient, company, kind, subject, language, text and HTML, status (sent, failed, not confirmed) and date. A failed send keeps the answer of the mail server. The email never stops the action it is about. (D-220, Igor 2026-12-30.)
- **NTF-018** A personal link (account activation, new password) MUST NOT be stored: the kept copy has a mark in its place, and the page says it is hidden. Whoever has that link can enter the account.
- **NTF-019** The platform administrator can send an email again, failed or not. Each try stays in the history with date, result, error and who asked. An email with a personal link goes out with a new link, and is refused when the account no longer needs it or has another address. The action is audited in the company (`email.resent`).
- **NTF-020** Only the platform administrator sees the emails, their HTML, history and openings, and can send again. Owners and every other role are refused on the backend. Reading an email is audited in its company (`email.viewed`, [SEC-010](../technical/security-privacy.md)). The HTML is shown locked: no scripts, forms or navigation.
- **NTF-021** Each email MUST carry an invisible 1 px image at `/mail/<email id>/v.png`. Each request for it is recorded as an opening: date, IP address, device and browser, and the other headers, without cookies, credentials or the host's internal tokens. The answer is the same for an unknown address. The page says that an opening is a sign, not a proof: mail programs can block the image or load it by themselves, and an opening through a mail service (Gmail, Yahoo) shows the address of that service.
- **NTF-022** At most 200 openings are kept per email (PROPOSAL). Anonymizing a person empties their emails and openings and stops new ones; a person's data export lists both.

## Data

`emails`, `email_attempts`, `email_opens` (NTF-017 to NTF-022), `notifications`, notification preferences (PROPOSAL: `notification_preferences`). Chat email throttling (NTF-015) needs the time of the last chat email per person and chat (to be set when built).

## Acceptance criteria

- [x] Notifications work and don't duplicate events (retry of the same event = no new notification). *Evidence 2026-12-29: `test_adapters.py`, `test_task_and_email_settings.py`.*
- [x] A user without access to client X receives no notification about client X. *Evidence 2026-12-29: `test_adapters.py`, `test_assignee_notifications.py`, `test_task_and_email_settings.py`.*
- [x] Every assignee of a post gets the post's notifications (NTF-012, NTF-013). *Evidence 2026-12-29: `test_assignee_notifications.py`, `test_chat_notifications.py`.*
- [x] Ten client messages in one post chat within an hour send one email per recipient and ten in-app notifications (NTF-014, NTF-015). *Evidence 2026-12-29: `test_chat_notifications.py`.*

## Open decisions

- SocialMind simplification decided 2026-12-15: D-55, D-57, D-61, D-63 (G-03, G-09, G-11, G-20) ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.

## Evidence

- Recipients and idempotency: `apps/notifications/tests/test_adapters.py`
- Task assigned, due soon, and per-person inbox and email choices (NTF-005, NTF-007): `apps/notifications/tests/test_task_and_email_settings.py`
- Inbox, open and mark-read: `apps/notifications/tests/test_views.py`
- Which content events notify: `apps/production/tests/application/test_notifications_events.py`
- General chat notifications (NTF-014, NTF-015; DLV-045): `apps/portal/tests/test_general_chat.py` (notification tests)
- How a decision was given (NTF-016): `apps/notifications/tests/test_decision_notifications.py`
- Assignees on events and when added (NTF-012, NTF-013): `apps/notifications/tests/test_assignee_notifications.py`
- Post-chat notifications and the hourly chat email limit (NTF-014, NTF-015): `apps/notifications/tests/test_chat_notifications.py`
- Email language per person (NTF-010): `apps/notifications/tests/test_email_language.py`, `apps/accounts/tests/test_website_language.py`
- Emails kept, sent again and opened (NTF-017 to NTF-022): `apps/emails/tests/test_emails.py`

The due-date reminders run on the first page load of the day (D-102; `apps/core/tests/test_daily_jobs.py`). Not built yet: integration expired (NTF-007, see above), organization-wide notification defaults (NTF-005), digests and intelligence alerts (NTF-008). See docs/technical-debt.md (TD-10, TD-27).
