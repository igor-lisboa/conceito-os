---
id: scr
status: draft
phase: all
version: 2.24
updated: 2026-12-30
---

# Screen inventory and behavior

**SCR-001** Convention: every page implements empty, loading, success, recoverable-error and forbidden states. *Loading, built 2026-12-29 (D-176): the button of a form shows it is sending, a screen reader hears "Sending…", and a second tap sends nothing.* *Empty, checked 2026-12-30: `apps/core/tests/test_empty_states.py` opens every page of a company with no data.* Actions that change sensitive data are audited. Filters live in the URL when possible. Breadcrumbs on desktop. Back preserves context. On mobile: step-by-step flows and reduced menus. Cards without a real action are not enough.

Routes are user-facing and are in English. The source spec used pt-BR paths; they were changed on 2026-11-04 (see [CHANGELOG](../CHANGELOG.md)). Names below are the target paths.

## Inventory

| Route | Main elements and actions | Phase |
| --- | --- | --- |
| `/` | Public introduction, clearly illustrative product preview, feature list and separate existing-user / prospective-client entry paths (NAV-015) | MVP |
| `/contact/` | Required inquiry fields, validation errors preserving answers, prepared mailto draft, direct email and answer fallback (NAV-016) | MVP |
| `/login`, `/accounts/password/reset` | Sign in, password reset, session protection, accept invitation; failure never reveals whether an account exists | MVP |
| `/accounts/account/` | Name, email, password and two-step sign-in on one page (AUTH-025). Emails follow the website language (NTF-010). Since 2026-12-15: personal time zone, default "Use the company's time zone", with the browser's zone suggested (AUTH-045, AUTH-047) | MVP |
| `/accounts/team/:id/edit/` | Owner edits role, CRM access and clients of one person (AUTH-027) | MVP |
| `/clients/:id/edit/` | Client name and client-approval setting; can be turned off (CLI-010, CLI-011). *Built; to change per D-67: becomes the client record tabs (SCR-048)* | MVP |
| `/dashboard/` | Authenticated dashboard (`home` route name); clients redirect to the portal. *Changed 2026-12-15 by D-65: today first (SCR-040)* | MVP |
| `/clients` | List, filters, search, add, archive with confirmation. *Changed 2026-12-15 by D-67: counters, search, chips and cards (SCR-048)* | MVP |
| `/clients/:id/summary` | Brand, owners, plan, status, links, invite authorized users. *Superseded 2026-12-15 by D-67: the client record tabs (SCR-048)* | MVP |
| `/clients/:id/briefing` | Sectioned form, attachments, versions, gaps. *Superseded 2026-12-15 by D-78: the Brand X-ray (SCR-049). The old address redirects to it for the client.* | MVP |
| `/clients/:id/identity/` | Visual audit, change briefing, visual directions with links to moodboard and previews, versions and answer. *Built 2026-12-30* | P2 |
| `/clients/:id/dna/`, `…/research/`, `…/strategy/`, `…/strategy/plan/`, `…/seasonal/` | One set of tabs per client: DNA, research and competitors, strategy versions, 30-day plan, chosen dates. *Built 2026-12-30* | P2 |
| `/portal/strategy/` | The client reads the strategy and identity sent to them and answers. *Built 2026-12-30* | P2 |
| `/calendar` | Month/week/list, channels, clients, status; drag date with validation. *Changed 2026-12-15 by D-73: month, week (Sun–Sat) and five-day views, no tasks (SCR-052). Changed 2026-12-23 by D-141: the Agenda is merged in, with tasks on their dates and a list of tasks without a date. Changed 2026-12-23 by D-148: a "People" month view (tasks by person and day, days side by side).* | MVP |
| `/content/:id` | Preview, caption, hashtags, CTA, date, revisions, autosave. *Changed 2026-12-15 by D-59: on desktop the post opens in the four-tab modal (SCR-045)* | MVP |
| `/content/:id/compare/` | Two versions side by side, read-only (PRO-004 PROPOSAL, TD-31) | P2 |
| `/production` | Kanban with owners, due dates, files, comments, time logging. *Changed 2026-12-15 by D-54: the configurable board at `/content/board/` (SCR-044)* | MVP |
| `/approvals` | Review queue, decisions, versions, history. *Changed 2026-12-15 by D-62: links panel, filters, grid or list (SCR-046)* | MVP |
| `/crm` | Kanban funnel, source, next actions, filters. *Changed 2026-12-15 by D-74: six-column board (SCR-053)* | MVP |
| `/crm/leads/:id` | Commercial diagnosis, history, approach, proposal. *2026-12-30: why the lead declined (CRM-010) and, with the AI on, the draft of the first message (CRM-020)* | MVP basic / P2 (D-01) |
| `/crm/leads/:id/` and `/crm/leads/:id/edit/` | Lead data and stage; edit form (not after anonymizing); anonymize action, shown once (CRM-012, CRM-013) | MVP basic |
| `/proposals` | Templates, packages, PDF, versions, acceptance | MVP basic / P2 (D-01) |
| `/contracts` | Templates, filling, history, link to client | P2 |
| `/onboarding` | Checklist templates, pending items, triggers. *Changed 2026-12-15 by D-75: onboarding and offboarding checklists (SCR-054); moved to MVP* | MVP (checklists) / P2 (templates) |
| `/seasonal/` | All dates with source and year, days of preparation, the agency's own dates. *Built 2026-12-30* | P2 |
| `/design/` | Design guide: tokens and components in use; platform administrator only (DSG-022). *Built 2026-12-30* | P2 |
| `/emails/`, `/emails/<id>/` | Emails sent: list with filters, one email with its HTML, sending history, openings and Send again; platform administrator only (NTF-017 to NTF-022). *Built 2026-12-30* | MVP |
| `/metrics` | Network, period, series, source, export, connect account | MVP manual / P2 (D-01) |
| `/reports` | Preview, reviewable text, export, history | MVP simple / P2 (D-01) |
| `/finance` | Contracts, expenses, hours, margin, alerts. *Changed 2026-12-15 by D-68: entries, cash flow and annual view in the MVP (SCR-050); hours and margin stay P2* | MVP (entries) / P2 (hours, margin) |
| `/library` | Files and templates per brand, search, permissions | P2 |
| `/intelligence/dna` | Strategic memory, sources, decisions. *Built 2026-12-30 per client, at `/clients/:id/dna/`* | P2 |
| `/intelligence/lab` | Hypotheses, experiments, indicators, learnings | P3 |
| `/intelligence/radar` | Competitors and opportunities with sources | P3 |
| `/intelligence/pulse` | Client health, results, capacity, profitability | P3 |
| `/intelligence/trends` | Trends by country/network, evidence, fit, ideas | P3 |
| `/intelligence/updates` | Official updates, filters, impact, alerts | P3 |
| `/automations` | Rules, triggers, frequency, permissions, logs | P3 |
| `/settings` | Team, roles, integrations, plans, identity, logs, webhooks. Reached from the person menu since 2026-12-15 (NAV-022) | MVP / P2 |
| `/portal` | Client space: approvals, calendar, reports. *Changed 2026-12-15 by D-52: the review page with chats (SCR-047)* | MVP (review page) / P2 (rest) |
| `/content/board/` | Configurable board, move log, Unset, month folders (SCR-044) | MVP |
| `/settings/board/` | Board column settings (SCR-058) | MVP |
| `/review/<token>/` | Approval link page, one client only (SCR-047) | MVP |
| `/clients/:id/` | Client record: General, Social networks, Administrative (SCR-048) | MVP |
| `/clients/:id/xray` | Brand X-ray and action plan (SCR-049) | MVP |
| `/clients/:id/campaigns/`, `/clients/:id/campaigns/:campaign/` | Campaigns of a client by moment; one campaign with its posts and team chat ([CLI-025, CLI-026](../modules/clients-briefing.md)). Empty: each group says so. Error: the form keeps what was typed. Forbidden: another client's campaign is not found | MVP |
| `/tasks/` | Team agenda: people × days and month (SCR-051; route kept, G-35) | MVP |
| `/accounts/team/` | People profiles, role legend, activation status (SCR-055; route kept, G-35) | MVP |
| `/boosts` | Paid boosts ledger (SCR-056) | MVP |
| `/accounts/activate/:token/` | Set your own password (SCR-057) | MVP |
| SaaS billing (route TBD) | Active, paying, trial, delinquent, suspended, MRR, invoices; resend charge, authorized exception | P4 |
| Restricted access (route TBD) | Subscription status, invoice, pay, update method, export; returns after webhook confirms | P4 |

