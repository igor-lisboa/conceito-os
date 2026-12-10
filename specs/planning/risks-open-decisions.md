---
id: rsk
status: draft
phase: all
version: 1.15
updated: 2026-12-10
---

# Risks and open decisions

Claude does NOT decide items on this list without approval from Beatriz (product owner). It proposes options with a recommendation. When a decision is made, move it to "Decided" with date and outcome, and update the affected specs.

## Risks

| Topic | Risk |
| --- | --- |
| Instagram/TikTok APIs | App approval, scopes, quotas, account types, metric and publishing limits |
| Trend monitoring | Uneven coverage, collection limits, vendor licenses |
| AI | Cost per operation, errors, transparency, review, data isolation |
| Data protection | LGPD, contracts, legal bases, retention, incidents |
| Video files | Storage, compression, processing, bandwidth, cost |
| Multi-company SaaS | Isolation, billing, quotas, support, abuse |
| Visual identity | Symbol vectorization, final tokens, accessibility (palette fails contrast as text, see [design system](../ux/design-system.md)) |
| Contracts and billing | Legal review, integrations, applicable law |
| Prioritization | Development capacity, maintenance, real feedback from the agency |
| Scope | The full vision is very large for a first build; MVP discipline is the main schedule risk |

## Open decisions

| # | Decision | Where | Initial recommendation |
| --- | --- | --- | --- |
| D-48 | Client approval rule: who must approve | 2026-12-09 | Raised by Igor Lisboa: each client has a contact email and several people who approve. Answers by Igor Lisboa: (2B) a piece cannot be sent to client review until at least one person can approve it; (3B) the client people who have not approved get one message per new count; (4A) default 'any one person'; (5) 'minimum' takes 0 (approval not required) up to the number of people with access right now, negatives refused. Second round, answers by Igor Lisboa: rule accepted as built (A), and the portal shows counts only (POR-011). Built per PRO-022, NTF-011, POR-011, CLI-010, CLI-012. Pending Beatriz's confirmation. |
| D-49 | Platform admin company view across companies | 2026-12-10 | Requested by Igor Lisboa. **Answered by Igor Lisboa on 2026-12-10:** a platform administrator can open any company and sees and does everything in it (owner level); owners cannot create companies; an owner may belong to several companies. **Answers to the follow-up questions (2026-12-10):** option A, keep the company view as built; option A, no time limit beyond the session timeout; option A, no notification to members (the audit log is the record); plus an all-companies overview of how each company uses the platform (AUTH-031, counts and dates only). **Built as AUTH-030 and AUTH-031.** This changes the wall for the platform administrator (SEC-017; AUTH-029 previously said the administrator could not see company data). Pending Beatriz's confirmation of the change to SEC-017 and AUTH-029. |
| D-50 | Planned date lock: which states lock it | 2026-12-10 | Found while documenting PRO-023; the code locked the date earlier than PRO-016. Igor Lisboa first answered option B (lock after client review), then **superseded the answer on 2026-12-10 by D-51** (open item 2): the date can change until the piece is published, with a confirmation when the client already approved. The option-B lock is no longer built. Pending Beatriz's confirmation of D-51. |
| D-51 | Changes after client approval, planned date, text and undo publication | 2026-12-10 | Requested by Igor Lisboa. **Answers by Igor Lisboa on 2026-12-10:** (2) the planned date and the text can change while the piece is not published; if the client already approved, the change asks the person to confirm and the confirmation removes the approval (PRO-024, PRO-016); (3A) after publication, undo the publication with a reason, and no change while published (PRO-025). Built: `apps/production/domain/content.py`, `apps/production/views.py`, the piece page and calendar; tests in `apps/production/tests/test_planned_date_lock_and_edits.py`. **For Beatriz to confirm:** (a) whether text edits also ask for confirmation (assumed yes, open item 6); (b) whether a scheduled piece must be unscheduled before its date changes (open item 7, assumed yes); (c) whether the undo-publication action needs a reason and the schedule permission (open items 8 and 9, assumed yes); (d) the edge case from D-50: a client decision recorded during an earlier review is still removed only by a later edit. Pending Beatriz. |
| D-37 | Dashboard formulas and attention criteria | 2026-12-01 | Answer 6A: define them now. Needed from Beatriz: growth formula (reach vs previous period?), productivity formula (what percentage?), criteria for "Ação necessária" and "Atenção", and whether Mia Insights is generated daily. Until then: `N/D` and demo labels. |
| D-36a | Mia mapping for the four remaining engines | 2026-12-01 | Answer 9B by Igor Lisboa: keep Conceito DNA, Pulse, Trends and Updates as modules under Mia, with their current names. Pending Beatriz's confirmation. |
| D-39 | Paid boosts ("Impulsionamentos") and feed simulator | 2026-12-01 | Answer 10B by Igor Lisboa: leave both out of the roadmap. Pending Beatriz's confirmation. |
| D-40 | "Assim não" feedback | 2026-12-01 | Answer 11B by Igor Lisboa: no change until Beatriz explains what to change. |
| D-42 | Meaning of "10 expected users" | 2026-12-01 | Answer 13 by Igor Lisboa: both A and B (10 concurrent users and 10 active users per organization). Pending Beatriz's confirmation; the load-test sizing (NFR-031/032) must be re-checked against the combined meaning. |
| D-43 | Idle sign-out period | 2026-12-01 | Answer 14 by Igor Lisboa: 8 hours by default, configurable. Pending Beatriz's confirmation. |
| D-44 | AI budget and trend sources | 2026-12-01 | Answer 15 by Igor Lisboa: deferred to the next phase. Ambiguous: "next phase" after MVP is P2, but AI engines are P2/P3; to confirm. |
| D-45 | Legal bases before real personal data | 2026-12-01 | Answer 16 by Igor Lisboa: B, no lawyer gate. **Flag:** this conflicts with D-17 (lawyer confirms bases before real personal data). Kept open until Beatriz confirms the change; D-17 stays binding. |
| D-37 | Dashboard formulas and attention criteria | 2026-12-01 | Answers by Igor Lisboa: 8a growth card removed from the plan and moved to next phase; 8b productivity = share of planned content published on the planned date; 8c "Ação necessária" / "Atenção" by rules with thresholds (N days, X% drop), **thresholds still to be supplied by Beatriz**; 8d Mia Insights generated when the dashboard loads, cached for the day. Pending Beatriz's confirmation. |
| D-41 | Earlier answers pending Beatriz's confirmation | 2026-12-01 | Answers by Igor Lisboa: 12a D-09 grace period 3 days, **configurable by environment variable**; 12b D-11 **one invoices table with a type field** (flag: conflicts with the rule that the two financial contexts stay separate; needs Beatriz's confirmation); 12c D-19 fixed technical states, labels renameable (for now); 12d D-23 dark palette derived from the MídiaOS candidate; 12e D-25 assume and build, swappable; 12f PRO-003 **step editor on phones now** (flag: changes MVP scope and reverses the earlier single-page decision; roadmap and production-approval spec must be updated); 12g D-32 to D-38 confirmed. Pending Beatriz's confirmation. |
| D-47 | Who creates organizations (companies) and their first owner | 2026-12-09 | Answered by Igor Lisboa: option A (platform admins only), built (AUTH-029). Pending Beatriz's confirmation. Raised by Igor Lisboa: the platform admin should create companies and users and switch between them. Options: (A) platform administrators only create an organization and name its first owner by email; owners then manage their own team (recommended: keeps the client wall simple and the platform in control); (B) any owner can create another organization, which needs billing (P4) first. Answered by Igor Lisboa on 2026-12-09: option A. Built as a platform-admin screen (AUTH-029, `/organizations/new/`); the admin is not made a member. Pending Beatriz's confirmation. SEC-010 applies: the platform admin must not read a company's private data without an explicit, audited reason. |

