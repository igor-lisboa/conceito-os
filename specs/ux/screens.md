---
id: scr
status: draft
phase: all
version: 1.6
updated: 2026-12-09
---

# Screen inventory and behavior

**Convention (SCR-001):** every page implements empty, loading, success, recoverable-error and forbidden states. Actions that change sensitive data are audited. Filters live in the URL when possible. Breadcrumbs on desktop. Back preserves context. On mobile: step-by-step flows and reduced menus. Cards without a real action are not enough.

Routes are user-facing and are in English. The source spec used pt-BR paths; they were changed on 2026-11-04 (see [CHANGELOG](../CHANGELOG.md)). Names below are the target paths.

## Inventory

| Route | Main elements and actions | Phase |
| --- | --- | --- |
| `/` | Public introduction, clearly illustrative product preview, feature list and separate existing-user / prospective-client entry paths (NAV-015) | MVP |
| `/contact/` | Required inquiry fields, validation errors preserving answers, prepared mailto draft, direct email and answer fallback (NAV-016) | MVP |
| `/login`, `/accounts/password/reset` | Sign in, password reset, session protection, accept invitation; failure never reveals whether an account exists | MVP |
| `/accounts/account/` | Name, email, password and two-step sign-in on one page (AUTH-025). Emails follow the website language (NTF-010) | MVP |
| `/accounts/team/:id/edit/` | Owner edits role, CRM access and clients of one person (AUTH-027) | MVP |
| `/clients/:id/edit/` | Client name and client-approval setting; can be turned off (CLI-010, CLI-011) | MVP |
| `/dashboard/` | Authenticated dashboard (`home` route name); clients redirect to the portal; KPIs, pending items and shortcuts | MVP |
| `/clients` | List, filters, search, add, archive with confirmation | MVP |
| `/clients/:id/summary` | Brand, owners, plan, status, links, invite authorized users | MVP |
| `/clients/:id/briefing` | Sectioned form, attachments, versions, gaps | MVP |
| `/clients/:id/identity` | Visual audit, change briefing, moodboards, proposals, before/after comparator, approval | P2 |
| `/clients/:id/strategy` | Goals, positioning, DNA, pillars, competitors, approvals | P2 |
| `/calendar` | Month/week/list, channels, clients, status; drag date with validation | MVP |
| `/content/:id` | Preview, caption, hashtags, CTA, date, revisions, autosave | MVP |
| `/content/:id/compare/` | Two versions side by side, read-only (PRO-004 PROPOSAL, TD-31) | P2 |
| `/production` | Kanban with owners, due dates, files, comments, time logging | MVP |
| `/approvals` | Review queue, decisions, versions, history | MVP |
| `/crm` | Kanban funnel, source, next actions, filters | MVP basic / P2 (D-01) |
| `/crm/leads/:id` | Commercial diagnosis, history, approach, proposal | MVP basic / P2 (D-01) |
| `/crm/leads/:id/` and `/crm/leads/:id/edit/` | Lead data and stage; edit form (not after anonymizing); anonymize action, shown once (CRM-012, CRM-013) | MVP basic |
| `/proposals` | Templates, packages, PDF, versions, acceptance | MVP basic / P2 (D-01) |
| `/contracts` | Templates, filling, history, link to client | P2 |
| `/onboarding` | Checklist templates, pending items, triggers | P2 |
| `/seasonal` | Dates, segments, selection and preparation | P2 |
| `/metrics` | Network, period, series, source, export, connect account | MVP manual / P2 (D-01) |
| `/reports` | Preview, reviewable text, export, history | MVP simple / P2 (D-01) |
| `/finance` | Contracts, expenses, hours, margin, alerts | P2 |
| `/library` | Files and templates per brand, search, permissions | P2 |
| `/intelligence/dna` | Strategic memory, sources, decisions | P2 |
| `/intelligence/lab` | Hypotheses, experiments, indicators, learnings | P3 |
| `/intelligence/radar` | Competitors and opportunities with sources | P3 |
| `/intelligence/pulse` | Client health, results, capacity, profitability | P3 |
| `/intelligence/trends` | Trends by country/network, evidence, fit, ideas | P3 |
| `/intelligence/updates` | Official updates, filters, impact, alerts | P3 |
| `/automations` | Rules, triggers, frequency, permissions, logs | P3 |
| `/settings` | Team, roles, integrations, plans, identity, logs, webhooks | MVP / P2 |
| `/portal` | Client space: approvals, calendar, reports | MVP (approval) / P2 (rest) |
| SaaS billing (route TBD) | Active, paying, trial, delinquent, suspended, MRR, invoices; resend charge, authorized exception | P4 |
| Restricted access (route TBD) | Subscription status, invoice, pay, update method, export; returns after webhook confirms | P4 |

Note: the client library lives both as the client's Files tab (MVP, [CLI-007](../modules/clients-briefing.md)) and as the cross-client `/library` (P2).

## Behavior and destination per screen

### Public entry (SCR-030)

The landing, login entry and inquiry-to-email flow follow NAV-015 and NAV-016 in
[navigation-responsive.md](navigation-responsive.md). The public pages use the
shared theme and language controls; account data stays inside the authenticated
workspace. Form errors keep the answers visible, and the completed inquiry shows
a mailto action plus a direct-address/answer fallback. Evidence:
`apps/core/tests/test_public_site.py`.

