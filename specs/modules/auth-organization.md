---
id: auth
status: partially-implemented
phase: MVP
version: 2.4
updated: 2026-12-10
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
- **AUTH-005** Accept an invitation and land on `/home` or the authorized portal, depending on role.

### Organization and team

- **AUTH-010** Create an organization with name, timezone and owner (UC-01). The first tenant's owner is Beatriz. Companies are created by a platform administrator only (AUTH-029, D-47).
- **AUTH-011** Invite members by email with a role, client scope and permission flags. Invitations expire.
- **AUTH-012** Revoke a member's access immediately, including active sessions. *Implemented 2026-11-02: removal ends every open session of that person (`apps/accounts/sessions.py`); the account and its history stay.*
- **AUTH-013** One user MAY belong to more than one organization (memberships); the top bar lets them switch organization. PROPOSAL, implied by the "organization selector" in the source spec. *Switcher implemented 2026-12-09: it lists only the person's own organizations, appears only when there are two or more, and any other membership answers not found (SEC-017). Creating organizations is AUTH-029 (platform administrators only, [D-47](../planning/risks-open-decisions.md)). The same email may belong to several organizations, as one account with one membership each; the same person may work in several at the same time.*
- **AUTH-014** Organization settings: timezone, brand identity of the agency, notification defaults. Built 2026-12-10 (requested by Igor Lisboa): the number of days before a task's due date that its responsible person is reminded (`task_reminder_days`, default 3; PROPOSAL range 1 to 30; see [NTF-007](notifications.md)).

### Administration

- **AUTH-020** Audit log view filterable by actor, action, client and period (owner only). *Implemented 2026-12-09: filters by actor ("who", listed from the people who appear in the log), client (the client record, its briefing and its pieces) and period (day, organization time zone), plus action (prefix).*
- **AUTH-021** Integrations page: connected accounts, token status, reconnect, revoke ([INT](social-integrations.md)).
- **AUTH-022** Webhook and policy configuration (P2+).
- **AUTH-023** Every admin action returns to the originating area with confirmation.
- **AUTH-024** Removing a member is a soft delete: the row and its client links are kept, and the person is hidden everywhere. Inviting the same person again restores the same membership (decided 2026-11-16, DAT-007). An owner may anonymize a removed person's personal data (name, email, authenticator switched off; the account can no longer sign in). Records are kept and point at the anonymized account (decided 2026-11-16, DAT-011, D-17). Anonymization is audited and cannot be done to an active person.
- **AUTH-025** Each person changes their own name, email and password on the account page (`/accounts/account/`). Changing the email needs the current password (*decided 2026-12-09, answer 4A, Igor Lisboa; a security practice not in the source spec*). Changing the password needs the old one and keeps the current browser signed in. Emails are stored in lowercase and must be unique. Implemented 2026-12-09.
- **AUTH-026** A signed-in person who opens the sign-in page is sent to the dashboard instead (*decided 2026-12-09, answer 3A, Igor Lisboa*). Implemented 2026-12-09.
- **AUTH-027** The owner changes a person's role, CRM access and the clients they can see (`/accounts/team/:id/edit/`). The owner cannot change their own role, and the last owner cannot be demoted. Archived clients are not granted or removed by this form. Every change is audited with before and after values (PRM-010). Implemented 2026-12-09.
- **AUTH-028** Two-step sign-in can be turned off on the account page, by confirming the current password. The turn-off request sits behind the code step (it is not exempt from the middleware), so a password alone cannot switch the second factor off. The authenticator secret is replaced, and the change is audited (`mfa.disabled`). Implemented 2026-12-09.
- **AUTH-029** A platform administrator (superuser) creates a company from `/organizations/new/` with its name, time zone, and the first owner's name and email. The owner gets an invitation by email (the same as AUTH-005); an existing account with that email joins the company as owner. The administrator does not become a member, so team lists, member counts and notifications of the company do not change. Anyone else, owners included, gets forbidden: owners cannot create companies. Every creation is audited (`organization.created`) with the administrator as actor. Built 2026-12-09, answering D-47 option A; the owner-cannot-create rule was confirmed by Igor Lisboa on 2026-12-10. Pending Beatriz's confirmation.
- **AUTH-030** A platform administrator can open any company and sees and does everything in it at owner level (D-49, answered by Igor Lisboa on 2026-12-10). The company list is at `/organizations/`; only one company is open at a time, and it stays open for the session until the administrator leaves it. No membership is created: the company view uses a temporary, unsaved owner membership, so every permission check and query still runs on the backend (SEC-017). A banner on every page names the open company and offers to leave it. Opening and leaving are audited (`organization.admin_view_opened`, `organization.admin_view_closed`) with the administrator as actor (SEC-010). Owners and other roles never see the company list. A time limit for the company view is a PROPOSAL: the session's idle timeout applies until Beatriz sets one. *Built 2026-12-10; pending Beatriz's confirmation.*
- **AUTH-031** The company list (`/organizations/`) also shows, for each company, how it is being used: number of people, active clients, content pieces and the date of its last recorded activity. Counts and dates only: no client names, content, captions or audit details are shown, so the overview does not open a company's private data (SEC-010). Platform administrators only. *Built 2026-12-10, requested by Igor Lisboa; pending Beatriz's confirmation.*

## Data

`organizations`, `users`, `memberships`, `roles`, `invitations` (PROPOSAL), `audit_events`, `connectors`.

## Screens

`/login`, `/accounts/password/reset`, `/settings` (team, roles, integrations, logs). See [screens](../ux/screens.md).

## Exceptions

Expired invitation; revoked user with an open session; email already a member; last owner tries to remove themselves (MUST be blocked).

## Acceptance criteria

- [ ] Admin creates organization, user and client; isolation between organizations proven by test.
- [ ] Revoked member loses access on the next request.
- [ ] Expired invitation cannot be accepted.
- [ ] Login error messages are identical for existing and non-existing accounts.

## Open decisions

- D-17 MFA policy per role.

## Evidence

- Sign-in by email, password recovery, welcome email, first administrator: `apps/accounts/tests/test_auth.py`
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
