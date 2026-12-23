# Phase 1 decisions

This is the record of the decisions taken for **Phase 1 (MVP)** of Conceito OS, with
the reason for each one and where it lives in the code. A decision is either
**Built** (in the code and tested), **Decided, not built** (agreed, pending work,
listed in the [technical debt](technical-debt.md)), or **Changed** (replaced by a
later decision).

Each decision has an ID (`PD-NN`) so code, tests, specs and commits can refer to it.

Phase 1 goal: a functional MVP. An agency can sign in, manage clients and briefings,
produce content through its review stages, get client approval in the portal, and
receive notifications. Everything beyond that is in the technical debt document.

---

## Product scope

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-01 | Phase 1 is an MVP that proves the core flow: produce, review, client approval, publish status. | Built | Smaller scope gets real use sooner; the spec's full vision is delivered in phases (VIS-006). | [roadmap](../specs/planning/roadmap.md) |
| PD-02 | CRM, proposals and reports in Phase 1 are a **manual minimum**: records typed by people, no automation, no AI, no PDF generation. | Built (manual minimum) | The product owner's answer to open decision D-01. Keeps the agency's pipeline in the tool without building the research and automation features yet. | [debt TD-01](technical-debt.md) |
| PD-03 | Brand files are stored as **links** (Drive, Dropbox and the like). No file upload in Phase 1. | Built (links) | Vercel has no persistent file storage. Uploads need an external storage service, which needs an account and keys. The product owner chose links for now. | [debt TD-02](technical-debt.md) |
| PD-04 | Notifications go to **the app and by email**. | Built | The product owner's answer. Email reaches people who do not open the app daily. | `apps/notifications/` |
| PD-05 | Publishing to Instagram and TikTok is **manual**: a person posts by hand and marks the piece as published. | Built | Meta and TikTok APIs need app review and approval (spec section 5). Manual publishing covers the MVP. | `apps/production/domain/states.py` |
| PD-06 | Tablet has no dedicated layout. The phone layout is the responsive layout. | Built | Approved in the spec (NAV-003). | `web/templates/`, `web/static/css/app.css` |
| PD-07 | Dark mode is not built now; the tokens are ready for it. | Decided, not built | Spec D-23. | `web/static/css/app.css` |

---

## Architecture and stack

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-10 | Python 3.12 with Django 5.2 LTS. | Built | Auth, admin, forms, migrations and security defaults included; large community. | `requirements.txt` |
| PD-11 | MySQL 8.4 (utf8mb4) as the database. Supabase and Postgres are not used. | Superseded 2026-11-16 (MySQL removed; PostgreSQL only, D-04) | Chosen by the product owner (closes D-04). | `docker-compose.yml`, `config/settings/base.py` |
| PD-12 | PyMySQL as the MySQL driver. | Superseded 2026-11-16 (MySQL removed; PostgreSQL only, D-04) | Pure Python: installs on Windows and Vercel without compiling. | `config/__init__.py` |
| PD-13 | Server-rendered templates, not a separate frontend. | Built | One codebase, one deploy, fewer moving parts for the team. | `web/templates/` |
| PD-14 | Hosting on Vercel as a Python serverless function, WhiteNoise for static files. | Built (not yet deployed) | The product owner's choice. Migrations run from the developer machine, not in the build. | `vercel.json`, `api/index.py`, [deployment guide](deployment.md) |
| PD-15 | `production` (content lifecycle) uses **hexagonal architecture with DDD tactical patterns**. `clients` and `accounts` use simple services. | Built | The lifecycle has many rules that must be testable without a database. Simple CRUD does not need the extra layers. | [architecture](architecture.md) |
| PD-16 | Domain code never imports Django. Business messages are English identifiers, translated at the web edge. | Built | Keeps the rules portable and testable; enforced by convention and review. | `apps/production/domain/`, `apps/core/http.py` |
| PD-17 | Reads (lists, counts) query the ORM directly; writes go through application services. | Built | A list does not need to rebuild the whole aggregate. A test checks the read filter agrees with the domain policy. | `apps/production/queries.py`, `apps/production/tests/test_queries.py` |
| PD-18 | Django's built-in users and sessions are used. Authorization is our own (see PD-30). | Built | Less code to maintain; the built-in parts are well tested. | `apps/accounts/` |

---

