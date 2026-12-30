# Conceito OS

A web platform for social media agencies. It covers the work from the first
client briefing to the published post and its results: client records, content
production, internal review, client approval through a portal, scheduling and
publishing status.

Built by and for **Conceito Co**, with **Beatriz** as product owner.

> **Status: early development.** The core of the content lifecycle and the
> client portal work and are tested. CRM, billing, metrics, social network
> integrations, notifications and AI features are specified but not built yet.
> See [What works today](#what-works-today) and the [roadmap](specs/planning/roadmap.md).

---

## Contents

- [What works today](#what-works-today)
- [Tech stack](#tech-stack)
- [Project layout](#project-layout)
- [Getting started (local)](#getting-started-local)
- [Running the tests](#running-the-tests)
- [Database](#database-postgresql)
- [Deployment (Vercel)](#deployment-vercel)
- [Configuration reference](#configuration-reference)
- [How we work](#how-we-work)
- [Known limitations](#known-limitations)
- [Documentation map](#documentation-map)

---

## What works today

| Area | Status | Where to look |
| --- | --- | --- |
| Login, logout, organizations, memberships, roles | Working | `apps/accounts/` |
| Role-based permissions (owner, account manager, creative, freelancer, client) | Working and tested | `apps/accounts/permissions.py` |
| Clients, brand X-ray, campaigns, social accounts, library | Working | `apps/clients/` |
| Client access (who sees which brand) | Working, set by the owner on the team page | `apps/accounts/team.py` |
| Content lifecycle (draft → planned → production → internal review → client review → approved → scheduled → published / failed) | Working and tested | `apps/production/domain/` |
| Versions, with approvals tied to the version reviewed | Working | `apps/production/domain/content.py` |
| Editing after approval returns the piece to review | Working | `apps/production/domain/states.py` |
| Freelancers see only the pieces assigned to them | Working | `apps/production/domain/policy.py` |
| Client portal and approval link: approve, request changes, chat, calendar, results, files | Working and tested | `apps/portal/` |
| English and Português (Brasil) interface, chosen per browser | Working and tested | `web/locale/`, `apps/core/http.py` |
| Audit trail of every state change and approval (append-only) | Working | `apps/core/audit.py` |
| Dashboard counts | Working | `apps/core/views.py` |
| Publishing to Instagram / TikTok | **Not built.** Publishing is marked manually. | specs/modules/social-integrations.md |
| Production board, calendar, tasks | Working | `apps/production/`, `apps/tasks/` |
| CRM (leads, board, proposal and contract texts), onboarding steps, client's briefing | Working | `apps/crm/`, `apps/onboarding/` |
| Strategy, visual identity, DNA, seasonal dates, 30-day plan | Working, without AI | `apps/strategy/` |
| AI drafts in the CRM | Off by default; only a simulated provider exists | `apps/ai/`, `apps/crm/drafts.py` |
| Finance, invoices, hours and margin; paid boosts ledger | Working, entered by hand | `apps/finance/`, `apps/boosts/` |
| Monthly metrics and report | Working, entered by hand; missing values show N/D | `apps/reports/` |
| Notifications, in the app and by email | Working; production email needs an SMTP account | `apps/notifications/` |
| Contracts, SaaS billing, AI engines, automations | **Not built.** Specified only. | specs/modules/ |

Who can do what, use case by use case, is in
[specs/product/03-use-cases-by-role.md](specs/product/03-use-cases-by-role.md). The tests read that file.

---

## Tech stack

| Layer | Choice | Why |
| --- | --- | --- |
| Language | Python 3.12 | Readable, widely known, good libraries. |
| Web framework | Django 5.2 (LTS) | Auth, admin, forms, migrations and security defaults included. |
| Database | PostgreSQL 17 (primary, plus an optional read-only replica) | Decision D-04, changed on 2026-11-16 at the owner's request, pending Beatriz's confirmation. MySQL was removed. See [docs/deployment.md](docs/deployment.md). |
| Static files | WhiteNoise | Serves static files from the app itself, so the serverless deployment needs no extra storage. |
| Hosting | Vercel (Python runtime) | Git-based deploys and previews. |
| Tests | Django's test runner | Built in. No extra framework to learn. |
| Lint | Ruff | One fast tool for style and common bugs. |

The architecture (hexagonal core with DDD for the content lifecycle) is explained in
[docs/architecture.md](docs/architecture.md). It also lists the alternatives we
considered and why we did not choose them.

---

## Project layout

The root holds only what the tools expect there. Everything else is grouped:

```text
proj-beatriz/
├── manage.py               Django command entry point
├── README.md, CLAUDE.md    this guide, and the instructions for the AI assistant
├── docker-compose.yml      local PostgreSQL and Mailpit
├── vercel.json             Vercel routing (every request goes to api/)
├── requirements*.txt       production and development dependencies
├── ruff.toml               lint rules
├── .env.example            list of environment variables (copy to .env)
│
├── apps/                   the system's contexts (each one is a Django app)
│   ├── accounts/           users, organizations, roles, team, MFA, sign-in
│   ├── clients/            clients, briefing, brand library (links)
│   ├── production/         content lifecycle (hexagonal core with DDD)
│   │   ├── domain/         business rules in plain Python (no Django)
│   │   ├── application/    use cases and port interfaces
│   │   └── adapters/       Django implementation of the ports
│   ├── portal/             client portal (approvals, calendar, results, files)
│   ├── crm/                leads and proposals (manual)
│   ├── reports/            monthly metrics (manual, N/D when missing)
│   ├── tasks/              tasks and the agenda
│   ├── finance/            the agency's money (owner only)
│   ├── boosts/             paid boosts ledger (manual)
│   ├── onboarding/         onboarding and offboarding steps
│   ├── holidays/           holiday calendars
│   ├── notifications/      in-app and email notifications
│   ├── transfer/           copies clients to another instance (API and command, off by default)
│   └── core/               shared base: errors, enums, actor, audit log, HTTP helpers
│
├── config/                 Django settings, URLs and WSGI entry point
├── api/                    Vercel entry point (exposes the WSGI app)
├── web/                    what the browser receives
│   ├── templates/          HTML templates
│   ├── static/             CSS and other static files
│   └── locale/             Portuguese (pt-BR) translations
│
├── docs/                   architecture, phase 1 decisions, technical debt, deployment
├── specs/                  product specifications (the source of truth for behavior)
├── scripts/                maintenance scripts (translations)
```

## Getting started (local)

You need Python 3.12 and, to run the app with real data, a PostgreSQL 16+ server (see
[Database](#database-postgresql)). The tests do not need a server.

### 1. Create the virtual environment and install dependencies

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

```bash
# macOS / Linux / Git Bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

### 2. Set the environment variables

For local work, put the variables in a file named `.env` in the project root.
Copy `.env.example` to `.env` and fill it in. The settings load it automatically,
and variables already set in your shell take priority. The file is git-ignored.
The full list is in [Configuration reference](#configuration-reference).

The values for the Docker database are already in the example:
`POSTGRES_HOST=127.0.0.1`, `POSTGRES_USER=conceito`, `POSTGRES_PASSWORD=conceito-local-only`.
If you see `password authentication failed for user`, the `POSTGRES_USER` variable
is missing: the driver then falls back to your operating system user.

```powershell
# Windows PowerShell (for local development)
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(50))"
$env:DJANGO_DEBUG = "True"
```

```bash
# macOS / Linux / Git Bash
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
export DJANGO_DEBUG=True
```

Keep the generated key the same while you develop, or your sessions reset.

### 3. Run the development server

This needs the PostgreSQL database to exist and have its tables (see [Database](#database-postgresql)).

```bash
python manage.py runserver
```

Open <http://127.0.0.1:8080/accounts/login/>.

The public introduction is at `/`, with separate paths for existing users and
prospective clients. The workspace dashboard is at `/dashboard/`. The public
`/contact/` form prepares an email draft addressed to `CONTACT_EMAIL`; the visitor
reviews and sends it from their own email app. It does not create an account or
send email from the server.

We use port **8080** locally. On some Windows machines port 8000 is blocked
(`Error: You don't have permission to access that port.`) because another program
holds it. To pick a different port, run for example `python manage.py runserver 8090`.

---

## Running the tests

```bash
python manage.py test --settings=config.settings.test
python -m ruff check .
```

The test settings use SQLite in memory, so the tests never touch PostgreSQL. The
suite runs in a few seconds. Test layers:

| Folder | What it checks | Database? |
| --- | --- | --- |
| `apps/production/tests/domain/` | The lifecycle rules, approvals, scheduling, failures, policy | No |
| `apps/production/tests/application/` | Permissions, scope, audit and transactions, with in-memory fakes | No |
| `apps/production/tests/adapters/` | Saving and loading the aggregate through real tables | Yes |
| `apps/production/tests/test_views.py`, `apps/portal/tests/` | Full HTTP flows, 403/404 rules, data hidden from clients | Yes |
| `apps/production/tests/test_queries.py` | The read side agrees with the domain policy | Yes |
| `apps/accounts/tests/`, `apps/clients/tests/`, `apps/core/tests/` | Role matrix, sessions, client scope, actors | Yes |

Browser tests of the main flows (approval, board drag, forms, phone width) are in `e2e/`. They need
`requirements-dev.txt` and, once, `playwright install chromium`:

```bash
python manage.py test e2e --pattern="flow_*.py" --settings=config.settings.e2e
```

Run one test module while developing:

```bash
python manage.py test production.tests.domain --settings=config.settings.test
```

---

## Database (PostgreSQL)

The database engine is PostgreSQL. Production uses a read/write connection and an
optional read-only one (see [docs/deployment.md](docs/deployment.md)).

### Local PostgreSQL with Docker (recommended)

`docker-compose.yml` starts PostgreSQL 17 on `127.0.0.1:5432`. Data is kept in a
Docker volume. The passwords are for your machine only.

```bash
docker compose up -d --wait        # start PostgreSQL and wait until it is healthy
docker compose ps                  # should show "healthy"
```

With no `DATABASE_URL_READWRITE` set, the app uses this container. The defaults match
the Docker file, so only the `POSTGRES_*` variables in `.env` need changing if you
changed them there.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Run the test suite against PostgreSQL instead of SQLite (Django creates and drops a
`test_conceito_os` database; your data is not touched):

```bash
TEST_DATABASE=postgres python manage.py test --settings=config.settings.test
```

Stop or reset the database:

```bash
docker compose down        # stop, keep the data
docker compose down -v     # stop and delete all local data (then run migrate again)
```

### First administrator

The administrator is created with a command, not by hand. The email and password
come from the `INITIAL_ADMIN_*` values in your `.env` file, so the password is
never written in the code:

```bash
python manage.py create_initial_admin
```

It is safe to run again: it does not duplicate the user or the organization. It
creates the account as a superuser (for `/admin/`) and makes the user the owner of
the default organization, so the same login works in the app. Sign in with the
email address on the login page.

No password is set by the command. The administrator gets an activation email and sets
their own password from the link (valid 7 days, single use).

### Email (SMTP) and password recovery

The app sends two kinds of email: a **welcome** message when a user is created, and
the **password reset** link from "Forgot your password?". Locally they go to the
Mailpit container, which catches them. Nothing leaves your machine.

Open the inbox at <http://127.0.0.1:8025> after you create the admin or request a reset.

The SMTP settings are the `EMAIL_*` variables in the [configuration reference](#configuration-reference).
The welcome email is written in Portuguese (pt-BR); change `WELCOME_EMAIL_LANGUAGE`
in `apps/accounts/emails.py` to change it. Password reset emails follow the language
the person is browsing in.

### Your own PostgreSQL server

Set `DATABASE_URL_READWRITE` (and optionally `DATABASE_URL_READONLY`) in `.env`, then run
`python manage.py migrate` and `python manage.py createsuperuser`. The `.env.example`
file shows the format.

Migrations are already generated in each app's `migrations/` folder. Run `python manage.py showmigrations` to see them. When you change a
model, run `python manage.py makemigrations <app>` and review the file before
committing it.

---

## Deployment (Vercel)

Full step-by-step guide: [docs/deployment.md](docs/deployment.md).

In short:

1. Push the repository and import it in Vercel (framework preset **Other**).
2. Set the environment variables in the Vercel project (Production).
3. Run `python manage.py migrate` **once from your machine** against the production
   database. Vercel does not run migrations.
4. Create the first owner in the Django admin and add clients and memberships.

---

## Configuration reference

All configuration comes from environment variables. See `config/settings/base.py`.

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes | none | Signing key. Django refuses to start without it. |
| `MFA_ENCRYPTION_KEY` | Yes in production | derived from the secret key locally | Fernet key that encrypts the authenticator secrets in the database. Losing it locks MFA users out. Generate: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. |
| `DJANGO_DEBUG` | No | `False` | `True` only on your machine. |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | Comma-separated host names. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | No | empty | Comma-separated `https://` origins for production. |
| `DATABASE_URL_READWRITE` | Production | (none) | PostgreSQL primary connection string. Without it the local Docker PostgreSQL is used. |
| `DATABASE_URL_READONLY` | No | (none) | Read-only connection (replica or SELECT-only role) for lists, counts and reports. |
| `DB_CONN_MAX_AGE` | No | `0` | Database connection reuse, in seconds. Keep 0 on Vercel. |
| `EMAIL_HOST` | No | `127.0.0.1` | SMTP server. Locally the Mailpit container. |
| `EMAIL_PORT` | No | `1025` | SMTP port. |
| `EMAIL_HOST_USER` | Production | empty | SMTP login, if the provider needs one. |
| `EMAIL_HOST_PASSWORD` | Production | empty | SMTP password. Mark as sensitive. |
| `EMAIL_USE_TLS` | No | `False` | Set `True` for most providers on port 587. |
| `EMAIL_USE_SSL` | No | `False` | Set `True` for port 465. |
| `DEFAULT_FROM_EMAIL` | No | `Conceito OS <no-reply@conceito.com.br>` | Sender address. |
| `SITE_URL` | No | `http://127.0.0.1:8080` | Public address of the site, used in email links. |
| `INITIAL_ADMIN_EMAIL` | For the admin command | empty | Email of the first administrator. |
| `INITIAL_ADMIN_NAME` | No | `Administrador` | Display name. |
| `INITIAL_ADMIN_ORGANIZATION` | No | `Conceito Co` | Organization the admin owns. |
| `DATA_TRANSFER_ENABLED`, `DATA_TRANSFER_TOKEN`, `DATA_TRANSFER_ORGANIZATION` | Only to copy clients | off, empty, empty | Opens the API that copies clients to another instance. See [docs/deployment.md](docs/deployment.md#9-copy-clients-to-another-instance). |

---

## Language

The interface is available in **English** and **Português (Brasil)**. Each
visitor picks the language with the selector at the top of every page. The
choice is stored in a cookie for that browser, so it stays until they change it.

How it works:

- Source text in the code and templates is English. Django's translation system
  (`gettext`) turns it into Portuguese using `web/locale/pt_BR/LC_MESSAGES/django.po`.
- Business rule messages (for example "Cannot change from 'Published' to 'Draft'.")
  are raised by the domain in English and translated at the web edge
  (`apps/core/http.py`), so the domain never depends on Django.
- Enum labels (stages, roles, formats) are translated when they are displayed.

To change or add a translation:

1. Wrap new text with `{% trans "..." %}` in a template, or `gettext("...")` in Python.
2. Add the English text as `msgid` and the Portuguese as `msgstr` in
   `web/locale/pt_BR/LC_MESSAGES/django.po`.
3. Compile the catalog. This uses a pure Python script, so no GNU gettext tools are needed:

   ```bash
   python scripts/compile_translations.py
   ```

The test suite fails if an entry in the Portuguese catalog has no translation.
A string that is missing from the catalog altogether is not caught by a test, so
check the Portuguese screen after adding text. Dates and numbers follow the
selected language automatically.

## How we work

- **Specs first.** Behavior is defined in [specs/](specs/README.md). A change to a
  rule starts with the spec, then the code, then the tests. The spec keeps a
  changelog and an "Evidence" section that names the tests proving each rule.
- **Rules live in the domain.** `apps/production/domain/` has no Django imports. Views
  never change a content state directly; they call `ContentService`.
- **Every rule has a test that describes a situation**, such as "a freelancer
  cannot approve their own piece" or "a client cannot see another brand's piece".
- **Lint before you commit:** `python -m ruff check .`
- **Read the guides** before a large change: [docs/architecture.md](docs/architecture.md)
  has a recipe for adding a feature.

Working with Claude Code in this repository: `CLAUDE.md` and `.claude/rules/`
describe the rules the assistant follows (spec-driven, no invented requirements,
architecture boundaries).

---

## Known limitations

These are known gaps, not bugs. They are tracked in the specs.

- **One database until go-live.** Local and Vercel share it for now (D-96); a separate production database comes before the first real agency ([deployment guide](docs/deployment.md)).
- **Publishing is manual.** Scheduling marks the intent; a person publishes and marks it published. Automatic publishing needs the Meta and TikTok integrations ([spec](specs/modules/social-integrations.md)).
- **No file uploads.** Media is a link. Storage on Vercel needs an external service (decision pending).
- **Two-step sign-in is optional.** Each person can turn it on under Security. Making it mandatory for owners waits for the decision recorded as D-17.
- **Alerts for failures go to the logs only.** Paging a person needs an external service.
- **Invitation emails are in Portuguese.** The invited person has not chosen a language yet; every later email follows their choice.
- **Dark mode** follows the system setting and can be changed in the person menu.
  There is no dedicated tablet layout (see the design system spec).

---

## Documentation map

| Document | What it is for |
| --- | --- |
| [specs/README.md](specs/README.md) | Product specifications: what the product must do, with requirement IDs. Start here for the product. |
| [specs/PROCESS.md](specs/PROCESS.md) | How to keep the specs and the code in sync. |
| [specs/planning/roadmap.md](specs/planning/roadmap.md) | Phases and build order. |
| [specs/planning/risks-open-decisions.md](specs/planning/risks-open-decisions.md) | Open decisions waiting for the product owner. |
| [docs/architecture.md](docs/architecture.md) | How the code is organized, why, and the alternatives we rejected. |
| [docs/phase-1-decisions.md](docs/phase-1-decisions.md) | Every decision taken for the Phase 1 MVP, with its reason and where it lives in the code. |
| [docs/technical-debt.md](docs/technical-debt.md) | What the full specification needs and the code does not do yet, by priority. |
| [docs/deployment.md](docs/deployment.md) | Vercel and PostgreSQL setup, step by step. |
| [CLAUDE.md](CLAUDE.md) | Instructions for the AI assistant working in this repository. |

---

## Glossary

| Term | Meaning |
| --- | --- |
| Organization / agency | The company using the platform. All data belongs to one organization. |
| Client | A brand served by the agency. Not the platform's subscriber. |
| Content / piece | One post or video for a client. Its text is kept in versions. |
| Version | A saved state of a piece's text and media. |
| Approval | A decision (internal or client) tied to the version that was reviewed. |
| Internal review | The agency checks the piece before the client sees it. |
| Client review | The client approves or asks for changes in the portal. |
| Scheduled / published / failed | Publishing states. A failure is never shown as published. |
| N/D | Data not available. Shown instead of an invented number. |
