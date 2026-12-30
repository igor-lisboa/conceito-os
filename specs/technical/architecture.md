---
id: arc
status: partially-implemented
phase: all
version: 1.8
updated: 2026-12-30
---

# Technical architecture

## Decided stack (updated 2026-11-01)

The product owner chose this stack. It supersedes the suggestion from the source spec, which stays below for reference.

| Layer | Decision | Notes |
| --- | --- | --- |
| Backend | Python 3.12, Django 5.2 LTS | See [docs/architecture.md](../../docs/architecture.md) for the reasons and the rejected alternatives. |
| Architecture | Hexagonal (ports and adapters) with DDD tactical patterns in the `production` context; simple services in `clients` and `accounts` | Rules for each context are in section "Layering" below. |
| Database | PostgreSQL 17: a read/write primary and an optional read-only replica (psycopg). MySQL was removed on 2026-11-16. D-04 changed at the owner's request, pending Beatriz's confirmation. |
| Frontend | Server-rendered Django templates, responsive CSS | A separate SPA is deferred until an API or native app needs it. Next.js from the source spec is not used now. |
| Static files | WhiteNoise | Served from the app folders; no separate storage. |
| Hosting | Vercel, Python serverless runtime, `api/index.py` entry point | Migrations run from the developer machine, not in Vercel. No file storage on the platform. |
| Real time | Polling by default; an optional websocket mode needs another host | See ARC-017 to ARC-019 (D-64). Vercel does not keep websocket connections open. |
| Tests | Django test runner. SQLite in memory by default; PostgreSQL in Docker with TEST_DATABASE=postgres. | The suite passes on SQLite and PostgreSQL. |

## Layering (ARC-010..ARC-016)

- **ARC-010** The domain of each context with business rules (`apps/production/domain/`) MUST NOT import Django, the database, the clock or request data.
- **ARC-011** Use cases (`apps/production/application/`) depend on domain code and on port interfaces, not on Django adapters.
- **ARC-012** Adapters implement ports and are the only place that imports Django models for those rules (`apps/production/adapters/`, `apps/core/audit.py`).
- **ARC-013** Web views call use cases and never change a state or create an approval directly.
- **ARC-014** The composition root (`apps/production/composition.py`) is the only place that wires real adapters into use cases.
- **ARC-015** Read-side lists may query the ORM directly. A test MUST check that the read filter agrees with the domain policy.
- **ARC-016** A context may stay in the simple style (Django models and service functions) while its rules are few. Moving it to the hexagonal style is required when it gains a state machine or approvals.

## Real time and settings (ARC-017..ARC-020)

Decided 2026-12-15 (D-64, answer 13A by Igor Lisboa; G-12 and G-14 Claude's calls; pending Beatriz's confirmation).

- **ARC-017** The chats and the approval progress MUST refresh by polling every `REALTIME_POLL_SECONDS` seconds (default 5, PROPOSAL). A poll MUST pass the same backend authorization as the page it serves (SEC-017, SEC-020). The board refreshes on load only.
- **ARC-018** When `REALTIME_POLL_SECONDS` is 0, the browser MUST try a websocket connection first. This needs an ASGI, websocket-capable host other than Vercel, or a separate small service; choosing it is a hosting task in the [delivery plan](../planning/delivery-plan.md). Until such a host exists, 0 always falls back (ARC-019). *Not built (checked 2026-12-30): there is no websocket code; 0 turns the refresh off. It waits for DLV-098.*
- **ARC-019** If the websocket cannot be opened, or drops, the browser MUST fall back to polling every 5 seconds, and the fallback MUST be logged on the server (one structured log line per page load, PROPOSAL; ARC-006). *Not built (checked 2026-12-30): it comes with ARC-018 (DLV-098).*
- **ARC-020** These settings come from environment variables only (ARC-004); the phone number is never written in the code:
  - `REALTIME_POLL_SECONDS`: a whole number, 0 or more; default 5. An invalid value uses the default and raises a system check warning (PROPOSAL).
  - `SUPPORT_WHATSAPP_NUMBER`: digits with the country code. The team's WhatsApp support button opens `https://wa.me/<number>` in a new tab and is hidden when the variable is empty (D-66, G-14). The initial value is set in the hosting settings.

## Requirements (from the source spec)

- **ARC-021** The client transfer API is configured by `DATA_TRANSFER_ENABLED` (default false), `DATA_TRANSFER_TOKEN` and `DATA_TRANSFER_ORGANIZATION` ([DTR-009, DTR-010](../modules/data-transfer.md)).
- **ARC-001** Centralized authorization on the backend; the frontend is never the barrier.
- **ARC-002** Segregation by `organization_id` in every business table.
- **ARC-003** Idempotent jobs; authenticated, idempotent webhooks.
- **ARC-004** Separate environments; secrets outside code and the browser (environment variables only).
- **ARC-005** Versioned migrations; backups with **tested restore** (not yet done: no database).
- **ARC-006** Observability: structured logs, metrics, alerts on job and integration failures (not yet done).
- **ARC-007** AI behind an internal interface (swap provider without touching modules), recording cost per task (built 2026-12-30 with a simulated provider: `apps/ai/providers.py`, D-214).
- **ARC-008** Abstract social-network layer (Instagram/TikTok as implementations) (not built).
- **ARC-009** All business rules (state transitions, permissions, suspension) live server-side in one place, testable without the UI. Met for content and permissions; billing not built.

## Evidence

- Layering: `apps/production/tests/domain/` (no database), `apps/production/tests/application/` (fakes), `apps/production/tests/test_queries.py`.
- Deployment entry and settings: `api/index.py`, `vercel.json`, `config/settings/base.py`, [docs/deployment.md](../../docs/deployment.md).

## Open decisions

- SocialMind simplification decided 2026-12-15: D-64, D-66 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- Websocket host for `REALTIME_POLL_SECONDS=0` (ARC-018): not chosen.
- D-05 Queue (own vs n8n) for jobs; D-06 AI provider; hosting of media (storage service) and video processing.

## Original suggestion (reference only)

| Layer | Suggestion from the source spec |
| --- | --- |
| Frontend | Next.js, TypeScript, React, Tailwind, accessible components |
| Backend | API/services with centralized authorization, business rules, queues, AI integration |
| Database | PostgreSQL, possibly Supabase; migrations, indexes, RLS, backup and **tested** restore |
| Media | Private object storage, short-lived URLs, versioning, quotas; video compression/processing |
| AI | Provider-agnostic layer; per-client knowledge retrieval; cost per task; limits; logs |
| Jobs | Scheduling, queues, idempotent retries, dead-letter queue; n8n optional for peripheral integrations |
| Social networks | OAuth, official Meta/TikTok connectors, secure token revocation and renewal |
| Infra | dev/staging/production, CI/CD, tests, monitoring, secure credential management |