## Authorization and multi-tenancy

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-30 | Roles are fixed: owner, account manager, creative, freelancer, end client. Each role maps to a set of **capabilities** in one place. | Built | The spec's role matrix (section 16). One file to audit. | `apps/accounts/permissions.py` |
| PD-31 | Capabilities added in Phase 1: archive client, manage team, view audit, manage CRM, enter metrics. | Built (capabilities); screens partly built | Each sensitive action has a named permission. | `apps/accounts/permissions.py` |
| PD-32 | A user only sees the clients they were given, except owners who see all clients of their organization. | Built | Spec PRM-002. Enforced in the query and in the service. | `apps/clients/queries.py` |
| PD-33 | Freelancers only see and edit the pieces assigned to them. | Built | Spec PRM-009 and the matrix. | `apps/production/domain/policy.py` |
| PD-34 | Something outside the user's scope returns **404**, the same as something that does not exist. | Built | Stops people from finding out which IDs exist in another agency or client (IDOR). | `apps/core/exceptions.py`, `apps/core/http.py` |
| PD-35 | Every business table carries `organization_id`; each query filters by it. | Built | Spec DAT-001 and tenant isolation. Tested in `test_queries.py` and the scope tests. | all apps |
| PD-36 | Permission problems return 403; buttons are hidden as a convenience only. The server always checks. | Built | Spec PRM-001. | `apps/production/views.py` |
| PD-37 | A user with several organizations picks one; the choice is kept in the session. | Built (no switcher screen) | Spec AUTH-013. The switcher screen is debt. | `apps/accounts/middleware.py` |

---

## Content lifecycle

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-40 | Content moves through: draft, planned, in production, internal review, client review, changes requested, approved, scheduled, published, failed. | Built | Spec section 10 and the production stages of section 3.6. | `apps/production/domain/states.py` |
| PD-41 | Only four moves are made by hand: draft to planned, planned to in production, changes requested to in production, in production to internal review. Every other move is a named decision. | Built | A decision needs a comment, a date or a version, so it cannot be a plain move. | `MANUAL_MOVES` |
| PD-42 | Leaving internal review is always a decision with a comment when rejecting. | Built | Rejection without a reason gives the maker nothing to fix. | `apps/production/domain/content.py` |
| PD-43 | Client approval can be turned off per client. The setting is **copied into each piece when it is created**. | Built | Changing a client's rule later should not change pieces already in progress. Open decision D-21 is partly closed: per client, not per content type. | `apps/production/models.py`, `apps/clients/models.py` |
| PD-44 | Every approval records the **version** that was reviewed. | Built | Spec PRO-008: the record always shows what was approved. | `Approval.version` |
| PD-45 | Saving a new version of an approved, client-review, or failed piece returns it to internal review. If the client had already approved, the save asks the person to confirm, and the confirmation removes the approval. | Built | Spec PRO-013 and PRO-024: an approval never covers text the approver did not see. Confirmation rule decided 2026-12-10 (D-51). | `apps/production/domain/content.py` |
| PD-46 | A scheduled piece cannot be edited; it must be unscheduled first. A published piece is final. | Built | Protects what is about to be or was published. | `apps/production/domain/states.py` |
| PD-47 | A publishing failure stays visible as failed, with its reason. It is never shown as published. | Built | Spec INT-006 and "never hide the error". | `apps/production/domain/content.py` |
| PD-48 | A piece only enters "scheduled" from approved or failed, with a future date. | Built | Spec PRO-009. | `apps/production/domain/content.py` |

---

## Clients and briefing

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-50 | A brand is a **client**. Clients are never deleted: they can be **archived**, which hides them and blocks new content. | Built | Spec CLI-005; keeps history. | `apps/clients/services.py`, `apps/clients/queries.py` |
| PD-51 | The briefing is one record per client with fixed sections (objective, audience, tone, competitors, notes). | Built | Enough for the MVP. The conditional questions of spec ONB-005 are debt. | `apps/clients/models.py` |
| PD-52 | Every client change is audited. | Built | Spec CLI-008. | `apps/core/audit.py` |

---