## Decided

| # | Decision | Date | Outcome |
| --- | --- | --- | --- |
| D-32 | Product name | 2026-12-01 | Answer 1B by Igor Lisboa: rename everything to **MídiaOS** (UI, emails, titles, logo). Pending Beatriz's confirmation. Applied 2026-12-02 in the UI, wordmark, emails, translations and tests. Not changed: `.env` files, the sender domain `conceito.com.br`, docs and the `.claude` skills, which still say Conceito OS. |
| D-33 | Visual identity | 2026-12-01 | Answer 2B by Igor Lisboa: adopt the **MídiaOS** direction (candidate palette in [design system](../ux/design-system.md)). Light and dark colour tokens applied in code on 2026-12-02. Pending Beatriz's confirmation. The "bea. MÍDIA" agency brand is not covered by this answer. |
| D-34 | Font pair | 2026-12-01 | Answer 3A by Igor Lisboa: Plus Jakarta Sans + Inter, self-hosted (follows D-15). Pending Beatriz's confirmation. |
| D-35 | Sidebar items | 2026-12-01 | Answer 4A by Igor Lisboa: 12 mockup items; CRM and Biblioteca live under Clientes; Automações stays out until P3. Paid boosts and feed simulator need a description before any module. Pending Beatriz's confirmation. |
| D-36 | Mia | 2026-12-01 | Answer 5B by Igor Lisboa: engines are renamed to Mia capabilities. Lab and Radar match by name; mapping for DNA, Pulse, Trends and Updates is open (see Open items below). Pending Beatriz's confirmation. |
| D-37 | Dashboard formulas | 2026-12-01 | Answer 6A by Igor Lisboa: formulas and attention criteria to be defined now. Definitions not yet supplied; see Open items below. |
| D-38 | Financeiro visibility | 2026-12-01 | Answer 7A by Igor Lisboa: owner/admin only; account managers' finance access becomes "No". Permission change not yet applied in code. Pending Beatriz's confirmation. |
| D-04 | Database engine | 2026-11-16 | PostgreSQL only. MySQL removed at the owner's request (Igor Lisboa): read/write primary, optional read-only replica, local Docker PostgreSQL 17 for development and tests. Pending Beatriz's confirmation. Was: MySQL 8 (2026-11-01, Beatriz). |
| — | Backend framework | 2026-11-01 | Django 5.2 LTS (product owner). See [docs/architecture.md](../../docs/architecture.md). |
| — | Architecture of the content context | 2026-11-01 | Hexagonal + DDD tactical patterns in `production`; simple services in `clients` and `accounts`. |
| — | Hosting | 2026-11-01 | Vercel Python runtime; migrations run from the developer machine. |
| — | URL routes in English | 2026-11-04 | Requested by Igor Lisboa; replaces the pt-BR routes of the source spec (`/clientes` becomes `/clients`). Route names in code were already English. Pending confirmation by Beatriz (product owner). |
| — | Frontend | 2026-11-01 | Server-rendered templates for now; SPA deferred. |
| D-01 | Scope of CRM, proposals and reports in the MVP | 2026-11-16 | Minimal manual version in the MVP (answer 15A). Phase 2 details to be added to the spec: PDF, automation, proposal detail. |
| D-02 | Desktop sidebar items | 2026-11-16 | One unified list (16A). |
| D-03 | Mobile bottom bar | 2026-11-16 | Home · Clients · Calendar · Tasks · More (17A). |
| D-05 | Job queue (Phase 3) | 2026-11-16 | Answer 12A: our own queue for core work; n8n only for side tasks. Phase 3. |
| D-06 | AI provider (Phase 3) | 2026-11-16 | Provider-agnostic layer (19A). The product owner plans to build an LLM in-house later, so the layer must allow it. |
| D-07 | Contract e-signature (Phase 2) | 2026-11-16 | Upload a signed PDF by hand (20B). |
| D-08 | SaaS payment gateway (Phase 4) | 2026-11-16 | Decide in Phase 4 (21C). |
| D-09 | Grace period after non-payment (Phase 4) | 2026-11-16 | 3 days by default, configurable per plan (22A, with the configurable option). Confirm the exact default. |
| D-10 | Scheduled posts during suspension (Phase 4) | 2026-11-16 | Cancel scheduled posts, with alerts (23C). |
| D-11 | Invoices table (Phase 2) | 2026-11-16 | Answer 8A: two tables, one for the agency and one for the platform. Phase 2. |
| D-12 | "Analyzed" as state or flag | 2026-11-16 | Flag (25A). |
| D-13 | Prospecting and trend sources | 2026-11-16 | Official or licensed sources only (26A). |
| D-14 | Logo design pipeline | 2026-11-16 | Human designer with an integrated tool (27A). |
| D-15 | Font licensing | 2026-11-16 | Google Fonts, self-hosted (28A). |
| D-16 | CRM permission flags ("if permitted") | 2026-11-16 | Owners set a permission flag per person (4B). Built 2026-11-16: account managers manage CRM only when an owner grants it; existing account managers keep it. |
| D-18 | Validate novelty claims before marketing | 2026-11-16 | Test with real users first (29A). |
| D-19 | Configurable production stages | 2026-11-16 | Answer 9A: fixed technical states; agencies may rename the labels only. |
| D-20 | Job function to role mapping | 2026-11-16 | Map to existing roles plus flags (31A). |
| D-21 | Client approval required | 2026-11-16 | Per client, on by default (9A). |
| D-23 | Dark mode timing | 2026-11-16 | Answer 10B: dark mode ships with the MVP. Built with a PROPOSAL palette (contrast tested); the designer confirms the colours. |
| D-25 | Social network capabilities before Phase 2 | 2026-11-16 | Answer 11B: assume and build, keeping the integration swappable. No spike first. |
| D-24 | Languages beyond pt-BR | 2026-11-01 | English and pt-BR only (decided earlier). |
| D-26 | Date change after client approval | 2026-11-02 | Confirmed by the product owner: no re-approval flow. |
| D-27 | Planned date lock and reason | 2026-11-02 | Confirmed by the product owner: reason required; locked from client review, scheduled and published. |
| D-28 | Board drag moves | 2026-11-02 | Confirmed by the product owner: the four manual moves only. |
| D-29 | Phone layout (filters, editor) | 2026-11-02 | Confirmed by the product owner. Reversed for the editor by PRO-003 below, pending confirmation. |
| D-30 | Comment edit, delete and re-notification | 2026-11-16 | Author only (2A). An edit notifies people mentioned for the first time (3B). Implemented. |
| D-31 | Who is notified about a mention | 2026-11-16 | Only internal members who can open the piece (1A). Implemented; client-role members never notified. |
| TD-S5 | Sign in with username | 2026-11-16 | Email only (12A). Implemented; usernames no longer sign in. |
| CRM-001 | Lead pipeline stages | 2026-11-16 | Keep the five stages: new, contacted, meeting, won, lost (13A). Spec wording to be fixed. |
| PRO-003 | Mobile piece editor | 2026-11-16 | Answer 2A: single page on phones for the MVP (confirmed D-29). The step-by-step editor is Phase 2. |
| CAL-001 | Campaign filter on the calendar | 2026-11-16 | Add a campaign entity now (10A). Built 2026-11-16. |
| PD-46 | Dragging scheduled pieces | 2026-11-16 | Answer 1A: keep the lock (confirmed D-27). Nothing to build. Note 2026-12-10: the planned-date lock after client review is superseded by D-51 (PRO-016); scheduled pieces stay locked. |
| D-22 | Numeric non-functional targets | 2026-11-16 | Approved as proposed (2026-11-16). Expected users: 10 (answer 4); the load test runs at twice that. Confirm the meaning of "10". |
| D-17 | Legal basis per data type | 2026-11-16 | Answer 3A: the suggested bases in docs/data-types.md are adopted. The lawyer confirms them before real personal data is used. |
| TD-S6 | Manual publication | 2026-11-16 | Answer 7A: a manual publication always keeps the link as proof. Built. |
| TD-S7 | Row-level security | 2026-11-16 | Answer 5A: keep the application-level rule, covered by tests. Accepted. |
| TD-S8 | Session limits | 2026-11-16 | Answer 6A: sign out after a period without activity (8 hours is a PROPOSAL, to confirm). Built. |