Note: the client library lives both as the client's Files tab (MVP, [CLI-007](../modules/clients-briefing.md)) and as the cross-client `/library` (P2).

## Behavior and destination per screen

### Public entry (SCR-030)

- **SCR-030** The public entry (landing, login entry and inquiry-to-email flow) follows NAV-015 and NAV-016 and uses the shared theme and language controls. Account data stays inside the authenticated area. *Changed 2026-12-29 (D-195, Igor): new layout. The landing opens with a petrol band and a labelled example of the production board, then features, three steps and the two ways in; the access pages share one card (DSG-021).*

The landing, login entry and inquiry-to-email flow follow NAV-015 and NAV-016 in
[navigation-responsive.md](navigation-responsive.md). The public pages use the
shared theme and language controls; account data stays inside the authenticated
workspace. Form errors keep the answers visible, and the completed inquiry shows
a mailto action plus a direct-address/answer fallback. Evidence:
`apps/core/tests/test_public_site.py`.

| Screen | Actions | Destination / output |
| --- | --- | --- |
| Login | Sign in, recover password, accept invitation, sign out | `/home` or authorized portal |
| Dashboard | Filter by period, open indicators, prioritize pending items. *Changed 2026-12-15 by D-65: today first, no period filter (SCR-040)* | Filtered module list |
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

