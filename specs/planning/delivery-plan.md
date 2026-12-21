---
id: dlv
status: draft
phase: all
version: 1.38
updated: 2026-12-21
---

# Delivery plan: every item, in order

This is the checklist for delivering the whole project, from today to Phase 4. Work top to bottom. Each item is small enough to build, test and tick on its own. The order follows dependencies: an item only needs the items above it.

It covers:

- the SocialMind simplification decided on 2026-12-15 ([plan](simplification-socialmind.md), D-52 to D-89 and D-41, Claude's calls G-01 to G-41)
- the open technical debt ([docs/technical-debt.md](../../docs/technical-debt.md))
- the later phases of the [roadmap](roadmap.md)

## How to use it

- **Tick only with evidence.** Tick `[x]` only when the item's "Done when" is true and the evidence (commit, and a passing test that cites the requirement IDs) is recorded in the module spec's Evidence section, as in [PROCESS.md](../PROCESS.md).
- **Specs in the same change.** Each item updates its specs in the same change and adds a line to the [CHANGELOG](../CHANGELOG.md).
- **Quality gate.** Every code item passes the quality gate (lint, tests on SQLite and PostgreSQL, migrations in sync), adds its pt-BR translations, and keeps the five screen states (empty, loading, success, recoverable error, forbidden).
- **Spec column.** It names the decisions and requirement IDs. "SM-NN" is the item's number in the earlier simplification to-do list, and "TD-NN" is a technical debt item.
- **No estimates.** This list has none. Sizes come from engineering ([engineering deliverables](engineering-deliverables.md)).

## Phase 0: confirmations (no code)

These run alongside Phase 1. Items marked *gate* block go-live.

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-001 | Beatriz confirms or steers the 2026-12-15 answers and Claude's calls G-01 to G-41 (she does it herself; nothing needed from Claude, answer 10) | [plan](simplification-socialmind.md) §3–4 | Each D-52 to D-89 row says "confirmed" or is changed |  *Done 2026-12-16: Beatriz confirmed every 2026-12-15 answer as recorded (D-52 to D-89, G-01 to G-41).*
| [x] | DLV-002 | ~~Beatriz sends the full onboarding and offboarding steps~~ Decided 2026-12-15: the current lists are the standard (D-81); a default step can be hidden per client (D-82) | D-75, D-81, D-82, G-23 | Default steps listed in [ONB](../modules/proposals-contracts-onboarding.md) (ONB-013) |
| [x] | DLV-003 | Boost metric, status, phase and result lists: from SocialMind screenshots, 2026-12-15 (D-83) | D-79, D-83 | Lists in [BST](../modules/paid-boosts.md) BST-008, PROPOSAL removed |
| [x] | DLV-004 | Designer approves or changes the stage and tag colours decided by D-84: one shared work colour, Publicado dark blue `#2b5bb5`, and the dark-theme values Claude derived | [DSG](../ux/design-system.md), D-84, G-32 | Colours marked confirmed |  *Done 2026-12-16: Beatriz answered for the designer (D-90, 1A, 2A, 3A). Built in `app.css` and `planning.py`; CAL-012 test updated for the shared work colour.*
| [x] | DLV-005 | Older pending answers closed 2026-12-15 (answers 7A, 8A, 9A) | D-41 | D-41 moved to Decided |
| [x] | DLV-006 | *Gate.* Lawyer confirms the legal bases Igor chose (D-86), including the new data: IP and device on link decisions, phone and birthday (optional), personal time zone | D-45, D-17, D-86, G-28, [data types](../../docs/data-types.md) | Bases marked confirmed |  *Done 2026-12-16 by Beatriz's decision (D-91: 1B, 2C, 3A, 4A). **Caveat:** the lawyer review was waived by Beatriz, so no lawyer has confirmed these bases. Go-live still needs the data-protection decision in DLV-095.*
| [ ] | DLV-007 | *Gate.* Provider accounts: production PostgreSQL (Igor handles it, D-88); Resend account with a verified Conceito domain (D-88) | TD-13, TD-45, D-88 | Accounts exist, credentials only in hosting settings |  *Partly 2026-12-16 (D-92, D-94): sending name "Conceito OS" for now; Igor runs the database. Still open: the real sending domain, and the Resend and database accounts.*  *Decided 2026-12-16: D-97 (sending domain Conceito owns; Igor to supply it).*

## Phase 1: MVP

### 1.1 Shared pieces and people

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-010 | Shared layout patterns (done 2026-12-16, acceptance met; applying the parts to further screens is follow-up):<br>- counters on lists and columns<br>- friendly empty states<br>- "Clear filters" only when filtered<br>- chips and avatar picker<br>- input masks (phone, CNPJ, CEP, R$)<br>- caption character counter | SM-01, plan §2, [SCR](../ux/screens.md) | Reusable template parts exist and are used on at least one screen each; existing screens unchanged in behaviour |
| [x] | DLV-011 | Account activation:<br>- no one sets another person's password<br>- every new account gets an activation email (link valid 7 days)<br>- "Waiting for activation" with Resend<br>- welcome email sent after activation<br>- `create_initial_admin` sends activation instead of setting a password | D-80, G-26, [AUTH](../modules/auth-organization.md), AUTH-005, AUTH-011, AUTH-032 to AUTH-036, SEC-023 | Tests: invited team member, client person and company owner each activate by link; expired link; resend; no code path sets a password for someone else |  *Done 2026-12-15, evidence in [AUTH](../modules/auth-organization.md) Evidence.*
| [x] | DLV-012 | People profile:<br>- team members: job title, birthday (day and month), phone, responsibilities, notes<br>- client people: job title, birthday, phone, notes<br>- phone and birthday optional (D-86)<br>- who sees and edits per G-24 | D-76, G-24, AUTH, [PRM](../product/01-roles-permissions.md), AUTH-037 to AUTH-040, SEC-024 | Tests for edit and visibility rules; client people never see team phones or birthdays |  *Done 2026-12-15, evidence in [AUTH](../modules/auth-organization.md) Evidence; checked in a real browser on PostgreSQL.*
| [x] | DLV-013 | Access screen with a one-line legend per role | D-77, AUTH, AUTH-041, PRM-011 | Legend shown; roles unchanged |  *Done 2026-12-15: legend on the team page, PRM-011.*
| [x] | DLV-014 | Flat sidebar of built items (done 2026-12-16; Content left out of the list per NAV-021, Beatriz to confirm):<br>- our current sidebar style<br>- person menu with settings, audit, companies, account<br>- phone bottom bar: Home, Clients, Calendar, Agenda, More | D-53, G-01, [NAV](../ux/navigation-responsive.md), SM-02, NAV-021 to NAV-024 | Items show only when built and allowed; page tests per role |
| [x] | DLV-015 | WhatsApp support button:<br>- `SUPPORT_WHATSAPP_NUMBER`<br>- opens `wa.me` in a new tab<br>- team users only<br>- hidden when the variable is empty<br>- initial value Igor's number, set in the local `.env` and the hosting settings, not in the code | D-66, G-14, SM-14, AUTH-042, NAV-025, ARC-020 | Tests: shown to team, hidden for clients and when empty, link has `target="_blank" rel="noopener"` |  *Done 2026-12-15, evidence in [AUTH](../modules/auth-organization.md) Evidence.*
| [x] | DLV-016 | Time zones:<br>- full IANA list with offset and city, Brazil first, searchable, for the company and the person<br>- optional personal time zone on the account page, browser zone suggested<br>- times shown in the viewer's zone, named when it differs from the company's<br>- date-only rules stay in the company's zone | D-89, G-40, G-41, AUTH-045 to AUTH-047, DAT-008, CAL-011, NFR-003 | Tests: list validated on the backend; a user in another zone sees their times; overdue and reminders unchanged |  *Done 2026-12-15, evidence in [AUTH](../modules/auth-organization.md) Evidence; checked in a real browser on PostgreSQL.*
| [x] | DLV-017 | Birthday celebration:<br>- fireworks and "Happy birthday" on each page load that day, under 3 seconds, never blocking<br>- "Stop for today"<br>- static banner with reduce motion<br>- 🎂 after the name for people allowed to see the birthday | D-87, G-39, AUTH-043, AUTH-044 | Tests: shown only on the person's birthday in their zone; 🎂 hidden from client people for team members; reduce-motion banner |  *Partly built 2026-12-15: celebration, banner, 🎂 on the team list, tasks list and board. Done 2026-12-18 (G-93): 🎂 in chat for team viewers only (`test_approvals_page.py`, BirthdayInChatTests).*

### 1.2 Clients and brand X-ray

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-020 | Client list in SocialMind style:<br>- counters: total, active, inactive<br>- one search box: client, contact, niche<br>- All, Active and Inactive chips<br>- cards with logo, contact, niche and network icons | D-67, [CLI](../modules/clients-briefing.md), SM-15, CLI-009, CLI-013 | List, search and filter tests; client wall test still passes |  *Partly done 2026-12-15: list, counters, search, chips, cards, general fields. Still to do: network icons on the cards (needs DLV-021 social networks tab).*  *Decided 2026-12-16: D-103 (text chips until icons are drawn).* *Done 2026-12-21 (auto mode): the network chips on the cards are built per D-103 (text chips until the icons are drawn); test `test_the_card_shows_enabled_networks_only` in `apps/clients/tests/test_client_record_tabs.py`.*
| [x] | DLV-021 | Client record in three tabs:<br>- General: company data<br>- Social networks: handles, no passwords<br>- Administrative: owner only | D-67, G-15, CLI, CLI-014 to CLI-017 | Tests: each tab saves on its own; Administrative tab forbidden to non-owners on the backend |  *Done 2026-12-16, evidence in [CLI](../modules/clients-briefing.md) Evidence. Interim: approval rule stays on General until DLV-022.*
| [x] | DLV-022 | Client approval settings (own "Approval" section; owner and account managers, G-30):<br>- approval required<br>- "Allow approval without login", which locks the rule to one approval<br>- "Approval link expires", with days (default 30, from 1 to 365) | D-61, D-62, G-09, CLI, [POR](../modules/client-portal.md), CLI-018, POR-015, POR-020 | Tests for the lock and the validation |  *Done 2026-12-16: tests in [CLI](../modules/clients-briefing.md) Evidence (`test_client_approval_section.py`).*
| [x] | DLV-023 | Brand X-ray page per client:<br>- four cards plus tone of voice<br>- action plan: To do → In progress → Done<br>- briefing data moved into it by migration | D-78, G-27, CLI, SM-23, CLI-020 to CLI-024 | Migration test maps every briefing field; edits audited; client people forbidden |  *Done 2026-12-16: migration test maps every briefing field, edits audited, client people 403 (`test_brand_xray.py`).*

### 1.3 Production board and post

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-030 | Board columns with kinds:<br>- the 12 standard columns created for every organization<br>- existing pieces mapped to a column from their state | D-54, G-02, [PRO](../modules/production-approval.md), [EVT](../technical/states-events.md), [DAT](../technical/data-model.md), SM-03, PRO-026, PRO-027, EVT-005 | Migration test: every existing piece lands in the right column; technical states unchanged |  *Data layer built 2026-12-16 (D-112, D-113): columns, kinds, mapping, migration tested. Ticked 2026-12-18: the board screen shows the columns (DLV-034), with the migration test in `test_board_columns.py`.*
| [x] | DLV-031 | Column settings (owner):<br>- reorder, rename, add (work) and remove (work)<br>- "Restore standard columns"<br>- "Unset" column while it holds cards<br>- Publicado locked | D-54, G-02, PRM, PRO-028 to PRO-031 | Tests: rule columns cannot be removed; Publicado cannot change; removed column → Unset with history; restore brings the default back<br>*Done 2026-12-16 (D-117): settings and rules built and tested; the board screen shows the columns with DLV-034.* |
| [x] | DLV-032 | Post data changes, migrated:<br>- several networks (5 networks)<br>- the nine formats<br>- several assignees<br>- card text and art reference<br>- planned date required | D-56, D-57, D-58, D-59, G-06, SM-05, SM-06, SM-07, PRO-015, PRO-046 to PRO-049 | Migration tests for networks, formats (G-06 map) and owner → assignees; validation tests<br>*Done 2026-12-17: creation rules, migration and client wall tested (`test_post_data.py`); evidence in [PRO](../modules/production-approval.md) Evidence. Editing these fields after creation is part of DLV-033. Calls G-45 to G-49 in PRO Open decisions, pending Beatriz's confirmation.* |
| [ ] | DLV-033 | Post modal with four tabs:<br>- Information<br>- Media links<br>- Status with internal notes and move history<br>- Feedbacks<br>Full-screen page on phones. Client visibility per D-60. | D-59, D-60, G-07, SM-08, PRO-050 to PRO-053, POR-012 | Page tests; portal shows none of the hidden fields<br>*Built 2026-12-17 (auto mode, calls G-50 to G-55 in PRO Open decisions): four-tab page with its tests and portal check (`test_post_edit.py`, evidence in [PRO](../modules/production-approval.md)). Not ticked: the Status column chips (DLV-034), the Feedbacks chat (DLV-044) and the phone layout not checked in a browser.* |<br>*Checked 2026-12-21: the author's edit and delete of a chat message is on the Feedbacks tab too (`test_post_edit.py`). Still not ticked: the phone layout is not checked in a browser.*
| [x] | DLV-034 | Free drag with move log:<br>- who, when, from, to, note<br>- reason required for Ajuste and Aprovado<br>- only owner and account manager may drop into Aprovação (creatives may move a card from Ajuste back to work, G-33)<br>- Programado asks for the date; Publicado asks for the link<br>- a failed publication goes to Ajuste with "Publishing failed" and keeps its approval (D-85, G-38) | D-55, D-85, G-04, G-05, G-38, SM-04, PRO-034 to PRO-042, EVT-006, PRM-014 | Tests per move and role (backend refuses forbidden drops); log entries written<br>*Done 2026-12-17 (auto mode, calls G-56 to G-62 in PRO Open decisions): drops, rules, manual approvals, confirmation and the move log built and tested (`test_board_moves.py`, `test_board_drag.py`); the Status tab chips too. Not checked in a browser yet, and the move log is audit events (G-61).* |
| [x] | DLV-035 | Approval progress:<br>- "X of N approved", pending approvers, who asked for changes, who has seen it (first and last view)<br>- manual approval on an approver's behalf, with a reason | D-55, G-03, PRO-043 to PRO-045, POR-027 | Tests for the rules any, all and minimum N; manual approval marked and audited; views recorded once per version<br>*Done 2026-12-17 (auto mode, calls G-63 to G-66 in PRO Open decisions): team panel on the piece page, portal opens recorded, manual approval on a client person's behalf; rules tested. Not done: polling (DLV-046), the board card and the history for views, and a browser check.* |
| [x] | DLV-036 | Board finish:<br>- month folders on Programado and Publicado (G-34)<br>- filters: client, assignee, month<br>- counts per column | D-54, SM-03, PRO-032, PRO-033 | Filter and folder tests<br>*Done 2026-12-18 (auto mode, call G-67 in PRO Open decisions): `test_board_finish.py`, 11 tests; evidence in [PRO](../modules/production-approval.md) Evidence. Not checked in a browser.*
| [x] | DLV-037 | Date change reason on every change (calendar, board, form). Versions and the compare page checked on the new form. | D-58, PRO-015, PRO-016 | Tests: no date change without a reason; compare shows the new fields<br>*Done 2026-12-18 (auto mode, call G-68 in PRO Open decisions): the compare page now shows title, format and networks (`test_version_compare.py`); the reason rule was already in place and is tested (`test_planned_date.py`). The board's publishing date is a schedule, not the planned date (G-68).*

### 1.4 Client review, approval links and chat

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-040 | Approval link per client:<br>- create, copy, revoke, regenerate<br>- expiry per the client setting<br>- token looked up by hash and kept encrypted (G-29)<br>- history of past links | D-62, G-09, POR, [SEC](../technical/security-privacy.md), SM-10, POR-019, POR-020, SEC-018, EVT-007 | Tests: one active link; revoked or expired link refused; token not stored in plain text |<br>*Done 2026-12-18 (auto mode, calls G-69 to G-71 in POR Open decisions): team side of the links with the rules and tests (`apps/portal/tests/test_approval_links.py`, 19 tests). The address opens a page only after DLV-042; the access log is DLV-041.*
| [x] | DLV-041 | Link access log: time, IP, device, typed name. Friendly "link no longer valid" page. Rate limit on link pages. | D-62, G-09, SEC, POR-021, POR-022, SEC-019, SEC-021, SEC-022 | Each open is logged; tests for the invalid page and the rate limit |<br>*Done 2026-12-18 (auto mode, calls G-72 to G-75 in POR Open decisions): the link page with the friendly invalid state, the access log on the client record, and the rate limit (`apps/portal/tests/test_link_access.py`, 16 tests). The review page and the typed name are DLV-042 and DLV-043.*
| [ ] | DLV-042 | Client review page in SocialMind style, for login and link:<br>- agency brand, greeting, pending counter<br>- Waiting and Approved tabs<br>- list and calendar views, network filter<br>- big "Request adjustment" and "Approve" buttons | D-61, G-10, POR, SM-09, POR-013, POR-018, POR-023, POR-028, SEC-020 | Page tests on phone and desktop widths; a login-required link shows content only after sign-in |<br>*Built 2026-12-18 (auto mode, G-76 to G-80 in POR Open decisions): the review page with its tabs, list or calendar toggle, network filter and buttons, signed-in and by link (`test_review_page.py`). Not ticked: the tests at phone and desktop widths and the browser check are not done yet.*<br>*Greeting with the agency's name added 2026-12-21 (`apps/portal/tests/test_review_greeting.py`). Still not ticked: the phone and desktop width tests and the browser check.*
| [x] | DLV-043 | Decision through a no-login link:<br>- asks for the name<br>- records time, IP, device, link and version<br>- one approval approves | D-61, G-08, POR-015 to POR-017 | Tests for the evidence fields and the one-approval rule |<br>*Done 2026-12-18 (auto mode, calls G-76 to G-81 in POR Open decisions): the link decision records the typed name, time, IP, device, link and version, and one link approval approves the post (`apps/portal/tests/test_review_page.py`, 20 tests shared with DLV-042). Not checked in a browser.*
| [ ] | DLV-044 | Chat per post (Feedbacks tab and portal):<br>- client and team both write<br>- author edits or deletes their own messages<br>- "Request adjustment" posts its message here<br>- replaces the old client-only comments view | D-63, G-11, POR, PRO, POR-014, POR-024, POR-025 | Tests: both sides see the thread; internal notes never in the portal; client wall |<br>*Built 2026-12-18 (auto mode, calls G-82 to G-87 in POR Open decisions): one chat per post on the team's Feedbacks tab, the portal post and the review card, through the link too (with the typed name); a request for changes posts its message; internal notes stay apart (`apps/portal/tests/test_post_chat.py`, 20 tests). Not ticked: edit and delete of one's own messages are not built, and the storage differs from the data model (G-82, open).*<br>*Edit and delete of one's own message built 2026-12-21 for signed-in authors (portal post chat, general chat both sides; `apps/portal/tests/test_chat_edit_delete.py`). Not ticked: a link visitor's message cannot be edited or deleted yet (no account).*
| [x] | DLV-045 | General chat per client (team and client people, and link users of that client) | D-63, G-11, POR-024 | Tests as DLV-044 |<br>*Built 2026-12-21 (auto mode, Claude's call G-88 pending Beatriz): one general chat per client in its own `chat_messages` table; team page `/clients/<id>/chat/`; client people on the review page (signed in and through the link); tests `apps/portal/tests/test_general_chat.py`.*
| [x] | DLV-046 | Refresh by polling every `REALTIME_POLL_SECONDS` (default 5) for chats and approval progress | D-64, G-12, [ARC](../technical/architecture.md), POR-026, ARC-017 to ARC-019 | New messages appear without reload; setting read from the environment |<br>*Built 2026-12-18 (auto mode, G-85 in POR Open decisions) for the chat fragments only, read from `REALTIME_POLL_SECONDS` (tests in `test_post_chat.py`). Not ticked: the approval progress is not polled yet.* *Team side built 2026-12-21: the piece page's approval progress polls (`test_approval_progress_poll.py`). Portal side built 2026-12-21: the client's approval progress on the portal post polls (`apps/portal/tests/test_approval_progress_poll.py`). Ticked: chats and approval progress, team and portal, now poll.*
| [x] | DLV-047 | Chat and approval notifications:<br>- in the app<br>- email at most once per chat per person per hour<br>- recipients per G-11 | G-11, [NTF](../modules/notifications.md), SM-11, NTF-012 to NTF-016 | No duplicate notifications; tests for the hourly email limit |<br>*Built 2026-12-21 (auto mode): post-chat notifications and the hourly chat email limit (NTF-014, NTF-015; `apps/notifications/tests/test_chat_notifications.py`). Also built 2026-12-21: NTF-012, NTF-013 (assignees) and NTF-016 (how a decision was given). Not ticked: the general client chat's notifications (DLV-045) are not built.*<br>*Ticked 2026-12-21: NTF-012 to NTF-016 and the general chat notifications are built (tests in `apps/notifications/tests/`, `apps/portal/tests/test_general_chat.py`).*
| [x] | DLV-048 | Team approvals screen:<br>- links panel per client<br>- filters: client, month, status<br>- grid and list views<br>- the client's adjustment comment on the card | SM-12, PRO, SCR, PRO-054, PRO-055 | Page and filter tests |<br>*Done 2026-12-18 (auto mode, calls G-88 to G-94 in PRO Open decisions): the screen at `/approvals` with the three columns or the list, the client, month and status filters, the adjustment message and the links panel (`apps/production/tests/test_approvals_page.py`, 11 tests, shared with DLV-017). Not checked in a browser.*

### 1.5 Agenda, calendar and dashboard

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-050 | Team agenda (Pauta):<br>- six fixed tags, notes, done tick<br>- views: people × days and month<br>- filters: person and client<br>- existing tasks kept | D-72, G-20, [CAL](../modules/calendar-seasonal.md), SM-17, CAL-021 to CAL-030 | Tests for views, filters, reminders (NTF-007) still sent *Done 2026-12-21 (auto mode, calls G-105 to G-110 in CAL Open decisions): six tags, notes, the done tick, "By person" and "Month" views, person and client filters, "No date" section (`apps/tasks/tests/test_agenda.py`). Not checked in a browser at phone width.* |
| [x] | DLV-051 | Content calendar simplified:<br>- month grid with stage colours and legend<br>- "+N more" and the day pop-up with a quick preview<br>- tasks removed (CAL-012 reversed)<br>- client filter, plus "More filters" | D-73, G-21, SM-18, CAL-014 to CAL-016, CAL-019, CAL-020 | Tests: tasks no longer listed; pop-up lists the day's posts <br>*Done 2026-12-21 (auto mode, calls G-95 to G-99 in CAL Open decisions): tasks removed from the calendar, the state filter removed, "+N more" and the day pop-up with a read-only preview, filters under "More filters" (`test_calendar_views.py`, `test_calendar_tasks.py`).* |
| [x] | DLV-052 | Week view (Sunday to Saturday) and five-day view (2 before, today, 2 after); the phone keeps the daily agenda | D-73, CAL-017, CAL-018 | View tests, including the month boundary and the time zone <br>*Done 2026-12-21 (auto mode, G-96 to G-99 in CAL Open decisions): week Sunday to Saturday and five-day views with previous, next and Today, in the company's time zone (`test_calendar_views.py`). Not checked in a browser at phone width.* |
| [x] | DLV-053 | Today-first dashboard:<br>- greeting, five counters<br>- today's posts with quick preview<br>- my tasks today, with the overdue count<br>- today's birthdays<br>- old blocks removed | D-65, G-13, SCR-040, SM-13, SCR-040, SCR-043 | Tests: counts respect the client wall; no N/D blocks remain <br>*Done 2026-12-21 (auto mode, G-100 to G-104 in screens SCR-040): the five counters, today's posts with the preview, my tasks today with the overdue count, today's birthdays; old blocks removed (`apps/core/tests/test_dashboard_today.py`). Not checked in a browser yet.* |

### 1.6 CRM and onboarding

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [ ] | DLV-060 | CRM board with six columns (stages migrated per G-22), free drag with a move log, counts, "No prospects". Build the opt-out flag on the lead too (CRM-007; not in the code yet) | D-74, G-22, [CRM](../modules/crm-prospecting.md), SM-19, CRM-001, CRM-007, CRM-014 to CRM-017 | Migration test; drag and log tests; opt-out still blocks contact |<br>*Built 2026-12-21 (auto mode): six columns with counts and "No prospects", drag and keyboard move with the log, the permission on every move, the stage migration (G-22), the opt-out flag and badge. Not ticked: the opt-out does not block contact yet, because interactions (CRM-006) are not built; and the drag is not tried in a browser.*
| [x] | DLV-061 | *Built 2026-12-21: `apps/crm/conversion.py`, 16 tests in `apps/crm/tests/test_lead_conversion.py`.* "Contrato fechado" offers "make a client and start onboarding" | D-74, CRM, ONB, CRM-008, ONB-008 | Test: client created from the lead, onboarding checklist started, lead linked |
| [x] | DLV-062 | *Built 2026-12-21: `apps/onboarding`, 35 tests.* Onboarding and offboarding:<br>- client selector with an Onboarding/Offboarding toggle<br>- four areas with default steps<br>- custom steps added inline<br>- a default step can be hidden per client, audited and undoable (D-82)<br>- a note per step<br>- progress %<br>- who ticked and when | D-75, D-81, D-82, G-23, [ONB](../modules/proposals-contracts-onboarding.md), SM-20, ONB-011 to ONB-017 | Tests: started on client creation; counters correct (no off-by-one); permissions |

### 1.7 Finance and boosts (owner only)

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [x] | DLV-070 | *Built 2026-12-21: `apps/finance`, 20 tests in `apps/finance/tests/test_categories.py`; the owner-only page and the archive rule.* Finance categories:<br>- default list split by type<br>- the owner adds, renames and archives | D-70, G-18, [FIN](../modules/agency-finance.md), SM-16, FIN-019 | Tests: an income category cannot be used on an expense; a category in use can't be deleted |
| [x] | DLV-071 | *Built 2026-12-21: `apps/finance` entries, money rules and overdue; 34 tests in `apps/finance/tests/test_entries.py`. The opening balance is not in the Entries tab yet (DLV-074).* Entries:<br>- the form and the table<br>- status pending or paid, changed in the row<br>- overdue computed<br>- R$ with a comma | D-68, G-17, FIN, FIN-010 to FIN-013, FIN-024, FIN-027, FIN-028 | Tests: owner only (backend); overdue computed by date in the organization's time zone |
| [x] | DLV-072 | *Built 2026-12-21: `apps/finance/recurring.py`, 19 tests in `apps/finance/tests/test_recurring.py`.* Recurring entries: day of the month and frequency create the next 12 months; edit one entry or future ones | D-68, FIN, FIN-014, FIN-015 | Tests for the generated dates (short months included) |
| [ ] | DLV-073 | Client fee becomes recurring income ("Receita recorrente"):<br>- fee changes from a chosen month<br>- client set inactive: the owner is asked about future entries<br>- paid entries never change | D-67, G-16, FIN, CLI, FIN-016 to FIN-018, CLI-019 | Tests per G-16 |
| [ ] | DLV-074 | Cash flow tab:<br>- opening balance carried over (typed for the first month or to correct)<br>- income, expenses, profit and closing balance as Realized and Forecast<br>- totals by category | D-69, D-71, G-19, FIN, FIN-020 to FIN-023, FIN-025 | Tests: totals checked against hand-calculated cases; overrides audited |
| [ ] | DLV-075 | Annual view tab: bar chart per month, year totals, 12-month table | D-68, FIN, FIN-026 | Tests for the totals; chart has a text table alternative |
| [ ] | DLV-076 | Paid boosts ledger:<br>- filters: month, client<br>- new results and cost per result computed (N/D rule)<br>- totals row<br>- option lists of D-83 (metric, status, phase, result), new boosts start in Analysis | D-79, D-83, G-25, G-37, [BST](../modules/paid-boosts.md), SM-24, BST-001 to BST-012 | Tests for the formulas, N/D and permissions |

### 1.8 Finish Phase 1

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [ ] | DLV-080 | Daily run of the due-date reminders (`send_due_reminders`); choose the scheduler (the choice is open in NTF-007) | NTF-007 | Runs daily in production; run logged<br>*Decided 2026-12-16: D-102 (first page load of the day runs it; built).* |
| [x] | DLV-081 | pt-BR translations complete for every new screen, email and message | i18n rule | Translation check passes, no missing entries <br>*Done 2026-12-21: `scripts/add_translations.py` reports every template string has a catalog entry (1133 entries, 0 untranslated); the last missing string, "Sign in to review", was added.* |
| [ ] | DLV-082 | Accessibility check of the new screens (WCAG 2.2 AA, axe), plus the screen reader pass still open | TD-36, NFR-010 | 0 automated violations; screen reader notes recorded |
| [ ] | DLV-083 | Permission audit of every new route, and a client wall test for each new screen and link | PRM, SEC-017 | Audit clean; tests listed in the specs' Evidence |
| [ ] | DLV-084 | Spec coverage: every new requirement ID traced to code and tests; statuses set to implemented with evidence | PROCESS | Coverage report has no gaps for MVP IDs |
| [ ] | DLV-085 | Alerts for failed emails, failed sign-ins and server errors (external service) | TD-14, ARC-006 | Alert received in a test<br>*Decided 2026-12-16: D-100 (logs only).* |
| [ ] | DLV-086 | MVP acceptance checklist verified, row by row | [mvp-acceptance](mvp-acceptance.md) | Every row ticked with evidence |

### 1.9 Go-live

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [ ] | DLV-090 | Verified email domain and SMTP with Resend (D-88) | TD-45, D-88 | Activation and reset emails delivered from production |
| [ ] | DLV-091 | Production database, backups, and a recorded restore test | TD-13, NFR-040 | Restore test date and result recorded<br>*Decided 2026-12-16: D-96 (one database until go-live).* |
| [ ] | DLV-092 | Deploy to Vercel and check end to end against production PostgreSQL and SMTP | TD-39 | Deploy check passes; smoke test of the main flows recorded |
| [ ] | DLV-093 | Production secrets only in the hosting settings. The first platform administrator activated by email (no password set by anyone). | TD-40, G-26 | Deploy check finds no tracked secret |
| [ ] | DLV-094 | Production environment variables: `SUPPORT_WHATSAPP_NUMBER` (Igor's number for now), `REALTIME_POLL_SECONDS` | D-64, D-66 | Button and polling work in production<br>*Decided 2026-12-16: D-98 (Igor's number for now).* |
| [ ] | DLV-095 | Personal data export on request (LGPD); legal bases confirmed (DLV-006) | TD-47, SEC-009 | Export test; gate DLV-006 ticked<br>*Decided 2026-12-16: D-101 (before go-live; JSON).* |
| [ ] | DLV-096 | First real agency (Beatriz's) goes live; support number switched to Beatriz's when she sends it | roadmap | Agency using it; number changed in the hosting settings |
| [ ] | DLV-097 | HSTS subdomains and preload, once the domain is final | TD-44 | `check --deploy` clean<br>*Decided 2026-12-16: D-99 (HSTS without preload, once the domain is final).* |
| [ ] | DLV-098 | After go-live, decide whether to build it (D-88). Optional: live mode (`REALTIME_POLL_SECONDS=0`). Pick a websocket-capable host or service, build it, test the polling fallback. | D-64, G-12 | Live messages work there; fallback logged and tested |

## Phase 2: operations and intelligent strategy

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [ ] | DLV-200 | End-to-end browser tests of the main flows; role matrix completeness check | TD-37 | Suite runs in CI<br>*Decided 2026-12-16: D-111 (Playwright).* |
| [ ] | DLV-201 | Performance targets and load test at the D-42 sizing | TD-38, NFR-030..032 | Report recorded |
| [ ] | DLV-202 | Owner edits the onboarding and offboarding default steps (templates) | ONB-006 | Template screen and tests |
| [ ] | DLV-203 | Briefing filled by the client in the portal, with conditional questions | TD-16, ONB-005 | Built and tested |
| [ ] | DLV-204 | Proposal and contract templates, PDF, signed PDF upload | D-01, D-07, ONB | Built and tested<br>*Decided 2026-12-16: D-109 (browser print-to-PDF).* |
| [ ] | DLV-205 | Finance: hours, costs, margin and overdue alerts | FIN-001, FIN-002, TD-24, D-68 | Built and tested |
| [ ] | DLV-206 | Agency invoices table | D-11 | Built and tested |
| [ ] | DLV-207 | Strategy and Conceito DNA per client, built on the brand X-ray | TD-18, STR, D-78 | Built and tested |
| [ ] | DLV-208 | Identity audit and redesign with moodboards | TD-17, BRD, D-78 | Built and tested |
| [ ] | DLV-209 | Seasonal calendar with Brazilian dates and assisted 30-day planning | TD-28, CAL-007..010 | Built and tested |
| [ ] | DLV-210 | Social network connections: OAuth, token renewal, publishing, manual fallback | TD-20, INT | Built and tested per network<br>*Decided 2026-12-16: D-105 (Instagram and TikTok first; the layer covers the others).* |
| [ ] | DLV-211 | Metrics imported from the networks, charts, PDF report | TD-19, MET | Built and tested |
| [ ] | DLV-212 | Dashboard performance and attention blocks come back with the D-37 formulas | D-37, D-65 | Formulas confirmed and tested |
| [ ] | DLV-213 | CRM: AI approach drafts with the approved-approach rule | CRM, D-74 | Built and tested |
| [ ] | DLV-214 | Step-by-step post editor on phones | TD-51 | Built and tested |
| [ ] | DLV-215 | Formal design system: SVG logo, token validation, component states | TD-35 | Done |
| [x] | DLV-216 | Check whether TD-10 (notification preferences) is fully covered by NTF-005, built 2026-12-10; close it or build the rest | TD-10, NTF-005 | TD-10 closed<br>*Decided 2026-12-16: D-104 (closed: TD-10 covered by NTF-005).* |<br>*Checked 2026-12-21: TD-10 was closed on 2026-12-16 (answer 10A) and NTF-005 covers per-person inbox and email choices; `apps/notifications/tests/test_task_and_email_settings.py`.*

## Phase 3: differentiating intelligence

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [ ] | DLV-300 | Own job queue, idempotent jobs and webhooks with dead-letter handling | D-05, TD-46, ARC-003 | Built and tested<br>*Decided 2026-12-16: D-107 (database table queue).* |
| [ ] | DLV-301 | AI provider layer, cost per task | D-06, ARC-007, TD-21 | Built and tested<br>*Decided 2026-12-16: D-108 (several providers behind the layer).* |
| [ ] | DLV-302 | Mia engines: DNA memory, Lab, Radar, Pulse (with FIN-008), Trends, Updates | TD-21, AI, D-36a | Built per engine |
| [ ] | DLV-303 | Trend pipeline and platform update tracking | TD-25, AI-050..061 | Built and tested |
| [ ] | DLV-304 | Automations with safeguards and an execution log | TD-22, AUT | Built and tested |
| [ ] | DLV-305 | Notification digests and intelligence alerts | TD-27, NTF-008 | Built and tested |
| [ ] | DLV-306 | File storage for uploads, video processing and quotas (media stays link-only until then) | TD-33, D-14 | Built and tested<br>*Decided 2026-12-16: D-106 (not planned: links only).* |

## Phase 4: multi-agency product

| Done | ID | Item | Spec | Done when |
| --- | --- | --- | --- | --- |
| [ ] | DLV-400 | Choose the payment gateway | D-08 | Decided<br>*Decided 2026-12-16: D-110 (agnostic adapter; gateway chosen later).* |
| [ ] | DLV-401 | SaaS billing: plans, gateway, webhooks, grace period (one environment variable, default 3 days, D-41), suspension | TD-23, BIL, D-09, D-10, D-41 | Built and tested |
| [ ] | DLV-402 | Self-service onboarding, plan limits, usage policies | TD-50 | Built and tested |
| [ ] | DLV-403 | Observability, support, export and expanded security | roadmap Phase 4 | Done |
| [ ] | DLV-404 | Validate the value proposition with external users | D-18 | Findings recorded |

## Open decisions

None owned here. Confirmations are Phase 0 items.

## Evidence

— (tick items above as they are delivered)
