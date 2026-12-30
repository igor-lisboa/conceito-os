---
id: auth
status: partially-implemented
phase: MVP
version: 2.22
updated: 2026-12-30
---

# Authentication, organization and team administration

New in the review: these requirements were spread across the source spec (screens, security, permissions, UC-01, UC-13) and are consolidated here.

## Goal

Let people sign in safely, belong to an organization with a role, and let the owner manage team, access, integrations and audit.

## Actors and permissions

Owner/admin manages everything here. Other roles only manage their own session and profile. See [roles](../product/01-roles-permissions.md).

## Requirements

### Authentication

- **AUTH-001** Sign in with email + password or an authorized identity provider; sign out. Sign-in uses the email address only; a username does not sign in (decided 2026-11-16, TD-S5).
- **AUTH-002** Password recovery. Failed sign-in or recovery MUST NOT reveal whether an account exists. *Implemented 2026-11-01: email link valid for 24 hours, one use; same answer for unknown emails.*
- **AUTH-003** Session protection (expiry, revocation on password change or access removal). *Partly implemented 2026-11-02: a password change ends the other sessions (Django's session check), and removing access ends the person's sessions. Expiry rules and a per-device session list are open (TD-S8).*
- **AUTH-004** MFA available, required according to risk (which roles: D-17). *Implemented 2026-11-02 as an optional authenticator app per account; the secret is encrypted at rest with `MFA_ENCRYPTION_KEY` (TD-S11), and production refuses to start without the key. Required-by-role remains open (D-17). Set up and turned on from the account page (AUTH-025) since 2026-12-09; the code asked after the password at sign-in stays its own page, because it runs during sign-in.*
- **AUTH-005** Accept an invitation and land on `/home` or the authorized portal, depending on role. Changed 2026-12-15 by D-80: accepting means activating the account through the activation email (AUTH-032).

### Organization and team

- **AUTH-010** Create an organization with name, timezone and owner (UC-01). The first tenant's owner is Beatriz. Companies are created by a platform administrator only (AUTH-029, D-47).
- **AUTH-011** Invite members by email with a role, client scope and permission flags. Invitations expire. Changed 2026-12-15 by D-80 (G-26 Claude's call): the invitation is the activation email (AUTH-032), and it expires after 7 days (AUTH-033). *Built as the activation email (DLV-011).*
- **AUTH-012** Revoke a member's access immediately, including active sessions. *Implemented 2026-11-02: removal ends every open session of that person (`apps/accounts/sessions.py`); the account and its history stay.*
- **AUTH-013** One user MAY belong to more than one organization (memberships); the top bar lets them switch organization. PROPOSAL, implied by the "organization selector" in the source spec. *Switcher implemented 2026-12-09: it lists only the person's own organizations, appears only when there are two or more, and any other membership answers not found (SEC-017). Creating organizations is AUTH-029 (platform administrators only, [D-47](../planning/risks-open-decisions.md)). The same email may belong to several organizations, as one account with one membership each; the same person may work in several at the same time.*
- **AUTH-014** Organization settings: timezone (list per AUTH-047), brand identity of the agency, notification defaults. Built 2026-12-10 (requested by Igor Lisboa): the number of days before a task's due date that its responsible person is reminded (`task_reminder_days`, default 3; PROPOSAL range 1 to 30; see [NTF-007](notifications.md)). Built 2026-12-30 (D-221): the contact email the agency's clients see in the portal (`contact_email`, optional; [POR-031](client-portal.md)). *Evidence: `apps/notifications/tests/test_task_and_email_settings.py`.*

### Administration

- **AUTH-020** Audit log view filterable by actor, action, client and period (owner only). *Implemented 2026-12-09: filters by actor ("who", listed from the people who appear in the log), client (the client record, its briefing and its pieces) and period (day, organization time zone), plus action (prefix).* *Changed 2026-12-28 (UXC-09, UXC-10; D-157 open for Igor): nothing is listed on arrival; results come only after Filter, and the client and both dates are required. Who and action stay optional. Five events a page, the pagination always at the bottom. Built; `apps/core/tests/test_audit_filters.py` and `test_audit_view.py`.*
- **AUTH-021** Integrations page: connected accounts, token status, reconnect, revoke ([INT](social-integrations.md)). *Not built: Phase 2, with the network connections (DLV-210).*
- **AUTH-022** Webhook and policy configuration (P2+).
- **AUTH-023** Every admin action returns to the originating area with confirmation.
- **AUTH-024** Removing a member is a soft delete: the row and its client links are kept, and the person is hidden everywhere. Inviting the same person again restores the same membership (decided 2026-11-16, DAT-007). Built 2026-12-23 (DLV-217, D-124): the owner restores a removed person from "Pessoas removidas" with the same role and client access; not after anonymization; clients archived since the removal stay hidden. Removal asks for confirmation. An owner may anonymize a removed person's personal data (name, email, authenticator switched off; the account can no longer sign in). Records are kept and point at the anonymized account (decided 2026-11-16, DAT-011, D-17). Anonymization is audited and cannot be done to an active person.
- **AUTH-025** Each person changes their own name, email and password on the account page (`/accounts/account/`). Changing the email needs the current password (*decided 2026-12-09, answer 4A, Igor Lisboa; a security practice not in the source spec*). Changing the password needs the old one and keeps the current browser signed in. Emails are stored in lowercase and must be unique. Implemented 2026-12-09.
- **AUTH-026** A signed-in person who opens the sign-in page is sent to the dashboard instead (*decided 2026-12-09, answer 3A, Igor Lisboa*). Implemented 2026-12-09.
- **AUTH-027** The owner changes a person's role, CRM access and the clients they can see (`/accounts/team/:id/edit/`). The owner cannot change their own role, and the last owner cannot be demoted. Archived clients are not granted or removed by this form. Every change is audited with before and after values (PRM-010). Implemented 2026-12-09.
- **AUTH-028** Two-step sign-in can be turned off on the account page, by confirming the current password. The turn-off request sits behind the code step (it is not exempt from the middleware), so a password alone cannot switch the second factor off. The authenticator secret is replaced, and the change is audited (`mfa.disabled`). Implemented 2026-12-09.
- **AUTH-029** A platform administrator (superuser) creates a company from `/organizations/new/` with its name, time zone, and the first owner's name and email. The owner gets an invitation by email (the same as AUTH-005); an existing account with that email joins the company as owner. The administrator does not become a member, so team lists, member counts and notifications of the company do not change. Anyone else, owners included, gets forbidden: owners cannot create companies. Every creation is audited (`organization.created`) with the administrator as actor. Built 2026-12-09, answering D-47 option A; the owner-cannot-create rule was confirmed by Igor Lisboa on 2026-12-10. Pending Beatriz's confirmation.
- **AUTH-030** A platform administrator can open any company and sees and does everything in it at owner level (D-49, answered by Igor Lisboa on 2026-12-10). The company list is at `/organizations/`; only one company is open at a time, and it stays open for the session until the administrator leaves it. No membership is created: the company view uses a temporary, unsaved owner membership, so every permission check and query still runs on the backend (SEC-017). A banner on every page names the open company and offers to leave it. Opening and leaving are audited (`organization.admin_view_opened`, `organization.admin_view_closed`) with the administrator as actor (SEC-010). Owners and other roles never see the company list. A time limit for the company view is a PROPOSAL: the session's idle timeout applies until Beatriz sets one. *Built 2026-12-10; pending Beatriz's confirmation.*
- **AUTH-031** The company list (`/organizations/`) also shows, for each company, how it is being used: number of people, active clients, content pieces and the date of its last recorded activity. Counts and dates only: no client names, content, captions or audit details are shown, so the overview does not open a company's private data (SEC-010). Platform administrators only. *Built 2026-12-10, requested by Igor Lisboa; pending Beatriz's confirmation.*

### Account activation (D-80)

- **AUTH-032** Every new account (team member, client person, company owner, first platform administrator) is created without a password and gets an activation email with a link to set its own password, like the "forgot password" email. No one MAY set or type a password for another person. (D-80, answer 29, Igor Lisboa, 2026-12-15; pending Beatriz's confirmation.) *Closed 2026-12-29: the platform administration (`/admin/`) had Django's own pages to type a password for any account. They are gone: accounts cannot be added there, and the password page is refused.*
- **AUTH-033** The activation link is valid for 7 days and works once (PROPOSAL, G-26 Claude's call). The password-reset link stays at 24 hours (AUTH-002).
- **AUTH-034** Until the person activates the account, the team page shows "Waiting for activation" with a "Resend activation email" button, for the people who can invite (AUTH-011). Resending is audited. (G-26.) Built 2026-12-23 (DLV-217, D-125): when the email cannot be sent, the owner sees an error on the team page and the activation link once, to copy; the link is never logged, audited or notified.
- **AUTH-035** The welcome email is sent after activation, not when the account is created. (G-26.) *Built (DLV-011): an invited account has no password, so it gets only the invitation; the welcome follows the activation (`test_activation.py`).*
- **AUTH-036** `create_initial_admin` creates the first platform administrator without a password and sends the activation email; in development it also prints the link. Built 2026-12-15 (DLV-011): no password is read or set; the administrator gets the activation link. (G-26.)

### People profiles (D-76)

- **AUTH-037** A team member's profile holds job title, birthday (day and month, no year), phone, responsibilities and notes. Birthday and phone are optional (D-86). The job title is picked from a list (Diretor, Head de operações, Head de conteúdo, Atendimento, Assistente de atendimento, Social media, Planejamento de conteúdo, Designer, Videomaker, Editor de vídeos, Fotógrafo, Produtor audiovisual) plus "Other". (D-76, answer 25A, Igor Lisboa, 2026-12-15; G-24 Claude's call; pending Beatriz's confirmation.) Entry (DLV-217, UXC-34, UXC-35): birthday as a day dropdown and a month-name dropdown; phone as a country selector and then the number, stored as one string with the country code. PROPOSAL (Claude's call): the selector lists 12 common codes, Brazil first; any other country is typed with its own "+"; a number has 6 to 15 digits. *Changed 2026-12-29 (D-182): the free text shows only when Other is chosen.*
- **AUTH-038** A client person with a login has job title (typed), birthday (day and month, no year), phone and notes. Birthday and phone are optional (D-86). (D-76; G-24.) *Fixed 2026-12-30: the page gave client people the list of the agency's job titles; now they type it. Test: `apps/accounts/tests/test_profile_time_zones_birthdays.py`.*
- **AUTH-039** A profile is edited only by the person and the owner. Team members who can see a client see the profiles of that client's people (SEC-017). Client people MUST NOT see team members' phones or birthdays. Checked on the backend. (G-24.)
- **AUTH-040** Phones and birthdays of real people are entered only after the D-45 lawyer gate ([risks](../planning/risks-open-decisions.md)). The data types and their legal basis are recorded in [`docs/data-types.md`](../../docs/data-types.md) (G-28). Today's birthdays on the dashboard are listed in [screens](../ux/screens.md) (G-13). *Not checked by a test: it is a rule for people. The gate was waived by Beatriz (D-91).*
- **AUTH-043** On a person's birthday, in their own time zone (AUTH-046), each full page load shows them a short fireworks and "Happy birthday" animation, under 3 seconds, that never blocks clicks or covers focus. A "Stop for today" button turns it off until the end of that day (remembered in the browser). With the system's "reduce motion" setting on, a static birthday banner replaces the animation. (D-87, Igor's rule; G-39.)
- **AUTH-044** On a person's birthday, a 🎂 follows their name wherever names are shown (team list, assignees, chat, agenda, history), with an accessible label "Birthday today". It is shown only to people allowed to see that person's birthday (AUTH-039); client people never see it for team members. No birthday filled in, no celebration. (D-87; G-39.)

### Access screen and support (D-77, D-66)

- **AUTH-041** The access screen keeps our roles and per-client access (the client wall, [roles](../product/01-roles-permissions.md)) and shows a short legend, one line per role. (D-77, answer 26A, Igor Lisboa, 2026-12-15; pending Beatriz's confirmation.)
- **AUTH-042** A WhatsApp support button sits at the bottom right of every app page, for team users only; it is not shown in the client portal. It opens `https://wa.me/<number>` in a new tab (`rel="noopener"`). The number comes only from the environment variable `SUPPORT_WHATSAPP_NUMBER` (digits with country code); it is never written in the code, and its initial value is set in the hosting settings. The button is hidden when the variable is empty. (D-66, answer 15C, Igor Lisboa, 2026-12-15; G-14 Claude's call; pending Beatriz's confirmation.)

### Time zones (D-89)

- **AUTH-045** A person MAY set their own time zone on their account; the default is "Use the company's time zone". It belongs to the person, not to one company. The profile suggests the time zone the browser reports. (D-89, Igor's request; G-40.)
- **AUTH-046** Dates with a time (post date and time, scheduled time, history, chat, audit log, notification emails) MUST be shown in the viewer's time zone: their own when set, otherwise the company's. When it differs from the company's zone, the zone is named next to the time. Date-only business rules (due today, overdue, reminder day, month folders, finance months, shared calendar and agenda day boundaries) and approval-link visitors use the company's time zone. Storage stays UTC (DAT-008). (G-40.)
- **AUTH-047** The company and personal time zone lists offer the full IANA list (Africa, America, Antarctica, Asia, Atlantic, Australia, Europe, Indian, Pacific, and UTC), without legacy aliases. Each option shows its current UTC offset and city, for example "(UTC−03:00) São Paulo"; Brazil's zones come first with their friendly names. The list is searchable; the search box is shown when the person asks for it (UXC-08). The backend refuses any value not in the list. Replaces the 8-entry list. (G-41.) *Changed 2026-12-29 (D-184): the list is a searchable picker (`web/static/js/picker.js`) that finds a zone by city, country or offset, with the keyboard or by touch. The phone field uses the same picker for the country, and its mask follows the country.*

## Data

`organizations`, `users`, `memberships`, `roles`, `invitations` (PROPOSAL), `audit_events`, `connectors`.

Added 2026-12-15 (D-76; owned by the [data model](../technical/data-model.md)): Membership profile fields `job_title`, `birthday_day`, `birthday_month`, `phone`, `responsibilities` (team), `notes`. Setting by environment variable: `SUPPORT_WHATSAPP_NUMBER`. Added 2026-12-15 (D-89): `users.timezone` (optional).

## Screens

`/login`, `/accounts/password/reset`, `/settings` (team, roles, integrations, logs). See [screens](../ux/screens.md). Since 2026-12-15: the account activation page (set your own password), the team page with profile cards and "Waiting for activation", and the access screen with the role legend.

## Exceptions

Expired invitation; revoked user with an open session; email already a member; last owner tries to remove themselves (MUST be blocked). Since 2026-12-15: expired or used activation link (show a clear page and let the team resend it); activation email that fails to send (shown to the inviter, never hidden; the account stays pending).

## Acceptance criteria

- [x] Admin creates organization, user and client; isolation between organizations proven by test. *Evidence 2026-12-29: `test_organization_create.py`, `test_multi_account_scenarios.py`, `test_scope.py`.*
- [x] Revoked member loses access on the next request. *Evidence 2026-12-29: `test_team.py` (`test_removed_person_loses_access_on_their_next_request`), `test_session_revocation.py`.*
- [x] Expired invitation cannot be accepted. *Evidence 2026-12-29: `test_activation.py` (`test_an_expired_link_is_refused_after_7_days`).*
- [x] Login error messages are identical for existing and non-existing accounts. *Evidence 2026-12-29: `test_no_password_for_others.py` (`SignInErrorTests`: unknown, inactive and locked accounts get the same answer).*
- [x] No screen or command lets one person set another person's password (AUTH-032). *Evidence 2026-12-29: `test_activation.py`, `test_no_password_for_others.py` (`AdminPasswordTests`).*
- [x] An activation link older than 7 days is refused (AUTH-033). *Evidence 2026-12-29: `test_activation.py`.*
- [x] The welcome email is sent only after activation (AUTH-035). *Evidence 2026-12-29: `test_activation.py`, `test_team.py`.*
- [x] Client people never receive team phones or birthdays from the backend (AUTH-039). *Evidence 2026-12-29: `test_client_never_sees_team_details.py`.*
- [x] The support button is absent for client people and when `SUPPORT_WHATSAPP_NUMBER` is empty (AUTH-042). *Evidence 2026-12-28: `apps/accounts/tests/test_support_and_legend.py` (client people, empty number, public sign-in page).*
- [x] On a birthday the person sees the animation (static banner with reduce motion; "Stop for today" works), others they may see get the 🎂, and client people never see it for team members (AUTH-043, AUTH-044). *Evidence 2026-12-28: `apps/accounts/tests/test_profile_time_zones_birthdays.py` (celebration, cake, client viewers), `apps/core/tests/test_reduced_motion.py`. The "Stop for today" click itself is only checked as present in the page, not run in a browser.*
- [x] A person in another time zone sees times in their zone, named; overdue and due-today still follow the company's zone (AUTH-045, AUTH-046). *Evidence 2026-12-28: `apps/accounts/tests/test_time_zone_note.py`, `test_profile_time_zones_birthdays.py` (company day unaffected by a person's zone).*
- [x] The time zone list has every IANA zone with its offset, and a value outside it is refused (AUTH-047). *Evidence 2026-12-28: `apps/accounts/tests/test_profile_time_zones_birthdays.py` (full list, unknown zone refused, nothing changes).*

## Open decisions

- SocialMind simplification decided 2026-12-15: D-66 support button, D-76 people profile, D-77 roles, D-80 account activation; G-14, G-24, G-26, G-28 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- D-17 MFA policy per role.

## Evidence

- Time zone named next to times when it differs from the company's (AUTH-046; D-89): `apps/accounts/tests/test_time_zone_note.py` (context processor `viewer_time_zone`), shown on the dashboard, the board card and the post page (`web/templates/production/board_card.html`, `content_detail.html`, `core/dashboard.html`). Still NOT named on the calendar, chats, history, audit log and notification emails: the MVP row stays open.
- No social network or tool password is stored (D-80, G-26): `apps/core/tests/test_no_social_passwords.py` checks every model field in the project; only Django's login password exists.
- Client people never see team phones or birthdays (AUTH-037, AUTH-038; MVP acceptance row): `apps/accounts/tests/test_client_never_sees_team_details.py` (team page and profile refused to a client; dashboard shows no team phone). Dashboard greeting and date (SCR-040): `apps/core/tests/test_dashboard_greeting.py`. Reduced motion for the birthday celebration (D-87): source checks in `apps/core/tests/test_reduced_motion.py`; the rendered effect is still a browser check. Time zone naming (AUTH-046): NOT built, the zone is not named next to times yet.
- Team fixes (DLV-217; D-124, D-125; UXC-25, UXC-33): restore keeps the role and client access, is refused for anonymized data, is audited and is available only to the owner; the activation link is shown once after a failed email and never logged: `apps/accounts/tests/test_team_restore_and_activation_fallback.py`.
- Phone with a country selector and birthday dropdowns (DLV-217; UXC-02, UXC-34, UXC-35): `apps/core/tests/test_phone.py`, `apps/accounts/tests/test_profile_time_zones_birthdays.py`.
- Activation (DLV-011, D-80, G-26; AUTH-032 to AUTH-036): invitations and the first administrator get a link valid 7 days, single-use (the link stops working once the password changes), no password set by anyone; the welcome email follows the activation; owner resend for people waiting, others refused; invalid, expired or used links get a plain page: `apps/accounts/tests/test_activation.py`, `apps/accounts/tests/test_team.py`, `apps/accounts/tests/test_organization_create.py`.
- WhatsApp support button (D-66, AUTH-042): team users only, digits only, new tab, hidden when the number is empty, never on the sign-in page: `apps/accounts/tests/test_support_and_legend.py`.
- Role legend on the team page (D-77, PRM-011): `apps/accounts/tests/test_support_and_legend.py`.
- Profile fields in one company, job title list and "Other", birthday day and month with the impossible-date check, phone and notes optional, responsibilities only for team roles (AUTH-037, AUTH-038): `apps/accounts/tests/test_profile_time_zones_birthdays.py` (`MembershipProfileTests`, `BirthdayRuleTests`). Owner edit from the team page (`team/<id>/profile/`, owner only, other companies answer 404): same file, `OwnerEditsProfileTests`. The person edits their own profile on the account page. Checked in a real browser (Edge, PostgreSQL): owner saves a person's profile.
- Birthday rules, the 29 February rule, and who sees the 🎂 marker (AUTH-043, AUTH-044): `apps/accounts/tests/test_profile_time_zones_birthdays.py` (`BirthdayRuleTests`, `BirthdayPageTests`). Marker on the team list, the tasks list (agenda) and the board's assignee chips: `BirthdayPageTests`, `OwnerBirthdayMarkerTests`. Checked in a real browser: banner, fireworks removed after about 2.5 s, clicks not blocked, "Stop for today" kept for the day, reduced motion gives the banner only. *Not built yet: the marker in chat, since the chat is not built (DLV-06x).*
- Personal time zone, viewer's zone wins, company zone for date-only rules, full IANA list, unknown zone refused (AUTH-045 to AUTH-047): `apps/accounts/tests/test_profile_time_zones_birthdays.py` (`TimeZoneListTests`, `PersonalTimeZoneTests`, `CompanyDayTests`); date-only rules: `apps/tasks/tests`, `apps/core/tests`, `apps/production/tests` (existing tests still pass). Searchable picker and the browser-zone hint (AUTH-045): `OwnerEditsProfileTests.test_the_time_zone_field_is_marked...`, plus the browser check (search narrows 490 to 2 for "lisbon"; hint sets the zone).
- Sign-in by email, password recovery, welcome email, first administrator: `apps/accounts/tests/test_auth.py` (welcome email at creation and admin with a password: the behaviour before D-80)
- Roles and capability matrix: `apps/accounts/tests/test_permissions.py`
- Active organization selection: `apps/accounts/tests/test_middleware.py`
- Actor construction: `apps/core/tests/test_actors.py`
- Session revocation on removal and password change (AUTH-003, AUTH-012): `apps/accounts/tests/test_session_revocation.py`
- Company creation by platform administrators only, owner invited, administrator not a member (AUTH-029): `apps/accounts/tests/test_organization_create.py`
- Platform overview counts without names or content (AUTH-031): `apps/accounts/tests/test_admin_company_view.py`
- Platform administrator company view: list, open one company at a time, owner-level access, walled from other companies, audited, no membership created; owners cannot create companies (AUTH-029, AUTH-030): `apps/accounts/tests/test_admin_company_view.py`
- Turning two-step sign-in off, password confirmed, code step first (AUTH-028): `apps/accounts/tests/test_mfa_disable.py`
- MFA (AUTH-004), optional per account: `apps/accounts/tests/test_mfa.py`; setup QR code (TD-S12): `apps/accounts/tests/test_mfa_qr.py`
- MFA secret encrypted at rest (TD-S11): `apps/accounts/tests/test_mfa_encryption.py`, production key check `apps/accounts/tests/test_mfa_key_check.py`
- Account page: name, email, password, two-step sign-in (AUTH-025): `apps/accounts/tests/test_account_profile.py`
- Sign-in page sent to the dashboard when signed in (AUTH-026): `apps/accounts/tests/test_website_language.py`
- Owner edits a person's role, CRM access and clients (AUTH-027): `apps/accounts/tests/test_account_profile.py`
- Audit log filters by who, client, period and action (AUTH-020): `apps/core/tests/test_audit_filters.py`
- Switching organization, only own memberships, not-found for others (AUTH-013): `apps/accounts/tests/test_organization_switch.py`; stored id compared as text: `apps/accounts/tests/test_middleware.py`
- Traceability (DLV-084, 2026-12-22): AUTH-001, AUTH-010, AUTH-014, AUTH-026, AUTH-027, AUTH-029, AUTH-041 are cited in their tests. AUTH-005 is tested in `test_landing_by_role.py` and AUTH-023 in `test_admin_actions_confirm.py` (2026-12-29). Not cited, and why: AUTH-021 and AUTH-022 (integrations and webhooks are not built; P2), AUTH-040 (a legal gate, waived by D-91; no code to test).