## Notifications

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-60 | Events that notify people: internal review requested, client review requested, client asked for changes, client approved, internal rejection, publishing failed. | Built | The moments where someone has to act. | `apps/production/application/content_service.py` |
| PD-61 | Who gets a notification follows visibility: the client's users for client review; owners and managers of that brand for internal events; the piece's maker for a rejection. The person who caused the event is never notified. | Built | Spec NTF-004. | `apps/notifications/adapters.py` |
| PD-62 | Each notification has an event key, unique per person. Repeating the same event creates nothing new. | Built | Spec NTF-003. | `apps/notifications/models.py` |
| PD-63 | Emails are sent after the transaction commits. A failed send is logged and does not undo the in-app notification. | Built | No email about data that was rolled back; a broken mail server does not break the work. | `apps/notifications/adapters.py` |
| PD-64 | Per-user notification preferences (on or off per type) are not built. | Decided, not built | Spec NTF-005. Everyone gets the notifications their role requires. | [debt TD-10](technical-debt.md) |

---

## Accounts, sign-in and password recovery

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-70 | People sign in with their **email**. The username still works. | Built | Email is what people remember and what password recovery needs. | `apps/accounts/backends.py`, `apps/accounts/forms.py` |
| PD-71 | Emails are stored in lowercase and must be unique. | Built | Uniqueness must mean the same thing on MySQL and SQLite. | `apps/accounts/models.py` |
| PD-72 | Password recovery sends a link valid for 24 hours, usable once. An unknown email gets the same answer. | Built | Spec AUTH-002. Stops account discovery. | `apps/accounts/urls.py`, templates |
| PD-73 | A **welcome email** is sent when a user is created, written in pt-BR. Changing the language is one line. | Built | The team is Brazilian. The welcome is sent after commit and never breaks account creation. | `apps/accounts/emails.py`, `apps/accounts/signals.py` |
| PD-74 | There is no MFA yet. | Decided, not built | Spec AUTH-004 is pending a risk decision per role (D-17). | [debt TD-11](technical-debt.md) |
| PD-75 | Failed sign-in attempts are limited: 5 per account and 20 per address in 15 minutes. | Built (counts live in the `LoginFailure` table, shared by all instances; each failure is an atomic increment, TD-S9 closed 2026-11-16) | Spec SEC-008. | [debt TD-12](technical-debt.md) |
| PD-76 | The first administrator is created with a command, from environment variables. The password is never in the code. | Built | Spec ops practice; no default password in the repository. | `apps/accounts/management/commands/create_initial_admin.py` |
| PD-77 | Inviting people by email and removing their access are built. Invitations reuse the password-reset link (see PD-96). | Built | Spec AUTH-011 and AUTH-012. | [debt TD-03](technical-debt.md) |

---

## Language

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-80 | English is the default; Portuguese (Brazil) is available. Each browser chooses; the choice is kept in a cookie. | Built | The product owner asked for both. The cookie avoids a profile setting for the MVP. | `config/settings/base.py`, `web/templates/base.html` |
| PD-81 | Translations are written by hand in `.po` files and compiled with a pure-Python script. The `.mo` files are committed. | Built | Windows does not ship GNU gettext. Vercel cannot compile at build time. | `scripts/compile_translations.py`, `web/locale/` |
| PD-82 | A test fails if any catalog entry lacks a translation. | Built | Catches forgotten strings in the catalog. Strings missing from the catalog are a review item. | `apps/core/tests/test_i18n.py` |
| PD-83 | Dates are stored in UTC and shown and typed in the organization's time zone (set by the owner). | Built | Spec CAL-011. Applying the timezone is debt. | [debt TD-13](technical-debt.md) |

---

## Local environment and operations

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-90 | Local development uses Docker Compose: MySQL and a Mailpit SMTP server with a web inbox. Both bound to 127.0.0.1. | Superseded 2026-11-16 (MySQL removed; PostgreSQL only, D-04) | The same database engine as production; no email leaves the machine. | `docker-compose.yml` |
| PD-91 | Local settings are read from a git-ignored `.env` file. Shell variables win over the file. | Built | Removes dependence on what is set in the current terminal. | `config/settings/base.py` |
| PD-92 | Tests run on SQLite in memory by default and on MySQL with `TEST_DATABASE=mysql`. The full suite runs on both before a change is accepted. | Superseded 2026-11-16 (MySQL removed; PostgreSQL only, D-04) | Fast by default; MySQL is the real target. | `config/settings/test.py` |
| PD-93 | Port 8080 is the default local port. | Built | Port 8000 is blocked on some Windows machines. | README |
| PD-94 | Secrets (database passwords, SMTP credentials, the secret key) never go into code, migrations, fixtures or docs. | Built | Basic security hygiene; written into the assistant's rules too. | `.claude/rules/security-and-data.md`, `.gitignore` |
| PD-95 | Email sending is configured by `EMAIL_*` variables. Locally it points to Mailpit. | Built | Production uses the provider's SMTP settings. | `config/settings/base.py`, [deployment guide](deployment.md) |