### Dashboard: today first (SCR-040, changed 2026-12-15)

*Changed 2026-12-15 by D-65 (answer 14A by Igor Lisboa) and G-13 (Claude's call); pending Beatriz's confirmation. Built: `apps/core/dashboard.py`, tests `apps/core/tests/test_dashboard_today.py`.* *Changed 2026-12-28 (Igor, long lists): today's posts and today's tasks page at twenty a page (`posts_page`, `tasks_page`); tests `apps/core/tests/test_dashboard_paging.py`.* The Mia Insights, "clients that need attention" and content performance chart blocks are removed, and the D-37 dashboard formulas are no longer needed for the MVP. The period selector goes too, because every block is about today or this month (PROPOSAL, follows from D-65).

| Block | Content | Rules |
| --- | --- | --- |
| Header | Greeting with the person's first name, and today's date in the organization's timezone (DAT-008) | |
| Five counters | Posts now in Aprovação; posts now in Aprovado; posts now in Ajuste; active clients; posts Programado or published this month (G-13) | Current counts, not a period. Each opens its filtered list (NAV-010). Each shows its text label (DSG-014). A count that cannot be computed shows `N/D`. |
| Today's posts | Posts whose post date is today, each with client, title, network icons and column | Clicking one opens the read-only quick preview (same as [CAL-016](../modules/calendar-seasonal.md)). Empty: "No post planned for today." (PROPOSAL wording) |
| My tasks today | The signed-in person's agenda tasks dated today, with the done tick, plus "N overdue" linking to their overdue tasks | Agenda rules: [CAL-021 to CAL-029](../modules/calendar-seasonal.md). |
| Birthdays today | Team members' birthdays and birthdays of client people of clients the person can see (G-24) | Day and month only ([AUTH](../modules/auth-organization.md)). Hidden when there is none (PROPOSAL). |

- **SCR-040** The dashboard is today first (D-65, G-13): greeting, five counters, today's posts with a quick preview, my tasks today with the overdue count, today's birthdays. Old blocks are removed (DLV-053). *Built 2026-12-21 (auto mode, calls G-100 to G-104): `apps/core/dashboard.py`, `web/templates/core/dashboard.html`, tests in `apps/core/tests/test_dashboard_today.py`. Claude's calls: G-100 the counters count the states the labels name (Waiting for the client = Client review, Approved, Asked for changes), each linking to the filtered content list; G-101 a post is today's when its scheduled date is today, or its planned date while it has no schedule; G-102 "Scheduled or published this month" uses the company's month on the scheduled or published date; G-103 the tick on a task goes to the task list (`task_toggle`); G-104 birthdays show the full name with a Team or Client label, and the block is hidden when empty (PROPOSAL). Productivity, Clients that need attention, Content performance and Mia Insights are removed from the dashboard; productivity returns with DLV-212. Not checked in a browser yet.*
- **SCR-043** Every dashboard block MUST count and list only clients the person can see (client wall, [SEC-017](../technical/security-privacy.md); G-13). A client person never reaches the dashboard (redirect to the portal, unchanged).

SCR-041 and SCR-042 below still apply. The table that follows is the earlier mockup layout, kept as history: *built in part; to change per D-65.* *Closed 2026-12-30 (D-210, Igor): the dashboard stays as built; these blocks do not come back.*

#### Before 2026-12-15: dashboard candidate content (from mockups 2026-12-01)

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

- **SCR-041** Figures in the mockup are **demo data**. A build or presentation that shows them MUST label them as demo (product rule: demo data always labeled). Real figures MUST NOT be shown as demo, and missing figures MUST show `N/D`. *Not checked by a test: it is a rule for mockups; missing figures as N/D are VIS-007.*
- **SCR-042** Each block implements the empty, loading, success, recoverable-error and forbidden states (SCR-001); the mockup shows only the success state. *Not checked by a test: it describes the mockup; the rule is SCR-001.*

Implementation status (2026-12-02; covers the layout before D-65; built, to change per D-65): **partially implemented.** Built: KPI cards (active clients, scheduled content, pending approvals, productivity), "Meu dia" (own open tasks due today or overdue), operations summary, and honest empty states for attention clients, content performance and Mia Insights. Not built: attention rules (thresholds N and X still to be supplied), Mia Insights generation, and the performance chart. Evidence: `apps/core/tests/test_dashboard_today.py` (productivity no-data and 50% cases, my-day scope), `apps/core/tests/test_client_wall.py` (dashboard counts visible only).

## MVP screens from the SocialMind simplification (2026-12-15)

Decided 2026-12-15 (D-52 to D-80, answers by Igor Lisboa; G-NN Claude's calls; [plan](../planning/simplification-socialmind.md) sections 3 and 4). Confirmed by Beatriz 2026-12-16 and built since; the module spec's Evidence says how. All are phase **MVP** (D-52). The module spec in brackets owns the rules; this section lists the screen, its route and its five states (SCR-001). Routes are target paths; a built route that moves keeps a redirect (PROPOSAL). Wording of the empty states is PROPOSAL (layout patterns, SCR-059). "Forbidden" for another client's data is always answered as not found (SEC-017); for a feature the role may not use it is the forbidden page ([PRM](../product/01-roles-permissions.md)).

### Board (SCR-044) · `/content/board/` · [PRO-026 to PRO-045, PRO-053](../modules/production-approval.md)

- **SCR-044** The production board is one screen, `/content/board/`, with the five states of SCR-001.

Today at `/content/board/`. Columns in the agency's order, each with its colour ([DSG-016](design-system.md)) and count; Unset only while it holds cards; Publicado grouped in month folders; filters (client, assignee, month) with "Clear filters"; cards with network icons, format, date, assignees, approval progress in Aprovação, and in Ajuste the latest adjustment message or "Publishing failed" (D-85). Phone: columns side by side, a card moves by press and hold (changed 2026-12-29, D-164, PRO-059).

- Empty: each column says "0 posts"; a board with no post says "No post yet. Create the first post." with the New post button. *Built 2026-12-23 (DLV-217, D-132): the empty board shows the message and the "New content" button.*
- Loading: column outlines with placeholder cards.
- Success: the cards; a drop asks for the reason, date or link when its column needs it (PRO-036, PRO-041).
- Recoverable error: a refused or failed drop puts the card back where it was and says why; nothing typed is lost.
- Forbidden: a drop the person may not make is refused by the server with the reason (PRM-014); another client's card is not found.

### Post modal (SCR-045) · `/content/new/`, `/content/:id/` · [PRO-046 to PRO-053](../modules/production-approval.md)

Four tabs with a fixed Save / Cancel footer: Information, Media links, Status (column chips and internal notes, "not visible to the client"), Feedbacks (post chat, [POR-024](../modules/client-portal.md)). A direct URL opens it as a full page; phones use one page (PRO-003). Versions, history and the compare page stay (D-58).

- Empty: a new post shows the required fields marked; Feedbacks says "No message yet." (shown once the post exists).
- Loading: the tab body shows a placeholder; the footer stays.
- Success: "Post saved"; a save that changes what the client sees says a new version was made (PRO-051).
- Recoverable error: a failed save keeps every tab's input and shows the error next to the field; a failed chat message stays in the box to send again.
- Forbidden: a person who cannot edit the post sees it read-only; another client's post is not found.

### Team approvals (SCR-046) · `/approvals` · [PRO-054, PRO-055](../modules/production-approval.md), [POR-019 to POR-022](../modules/client-portal.md) · *Built 2026-12-18 (DLV-048).*

- **SCR-046** The team approvals screen shows a links panel per client, filters by client, month and status, a grid or list view, and each client's adjustment message on the card (D-62, D-55; DLV-048). *Built 2026-12-23 (UXC-52, UXC-53): Grid and List look like tabs with the current one marked; each client's link row shows its status as a badge, Copy link and Manage. Evidence: `apps/core/tests/test_ux_rework_styles.py`.*. *Built 2026-12-18.*

*Changed 2026-12-29 (D-171): simpler cards and link rows; a link is created or copied with one button ([PRO-054, PRO-055](../modules/production-approval.md)).*

Posts in Aprovação, Ajuste and Aprovado as a grid or a list (toggle), filtered by client, month and status; the "links for clients" panel (copy; revoke, regenerate, history and access log for the owner and the client's account managers).

- Empty: "No post is waiting for the client." per tab; the links panel says "No client yet." when there is none.
- Loading: placeholder cards and panel rows.
- Success: "Link copied" / "Link regenerated, the old one no longer works".
- Recoverable error: a failed revoke or regenerate leaves the current link unchanged and says so.
- Forbidden: link actions are hidden and refused for other roles (PRM); other clients never appear.

### Client review page (SCR-047) · `/portal/` (signed in) and `/review/<token>/` (link) · [POR-012 to POR-028](../modules/client-portal.md)

*Undo added 2026-12-23 (D-142, D-143): after approving, the client sees "Undo my approval" on that post for 2 minutes. A request for changes has no undo. Forbidden or expired undo shows a message and keeps the post as it is. Changed 2026-12-28 (D-142, answer 11B): the undo is only for signed-in client people; on the approval link page there is no undo button.*

The agency's name, a counter of posts waiting, tabs Waiting (n) and Approved, list or calendar, network chips, two large buttons per post, the post chat and the general chat. States are owned by [POR-028](../modules/client-portal.md); the "no longer valid" page by POR-021. No WhatsApp button and no team navigation here (NAV-025).

### Client list and record (SCR-048) · `/clients`, `/clients/new/`, `/clients/:id/` · [CLI-013 to CLI-019](../modules/clients-briefing.md)

List: three counters, search, chips, one card per client. Record: tabs General, Social networks, Administrative (owner only).

- Empty: "No client yet. Add your first client." (list); a tab with no data shows its empty fields, never invented values.
- Loading: placeholder cards; the tab body shows a placeholder.
- Success: "Client saved" per tab (each tab saves on its own).
- Recoverable error: a failed save keeps what was typed (CLI-014).
- Forbidden: the Administrative tab is not shown to non-owners and its route answers forbidden (CLI-017); another client is not found.

### Brand X-ray (SCR-049) · `/clients/xray/?client=:id` (opened from the client record since 2026-12-28, no selector; built 2026-12-16 as a call, see [CLI-020](../modules/clients-briefing.md)) · [CLI-020 to CLI-024](../modules/clients-briefing.md)

Five cards (Diagnosis, Persona, Competition analysis, Objective, Tone of voice) and the action plan (To do → In progress → Done). The sidebar item opens a client selector first (CLI-020).

- Empty: "Choose a client" before a client is picked; an empty card says "Not filled in yet."; an empty plan says "No action yet. Add the first one."
- Loading: placeholder cards.
- Success: "Saved" on the card; an item's status changes on one click.
- Recoverable error: a failed save keeps the card's text and offers to try again.
- Forbidden: client people and link visitors never reach it (G-27); a team member without access to the client gets not found.

### Finance (SCR-050) · `/finance/`, `/finance/cash-flow/`, `/finance/annual/`, `/finance/categories/` · [FIN-010 to FIN-026](../modules/agency-finance.md)

Three tabs: Entries, Cash flow, Annual view; Realized and Forecast side by side; month picker; opening balance labelled "not counted as income". Owner only (D-38).

- Empty: "No entry this month. Add the first entry."; the annual chart shows the empty state, never a drawn zero line (no invented figures, SCR-041).
- Loading: placeholder table rows and totals.
- Success: "Entry saved"; changing a status in the row updates the totals.
- Recoverable error: a failed save keeps the form; a failed row status change puts the old status back and says so.
- Forbidden: every other role gets the forbidden page on every finance route (FIN-007, PRM-015).

### Team agenda (SCR-051) · `/tasks/` · [CAL-021 to CAL-030](../modules/calendar-seasonal.md)

*Merged 2026-12-23 by D-141: this screen is the content calendar (SCR-052). The `/tasks/` address redirects there; "mine" filters to the signed-in person. The by-person grid is removed (Claude's call, to confirm).*

*Built 2026-12-21 (DLV-050, auto mode; calls G-105 to G-110 in CAL Open decisions): "By person" and "Month" views, filters, the "No date" section, edit page at `/tasks/<id>/edit/`.*

Two views: people × days and month; filters by person and client; six coloured tags with labels ([DSG-017](design-system.md)); one-click done tick. Today at `/tasks/`.

- Empty: "No task in this period. Add a task."; a person's row with no task stays as an empty row.
- Loading: placeholder grid.
- Success: "Task saved"; a tick shows at once.
- Recoverable error: a failed tick or save puts the previous state back and says so.
- Forbidden: client people never reach it; tasks of clients the person cannot see are not listed (CAL-026).

### Content calendar (SCR-052) · `/content/calendar/` · [CAL-014 to CAL-020](../modules/calendar-seasonal.md)

*Changed 2026-12-30 by D-221: the page is titled Agenda, like its menu item (NAV-021). The address is the same.*

*UXC-39, built 2026-12-23: tasks load only after a client is chosen, or with "Show the agency's own tasks" (no client). With several clients and no choice, the posts show and the tasks do not. The people × days view is the "People" month view (D-148).*

*Changed 2026-12-29 (D-172, CAL-045): nothing shows until a client (or the agency's own tasks) is chosen; the empty page asks for one. Phone: a month grid with the number of items per day; tapping a day opens its list.*

Month grid (default), week Sunday to Saturday, five days around today, four days (today and the three after; D-133, built 2026-12-23); tasks on their dates with their status (DLV-219); client filter first, auto-selected with one client; "More filters"; stage colours with the legend; "+N more"; "Posts of the day" pop-up with the quick preview. Phone: daily agenda. Today at `/content/calendar/`.

- Empty: "No post in this period." with the New post button.
- Loading: the grid with placeholder chips.
- Success: the chips; a date change by drag asks for the reason (D-58).
- Recoverable error: a failed date change puts the chip back and says why.
- Forbidden: other clients' posts never show; a client person uses the portal calendar instead.

### CRM board (SCR-053) · `/crm/leads/` · [CRM-001, CRM-014 to CRM-017](../modules/crm-prospecting.md)

Six columns with counts, free drag with a move log, "make a client and start onboarding" from Contrato fechado. Today at `/crm/leads/`. States: [CRM-017](../modules/crm-prospecting.md) ("No prospects" per empty column).

*Changed 2026-12-29 (D-164, D-165): side by side on phones too; the two finished columns show months, without a count.*

### Onboarding and offboarding (SCR-054) · `/onboarding` · [ONB-011 to ONB-017](../modules/proposals-contracts-onboarding.md)

Client selector, Onboarding / Offboarding toggle, four areas with counters, steps with a tick and a note, custom steps inline, progress bar and "X of Y steps".

*Built 2026-12-21 (DLV-062): `apps/onboarding/views.py`, `web/templates/onboarding/onboarding.html`. Route `/onboarding/`. Empty state, counters and forbidden states are tested; the browser and phone-width check is not done yet.*

*Proposal and contract texts, built 2026-12-30 (ONB-021): `/crm/proposals/:id/` (texts by version), `/crm/documents/:id/` (editor while it is a draft; then sent and answered), `/crm/documents/:id/print/`, `/crm/templates/`. The client reads them at `/portal/documents/:id/`. Empty: "No text yet." and "No templates yet."*

*Invoices, margin and hours, built 2026-12-30 (FIN-031 to FIN-034): `/finance/invoices/`, `/finance/margin/`, `/finance/margin/:client/`, `/finance/rates/`, and `/hours/` for the whole team, from the Agenda. Empty: "No invoices yet", "No hours this month"; a missing figure is N/D with its reason.*

*Client's briefing, built 2026-12-30 (ONB-020): `/portal/briefing/` for the client (a brand chooser when the person has several; draft, sent, unsent changes, missing answers) and `/clients/:id/answers/` for the team, from the client record and the X-ray (empty: "The client has not sent the briefing yet"; older versions by number).*

*Standard steps, built 2026-12-30 (ONB-019): `/onboarding/standard/`, owner only, from a button on this page. Same two tabs, one card per area. Empty area: "No steps in this area."*

- Empty: "Choose a client" until one is picked; "Offboarding has not started." with "Start offboarding" for the owner.
- Loading: placeholder areas.
- Success: a tick shows who and when; the percentage updates.
- Recoverable error: a failed tick or note puts the previous state back and says so.
- Forbidden: only the owner and the client's account managers can tick or add steps (PRM); other clients are not offered.

### Team (SCR-055) · `/accounts/team/` · [AUTH-032 to AUTH-039](../modules/auth-organization.md), [PRM-011](../product/01-roles-permissions.md)

*Built 2026-12-23 (DLV-217, D-124, D-125): removing access asks for confirmation; "Removed people" has "Restore access"; a failed activation email shows an error and the link once.*

Profile cards (job title, phone, birthday day and month, responsibilities; phone and birthday optional, D-86), a 🎂 after the name on the person's birthday (AUTH-044), "Waiting for activation" with "Resend activation email", the role legend (one line per role). Today at `/accounts/team/`.

- Empty: "Only you so far. Invite your team." for an owner alone.
- Loading: placeholder cards.
- Success: "Profile saved"; "Activation email sent".
- Recoverable error: a failed save keeps the form; a failed resend says the email was not sent.
- Forbidden: only the person and the owner edit a profile; client people never see team phones or birthdays (G-24).

### Paid boosts (SCR-056) · `/boosts` · [BST-001 to BST-010](../modules/paid-boosts.md)

Ledger with month and client filters, computed new results and cost per result (`N/D` when not computable) and a totals row.

- Empty: "No boost this month. Add the first one."
- Loading: placeholder rows.
- Success: "Boost saved"; the totals row updates.
- Recoverable error: a failed save keeps the form.
- Forbidden: only the owner and the client's account managers (BST-009); another client's boost is not found.

### Account activation (SCR-057) · `/accounts/activate/:token/` (route PROPOSAL) · [AUTH-032 to AUTH-036](../modules/auth-organization.md)

Set your own password, like the password reset page.

- Empty: not applicable (a form); the password rules are shown.
- Loading: the button shows it is working.
- Success: the account is active; the person is signed in or sent to the login (AUTH).
- Recoverable error: a weak or mismatched password keeps the page with the error.
- Forbidden / not valid: an expired or used link shows a clear page and says the team can resend it (AUTH).

### Board column settings (SCR-058) · `/settings/board/` (route as in [PRO](../modules/production-approval.md), PROPOSAL) · [PRO-026 to PRO-031](../modules/production-approval.md)

List of columns with kind, colour and card count; rename, reorder, add, remove (work columns only); "Restore standard columns" with a confirmation. Publicado is shown locked. Owner only.

- Empty: not reachable (the 12 standard columns always exist).
- Loading: placeholder rows.
- Success: "Columns saved"; removing a column says how many cards went to Unset.
- Recoverable error: a failed save keeps the edited list.
- Forbidden: every role but the owner gets the forbidden page.

### Layout patterns (SCR-059, PROPOSAL accepted with D-52)

From section 2 of the [plan](../planning/simplification-socialmind.md). Layout and wording only; our tokens stay; no rule or permission changes.

- Counters on every list header and board column ("7 posts", "4 prospects in the funnel"), with correct singular and plural. Built 2026-12-16 (DLV-010) on the content list header and the board columns ("1 piece", "N pieces"); the client list already had its counters.
- Friendly empty states with an icon and the next step. Built 2026-12-16 (DLV-010) as a shared part on the content list.
- "Clear filters" only when a filter is set. Built 2026-12-16 (DLV-010) on the content list, board and calendar.
- Clickable chips instead of dropdowns for networks, format and stage; an avatar picker for people. Built 2026-12-16 (DLV-010): channel and format are chips, and the responsible person is an avatar picker, on the content form. Networks as chips wait for the post's network field (PRO-050, not built yet). Stage chips wait for the board filters' rebuild (DLV-030 onwards).
- Example placeholders ("Ex: …") and input masks (phone, CNPJ, CEP, money as R$ 1.234,56) instead of help paragraphs. Built 2026-12-16 (DLV-010) on the client record (phone, CNPJ, CEP, monthly fee).
- A live character counter on the caption. Built 2026-12-16 (DLV-010) on the content form; the counter shows a count only, with no limit, because no caption limit is set in the specs.
- One colour per stage, the same on the board, calendar, badges and legend, always with the text label ([DSG-016](design-system.md), DSG-014).
- Month folders for finished posts on the board.
- A read-only quick preview of a post from the dashboard or the calendar.
- Avoid: money with a dot ("R$ 10.00"), "1 campanhas", English words in the pt-BR UI, look-alike stage colours, brand pink as small text, off-by-one checklist counters, and the platform's brand instead of the agency's on the client's page.

## Cross-cutting features (SCR-010)

Permission-aware global search; in-app/email notifications; comments with mentions; change logs; attachments and media previews; saved filters; template duplication; import/export; version history; segmented seasonal calendar; quality checklists; accessibility; contextual help; notification preferences; agency timezone; publishing date/time per channel.

## Reference screens in the PDF

Dashboard, Clients, Client page (Overview, DNA, Strategy, Profiles, Competitors, Files, Metrics), Calendar, Content editor, Approval portal, Metrics, CRM, Trends, Updates, Finance, Administration.

## Open decisions

- SocialMind simplification decided 2026-12-15: D-52 MVP scope, D-54 to D-79 screens, D-65 dashboard; G-01 to G-27 as cited per screen ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- Existing routes are kept (`/content/board/`, `/content/calendar/`, `/tasks/` for the Agenda, `/accounts/team/`, `/crm/leads/`); only new screens get new routes (G-35 Claude's call, 2026-12-15: no route churn before go-live).