| Screen | Actions | Destination / output |
| --- | --- | --- |
| Login | Sign in, recover password, accept invitation, sign out | `/home` or authorized portal |
| Dashboard | Filter by period, open indicators, prioritize pending items | Filtered module list |
| CRM | Create, qualify, record contact, create opportunity and proposal | Lead → record → proposal → onboarding |
| Clients | Search, filter, create, archive | Client page with tabs |
| Briefing/onboarding | Create invitation, save draft, request corrections, finish | Approved briefing triggers diagnosis |
| Diagnosis/identity | Analyze, justify proposal, compare before/after, send version | Approval → versioned brand guide and library |
| Strategy | Create hypothesis, edit plan, send for approval | Approved strategy enables editorial generation |
| Calendar | Drag (validated), filter, duplicate, open editor | Detail; change updates task |
| Editor | Autosave, attach, per-network preview, send to review | Internal review → client approval → publishing |
| Kanban | Move by rules, comment, log time, flag blocker | Opens editor/task |
| Portal | Approve, request changes with comments, fill briefing | Decision returns to editor; no internal costs |
| Metrics | Connect account, refresh, generate report | Exportable reports, no invented data |
| Radar/Trends/Updates | Save opportunity, filter, request per-client assessment | Becomes Lab hypothesis or calendar topic |
| Agency finance | Record receipt/cost, reconcile, filter overdue | Client financial record |
| SaaS billing | Filter, view history, resend charge, apply exception | Subscription detail + audit |
| Restricted access | Pay, update method, export | Dashboard after webhook |
| Administration | Invite/revoke, webhooks, policies, audit | Back to origin with confirmation |

### Dashboard candidate content (SCR-040, from mockups 2026-12-01)

Candidate layout for `/dashboard/` from Beatriz's mockup. Status: rules decided 2026-12-01
([D-37](../planning/risks-open-decisions.md), pending Beatriz's confirmation); attention
thresholds still to be supplied. Widget names are the mockup's; the rules
are PROPOSAL where marked.

| Block | Content | Rules |
| --- | --- | --- |
| Header | Greeting, sub-line, period selector (last 30 days in the mockup), notifications, account | Period filter lives in the URL (SCR-010) |
| KPI cards | Active clients; scheduled content; pending approvals; productivity (share of planned content published on the planned date) | Each number opens its filtered list (NAV-010). Missing data shows `N/D`. The growth card is **removed from this release** and moves to the next phase (D-37, 8a). |
| Mia Insights | One summary line and up to three suggested actions, each opening the relevant screen. Generated when the dashboard loads and cached for the day (D-37, 8d) | Suggestions only. Nothing is published, sent or contracted from here (AI-001). Each suggestion states its basis and date (AI-004). |
| Meu dia | The signed-in user's tasks for today, with due time, a check box and a link | Only tasks the user can see (PRM-009). Completing a task is recorded like any task change. |
| Clientes que precisam de atenção | Up to three clients with status ("Ação necessária" or "Atenção"), a short reason and a link | Rule-based (D-37, 8c): "Ação necessária" when approvals wait more than N days; "Atenção" when there is no publication for N days or engagement falls more than X%. **N and X are to be supplied by Beatriz.** Status MUST also be shown as text, not colour alone (DSG-014). |
| Desempenho de conteúdo | Line chart of a reach or engagement series over the period, with "Ver detalhes" | Series source is [metrics-reports](../modules/metrics-reports.md); no data means empty state, not a drawn line. |
| Resumo operacional | Mini calendar and today's counts: scheduled publications, content in production, pending approvals, active campaigns | Counts link to their screens. |

Rules for every block:

- **SCR-041** Figures in the mockup are **demo data**. A build or presentation that shows them MUST label them as demo (product rule: demo data always labeled). Real figures MUST NOT be shown as demo, and missing figures MUST show `N/D`.
- **SCR-042** Each block implements the empty, loading, success, recoverable-error and forbidden states (SCR-001); the mockup shows only the success state.

Implementation status (2026-12-02): **partially implemented.** Built: KPI cards (active clients, scheduled content, pending approvals, productivity), "Meu dia" (own open tasks due today or overdue), operations summary, and honest empty states for attention clients, content performance and Mia Insights. Not built: attention rules (thresholds N and X still to be supplied), Mia Insights generation, and the performance chart. Evidence: `apps/core/tests/test_dashboard_kpis.py` (productivity no-data and 50% cases, my-day scope), `apps/core/tests/test_client_wall.py` (dashboard counts visible only).

## Cross-cutting features (SCR-010)

Permission-aware global search; in-app/email notifications; comments with mentions; change logs; attachments and media previews; saved filters; template duplication; import/export; version history; segmented seasonal calendar; quality checklists; accessibility; contextual help; notification preferences; agency timezone; publishing date/time per channel.

## Reference screens in the PDF

Dashboard, Clients, Client page (Overview, DNA, Strategy, Profiles, Competitors, Files, Metrics), Calendar, Content editor, Approval portal, Metrics, CRM, Trends, Updates, Finance, Administration.