---

## Added in the final Phase 1 pass

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-96 | Invitations create the account with no password. The invited person sets it through the password-reset link, which expires in 24 hours and works once. | Built | No shared password is ever sent by email; reuses a flow that is already tested. | `apps/accounts/team.py`, `apps/accounts/signals.py` |
| PD-97 | Removing someone deletes their membership and client access. The account and its history stay. Removal is effective on the next request. | Built | Access is checked on every request, so there is no session to clear. Spec PRM-007. | `apps/accounts/team.py` |
| PD-98 | Only owners manage the team and the organization settings. An owner cannot remove their own access, and the last owner cannot be removed. | Built | Prevents locking the organization out. | `apps/accounts/permissions.py`, `apps/accounts/team.py` |
| PD-99 | Each organization has a time zone (a short list of Brazilian zones plus UTC). Pages and typed dates use it; storage stays UTC. Unknown zones fall back to UTC. | Built | Spec CAL-011. | `apps/accounts/middleware.py`, `apps/accounts/forms.py` |
| PD-100 | The audit trail is readable by owners, filterable by action prefix. | Built | Spec AUTH-020. | `apps/core/views.py` |
| PD-101 | The link of a post published by hand is kept on the piece, optional, and must be a web address. | Built | Keeps proof of publication (INT-010). | `apps/production/domain/content.py` |
| PD-102 | Brand files are added as links with a kind (logo, font, template, reference, other). Only people who can edit briefings add them. | Built | PD-03. Spec CLI-007 is partly met. | `apps/clients/models.py`, `apps/clients/views.py` |
| PD-103 | Leads have a stage and a next action. Proposals have an amount in BRL and a status. Neither is automated. Only owners and account managers see them. | Built | PD-02. | `apps/crm/` |
| PD-104 | The monthly report shows every expected metric for each network. A month with no value shows as N/D; nothing is estimated. Values are typed by hand, always marked as manual, and entering the same month again updates it. | Built | Spec MET-003 and MET-006. | `apps/reports/` |
| PD-105 | An archived client is hidden from lists and cannot receive new content, a link, or a team assignment. Archiving keeps all history. | Built | Spec CLI-005. | `apps/clients/services.py` |

## Phase 1 close

| ID | Decision | Status | Why | Where |
| --- | --- | --- | --- | --- |
| PD-106 | Comments on a piece are visible to the team; the client sees only comments written by client users. Mentions use the person's email and notify only members of the organization. | Built | PRO-004, NTF-006, POR-003. Internal notes never reach the portal. | `apps/production/comments.py`, `apps/portal/views.py` |
| PD-107 | Tasks belong to a client or to the agency. Tasks without a client are visible to owners and account managers only. | Built | TD-06 and the Phase 1 "tarefas" scope. | `apps/tasks/` |
| PD-108 | The calendar shows scheduled pieces by day, with a grid for wide screens and a list for phones. Duplicating a piece starts a new draft with its latest text. | Built | CAL-001, CAL-002, CAL-004. | `apps/production/planning.py` |
| PD-109 | The production board shows one column per stage. Stage changes still happen through the piece's own buttons, so every change is checked and audited. | Built | PRO-005. Drag and drop is debt. | `apps/production/planning.py` |
| PD-110 | Two-step sign-in with an authenticator app (TOTP, RFC 6238) is optional per account. Once turned on, a code is asked once per session, with the same attempt limits as sign-in. | Built (optional) | AUTH-004. Making it mandatory for owners waits for decision D-17. | `apps/accounts/mfa.py`, `apps/accounts/mfa_views.py`, `apps/accounts/middleware.py` |
| PD-111 | The client portal has calendar, results, files and contact. Each shows only the client's own brands. | Built | POR-002, TD-26. | `apps/portal/sections.py` |
| PD-112 | Logs go to standard output, which Vercel and Docker collect. Failed emails and failed notifications are logged, not raised. | Built | ARC-006, TD-14. Alerts that notify a person need an external service. | `config/settings/base.py` |
| PD-114 | Every record uses a **GUID (UUID)** as its primary key, including users. Numbers are not used as identifiers in URLs or events. Documentation codes (`PD-NN`, `TD-NN`, requirement IDs) stay as readable names. | Built | Numbers in URLs reveal how many records exist and let people guess neighbours. A GUID is not guessable and is the same on every database. Enforced by `apps/core/models.py` (`UUIDModel`) and tested in `apps/core/tests/test_identifiers.py`. | `apps/core/models.py`, all apps |
| PD-115 | A post can be deleted (soft delete). Its open tasks become "canceled" with the reason and the facts known at deletion; done tasks stay. A scheduled or published post is refused first. | Built | D-137 (Igor, 2026-12-23). Spec PRO-057, DAT-007. | `apps/production/application/content_service.py` (`delete`), `apps/tasks/adapters.py` |
| PD-116 | The client can undo her own approval for 2 minutes; a request for changes cannot be undone. | Built | D-142, D-143 (Igor, 2026-12-23). Spec POR-013. | `apps/production/domain/content.py` (`undo_client_approval`), `apps/portal/review.py` |
| PD-117 | The phone country picker lists all countries with flags and codes, searchable by typing. | Built | D-139 (Igor, 2026-12-23). Spec UXC-02. | `apps/core/countries.py`, `web/static/js/app.js` |
| PD-118 | The Agenda and the calendar are one page; `/tasks/` redirects to the calendar; the by-person grid is removed. | Built (partly) | D-141 (Igor, 2026-12-23). Claude's calls to confirm. Specs CAL-031, NAV-021, NAV-023. | `apps/production/planning.py`, `apps/tasks/views.py` |
| PD-119 | The client's CEP becomes a generic postal code (free text, up to 20 characters, no Brazil mask). | Built | D-144 (Igor, 2026-12-23). Spec CLI-015. | `apps/clients/` (migration `0010_client_postal_code`) |
| PD-120 | Deleting a post needs the power to change each of its open tasks; otherwise the delete is refused with a message. | Built | D-147 (Igor, 2026-12-23, answer 1A). Spec PRO-057. | `apps/production/application/content_service.py` (`delete`), `apps/core/actor.py` (`can_change_task`) |
| PD-121 | The calendar has a "People" month view: one row per team member, days side by side, tasks only. | Built | D-148 (Igor, 2026-12-23, answer 2B). Spec CAL-034. | `apps/production/planning.py` (`_people_rows`), `web/templates/production/calendar.html` |
| PD-122 | Each money amount of a boost keeps its own currency; totals are per currency and never added; no conversion. | Built (boosts) | D-130 (Igor, 2026-12-22), UXC-57. The eight currencies are a Claude's call, to confirm. | `apps/core/currency.py`, `apps/boosts/metrics.py` (`totals`) |
| PD-123 | Tasks load only after a client is chosen; the agency's own tasks (no client) are a choice of the client filter. | Built | UXC-39, CAL-031. The agency choice is a Claude's call, to confirm. | `apps/production/planning.py` (`_task_scope`) |
| PD-124 | Grid and List, and the review views, look like tabs; each client's link shows its status as a badge, Copy link and Manage. | Built | UXC-52, UXC-53. | `web/static/css/app.css`, `web/templates/production/approvals.html` |
| PD-113 | On phones, a bottom bar gives the main places. The top bar stays for wide screens. The skip link and the current-page marks help keyboard and screen-reader use. | Built | NAV-002, NFR-011. A full accessibility audit has not been done. | `web/templates/base.html` |

## Changed decisions (kept for history)

| ID | Original decision | Changed to | When and why |
| --- | --- | --- | --- |
| PD-C1 | Database: Supabase (possibly Postgres). | MySQL 8.4. | 2026-11-01, product owner. |
| PD-C2 | Frontend: Next.js. | Server-rendered Django templates. | 2026-11-01, one codebase for the MVP. |
| PD-C3 | Language: Brazilian Portuguese only. | English and Brazilian Portuguese. | 2026-11-01, product owner. |
| PD-C4 | Login by username. | Login by email. | 2026-11-01, product owner's admin access request. |
