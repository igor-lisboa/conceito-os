---
id: nav
status: partially-implemented
phase: MVP
version: 2.19
updated: 2026-12-30
---

# Navigation and responsiveness

## Platforms (approved decision)

- **NAV-001 Desktop**: primary experience; reference width ≥ 1024 px, prioritizing 1280–1440 px; sidebar and dense tables. *Not checked by a test: it is a design reference; pages were reviewed by screenshot.*
- **NAV-002 Mobile**: truly responsive (360–430 px), not a shrunk desktop.
- **NAV-003 Tablet**: NO dedicated experience, layouts or tests at this stage; if opened on a tablet, one of the responsive variants shows, with no specific optimization promised. **Do not build a separate tablet interface.**
- **NAV-004** Both allow: sign in, browse clients/tasks/content/calendar, approve/reject materials, receive alerts and follow indicators. Advanced strategy editing, bulk CRM, reports and settings prioritize desktop, but stay reachable on mobile through simplified flows when essential.
- **NAV-005** Browsers: current Chrome, Safari, Edge, Firefox; test Safari on iPhone and Chrome on Android. *Not checked by a test: it needs real browsers and phones. The browser tests use Chromium only.*
- **NAV-006** Priorities: accessibility, keyboard, contrast, touch targets, offline/error states.

## Desktop (≥ 1024 px)

- Three-zone layout: persistent sidebar 220–260 px; top bar with global search, organization and client selector, notifications, help and account menu; fluid work area with content up to 1440 px.
- Sidebar (PROPOSAL unifying the two lists in the source, D-02): Home, CRM, Clients, Planning (strategy), Content, Production, Calendar, Metrics, Intelligence, Finance, Library, Administration (settings). *Superseded 2026-12-15 by D-53 and G-01: see [Sidebar and shell after the SocialMind simplification](#sidebar-and-shell-after-the-socialmind-simplification-2026-12-15) (NAV-021).*
- Breadcrumbs on deep pages; tabs on the client page. *Extended 2026-12-28 (UXC-27, UXC-28; auto mode): a trail on the create pages (client, lead, proposal, content, task, team invite, library link), the client tabs (networks, administrative), Brand X-ray, client chat, the finance categories, the post compare and comment edit pages; the test is `apps/core/tests/test_deep_page_trails.py` (10). The approvals page has no trail (D-153). Not browser-tested. Built 2026-12-23 (UXC-27, partly): a trail from the section to the current page on the client, client edit, post, boost, task, team edit and team profile pages, shown from 1024 px (`apps/core/breadcrumbs.py`, `web/templates/components/breadcrumbs.html`; tests in `apps/core/tests/test_breadcrumbs.py`). Each link opens the page it names. Also built 2026-12-23 (same session, UXC-27): post edit, lead detail, lead edit and the new and edit finance entry pages (`apps/core/tests/test_breadcrumbs.py`, DeepPageTrailTests). The approvals page is a section root and the per-post approval progress is a fragment, so they have no trail (confirmed by Igor 2026-12-23, answer 7A, D-153). The back link next to the title (D-146) is on every page with a trail.*
- Side panels for short edits; full screen for strategy creation and content editing.
- Clicking a number on the dashboard opens the module list already filtered.
- Never lose content when switching sections.
- **NAV-007** Unauthorized modules are hidden, and the server blocks them as well.
- **NAV-008** On desktop the sidebar can be hidden from the top bar, so the work area takes the full width. The choice is kept on the device (browser storage) and applied before the page is painted. It is a layout choice only: no content, route or permission changes, and on mobile the menu stays a drawer. *Built 2026-12-10, requested by Igor Lisboa; pending Beatriz's confirmation.*

## Mobile (360–430 px)

- Compact top bar with organization/client context; notifications in the header.
- Bottom bar (PROPOSAL per source §18.1, D-03): Home · Clients · Calendar · Tasks · More ("Início · Clientes · Calendário · Tarefas · Mais"); other modules under More. The source §15.1 had "Alerts" as a tab instead; the proposal keeps alerts in the header. *Changed 2026-12-15 by G-01: Tasks is renamed Agenda (NAV-023). *Changed 2026-12-23 by D-141: the Calendar item is merged into Agenda; the `/tasks/` address redirects to the calendar.*
- Client page as tabs/segments: Summary, Strategy, Content, Metrics, Files, Approvals. *Changed 2026-12-15 by D-67 and D-78: the MVP client record has three tabs (General, Social networks, Administrative) plus the Brand X-ray page ([SCR](screens.md)).*
- Kanban → list by selectable status; tables → cards; filters in a drawer; calendar as daily/weekly agenda. *Changed 2026-12-29 (D-164, D-172, Igor): the boards stay side by side with press-and-hold drag, and the month calendar is a grid with the number of items per day.*
- Post editor in steps: `Text → Media → Date/network → Review → Send for approval`.
- Large, accessible approval buttons; summarized charts with details on tap.
- Relevant actions require explicit confirmation.
- The restricted-access screen for delinquency is mobile-friendly.

## Client portal

Separate, simple environment: Home, Calendar, Approvals, Results, Files, Contact. No access to internal management, finances or other clients.

## Current application shell and public entry (2026-11-16)

Requested by Igor: simplify the crowded navigation, use a single theme icon,
improve account/logout and the mobile bottom bar, and add a public introduction
with separate paths for existing users and prospective clients.

- **NAV-015** The public root `/` introduces existing capabilities, labels its
  product preview as illustrative, and offers two paths: existing access goes to
  `/accounts/login/` (or the workspace for signed-in visitors); prospective clients
  go to `/contact/`. The authenticated dashboard moves to `/dashboard/` and retains
  the `home` route name, login requirement and client-to-portal redirect.
- **NAV-016** The public contact form asks for name, email, brand/company, interest
  and project context. Required fields, email, choice and length limits are
  validated on the server. Valid answers produce an encoded `mailto:` draft for
  the existing `CONTACT_EMAIL`. The visitor opens their mail app and reviews/sends
  the draft. Show a direct address and the answers as a fallback. No account,
  lead, database record or outgoing server email is created by this flow.
- **NAV-017** *Superseded 2026-12-15 by D-53: the sidebar is one flat list (NAV-021), not grouped.* Desktop navigation groups currently implemented modules in a
  persistent sidebar (workspace, planning and owner administration). CRM visibility
  follows the per-person capability. Client users see only portal destinations.
  The top bar contains section context, notifications, a single sun/moon theme
  button and an account menu containing account, security, language and POST logout.
  The theme button has an accessible action label and remembers the choice.
  *Built; to change per D-53 and G-01: the groups become one flat list in the G-01 order
  (NAV-021), and settings, audit log and companies move to the person menu (NAV-022).
  The theme button moved to the person menu on 2026-12-29 (NAV-028).
  The look stays the same.*
- **NAV-018** Below 1024 px, a fixed bottom bar uses icons, text labels and an active
  state: Home, Clients, Calendar, Tasks, More. The client variant uses Approvals,
  Calendar, Files, Contact, More. More opens the full navigation drawer; Escape,
  close and backdrop dismiss it, focus stays inside while open and returns to the
  opener when dismissed. The bottom bar is hidden on desktop and public pages.
  *Built; to change per G-01: Tasks becomes Agenda (NAV-023).*

This implements the currently available module subset; it does not introduce the
future sidebar destinations proposed above or resolve their full scope (D-02).

## Candidate sidebar from Beatriz's mockups (received 2026-12-01)

*Superseded 2026-12-15 by D-53 and G-01 (sidebar), D-79 (Impulsionamentos becomes the Boosts item) and D-52 (MVP scope): D-35 no longer applies. Kept below as history; the binding list is NAV-021.*

The mockups show twelve sidebar items in this order. **Status: decided 2026-12-01
(D-35, answer 4A: 12 items; CRM and Biblioteca under Clientes; Automações out until P3),
pending Beatriz's confirmation.** Not yet built. Labels are pt-BR in the mockup; the
English labels and routes below are PROPOSAL and follow the English-route rule.

| # | Mockup label (pt-BR) | Mockup sub-line | Maps to (spec) | Phase | Visible to |
| --- | --- | --- | --- | --- | --- |
| 1 | Início | Dashboard, Meu dia and smart alerts | `/dashboard/` ([SCR](screens.md)) | MVP | All internal roles |
| 2 | Planejamento | Strategy, editorial calendar and tasks | `/calendar`, tasks; strategy in `/clients/:id/strategy` | MVP calendar and tasks; P2 strategy | Per role matrix |
| 3 | Conteúdo | Kanban, creative studio and feed simulator | `/production` (board), `/content/:id` | MVP; **feed simulator not in specs** | Per role matrix |
| 4 | Publicações | Scheduling and automatic publishing | Calendar scheduling (MVP, manual); automatic publishing via [social-integrations](../modules/social-integrations.md) (P2) | MVP manual / P2 | Owner, account manager |
| 5 | Aprovações | Client portal and version control | `/approvals`, `/content/:id/compare/` | MVP / P2 | Per role matrix |
| 6 | Mia | Integrated strategic intelligence | `/intelligence/*` ([ai-intelligence](../modules/ai-intelligence.md), see D-36) | P2 / P3 | Per AI module |
| 7 | Analytics | Automatic metrics and reports | `/metrics`, `/reports` ([metrics-reports](../modules/metrics-reports.md)) | MVP manual / P2 | Per role matrix |
| 8 | Campanhas | Boosts and performance | Campaigns (CAL-001 built); **paid boosts ("Impulsionamentos") not in specs** | MVP (campaign entity) / ? | Per role matrix |
| 9 | Clientes | CRM, onboarding, DNA and documents | `/clients`; CRM is **not an item in the mockup** (see below) | MVP | Assigned clients |
| 10 | Equipe | Collaborators, tasks and permissions | `/settings` team section (AUTH-011, AUTH-012) | MVP | Owner/admin |
| 11 | Financeiro | Cash flow and profitability — exclusive to ADM | `/finance` ([agency-finance](../modules/agency-finance.md)) | P2 | **Owner/admin only** (see divergence below) |
| 12 | Configurações | Connections, security and personalization | `/settings` | MVP / P2 | Owner/admin |

### Divergences to resolve (not decided here)

- **CRM is missing from the candidate sidebar.** The spec's sidebar and the current
  shell include CRM (`/crm`, NAV-017). Options: (a) add CRM under Clientes;
  (b) add a thirteenth item; (c) keep CRM outside the sidebar. See D-35.
- **Automações and Biblioteca are missing.** `/automations` (P3) and the cross-client
  `/library` (P2) have no item in the mockup. See D-35.
- **"Impulsionamentos" (paid boosts) and "simulador de feed" are not in any spec.**
  They are new capabilities. They need a module and requirement IDs before build
  (Beatriz to describe them; no behaviour is invented here). See D-35.
- **Financeiro is exclusive to ADM.** The roles matrix gives account managers
  "Limited, configurable" access to prices and internal finance. See D-38.

### Candidate rules

- **NAV-019** The sidebar MUST show only the items the user can open; the server MUST still block the routes (NAV-007, PRM-009).
- **NAV-020** Nothing in the candidate list is built until D-35 is decided; the current shell is the flat sidebar of NAV-021. *Superseded 2026-12-15 by D-53: the sidebar to build is NAV-021.*

## Sidebar and shell after the SocialMind simplification (2026-12-15)

Decided 2026-12-15 (D-53 answer 2A, D-66 answer 15C, by Igor Lisboa; G-01 and G-14 Claude's calls; [plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation. **Not built.**

- **NAV-021** The desktop sidebar MUST be one flat list (no group headings) in this order: Home (the dashboard), Clients, CRM, Finance, Team, Board, Approvals, Agenda, Boosts, Reports (Calendar is merged into Agenda, D-141). Agenda sits after Approvals (D-162, Igor 2026-12-28, answer 1A). Onboarding is not a sidebar item: it is reached from the CRM contract step and the client record (D-162, answer 2B). It MUST show only items that are built and that the person may open (NAV-019, [PRM](../product/01-roles-permissions.md)); the server still blocks the routes (NAV-007). (D-53, G-01.) *Changed 2026-12-28 at Igor's request: Brand X-ray is no longer in the sidebar. It opens from a client's record (CLI-020). Confirmed by Igor 2026-12-28; Beatriz's own confirmation is still to be recorded.* *Fixed 2026-12-30: the client record had no link to Onboarding; now it has a button.* *Changed 2026-12-30 by D-221 (Igor, 3A): the page's title and texts say Agenda too, like the menu. The client portal keeps Calendar in both.*
- **NAV-022** Settings, the audit log, companies (platform administrator only) and the account page MUST sit in the person menu at the bottom of the sidebar, not in the list. (G-01.)
- **NAV-023** Below 1024 px the bottom bar MUST be: Home, Clients, Agenda, More (changed 2026-12-23 by D-141: Calendar is merged into Agenda; the fourth slot stays empty: confirmed by Igor 2026-12-23, answer 3A, D-149). More opens the full list. The client variant (NAV-018) is unchanged. (G-01, D-03.) *Changed 2026-12-30: "More" is marked when the open page is not in the bar.*
- *Built 2026-12-16 (DLV-014), evidence in `apps/core/tests/test_navigation_flat.py`. Shown now: Home, Clients, CRM (label was Sales), Team, Agenda (label was Tasks), Brand X-ray, Board, Calendar, Reports. Calls: the first item keeps the label Home (the spec says Dashboard; Home is also NAV-023's word, so one name is used); Content is not in the list, as the NAV-021 text says, but the dashboard still links to it. **Open divergence for Beatriz to confirm:** whether Content returns to the sidebar; until she answers, the list follows the spec.*
- **NAV-024** The sidebar's look MUST NOT change: same width, icons, active indicator, colours, hide button (NAV-008) and drawer on phones. Only the items and their order change. (D-53.) *Changed 2026-12-29 (D-195, Igor): the top of the sidebar was redrawn: the brand sits in a row as tall as the top bar, the organization below it without a frame, and the current item has a soft fill and a short pink bar. Width, icons, items, hide button and drawer are the same.* *Not checked by a test: the look is reviewed by eye.*
- **NAV-025** A WhatsApp support button MUST float at the bottom right of every app page for team users only. It opens `https://wa.me/<number>` in a new tab with `rel="noopener"`. The number comes only from the environment variable `SUPPORT_WHATSAPP_NUMBER` (digits with country code), never from the code. The button MUST be hidden when the variable is empty, and MUST NOT show in the client portal, on the approval link page or on public pages. It has an accessible name ("Support on WhatsApp", translated) and does not cover the phone bottom bar. (D-66, G-14.)
- **NAV-026** Focus mode puts the whole workspace on one client. The selector sits in the person menu (NAV-028) and MUST show only to team people who see more than one client. While it is on, a bar names the client, and every page with a client filter (home, clients, content, calendar, board, approvals, boosts, reports, onboarding, Brand X-ray, audit log) MUST open with that client in its address. Leaving MUST NOT remove the filters of the page. A person who sees one client is always on it, with no selector. The choice never gives access: the client is checked against the client wall on every request ([SEC-017](../technical/security-privacy.md)). (D-173, Igor 2026-12-29.) Claude's calls: another client in the address is replaced, with a message; the pages of one record stay reachable; finance, CRM and team have no client filter and are not changed; new-item forms (post, task, boost, metric) come with the client filled in and changeable; the choice lasts for the session, per organization. *Built 2026-12-29: `apps/clients/focus.py`; tests `apps/clients/tests/test_focus_mode.py`.* *Changed 2026-12-30 (D-219, Igor): open in the person menu, the section is one darker block with its own border.*
- **NAV-027** A page with filters MUST show which ones are in use, by name, without opening the filter panel. (D-173, Igor 2026-12-29.) *Built 2026-12-29: `web/templates/components/filters_in_use.html`; tests `apps/clients/tests/test_focus_mode.py`.*
- **NAV-028** The person menu MUST hold the theme switch and focus mode, on desktop and on phones; the top bar no longer has either. (D-192, Igor 2026-12-29; replaces the top bar places in NAV-017 and NAV-026.) *Built 2026-12-29: `apps/core/tests/test_theme_toggle.py`, `apps/clients/tests/test_focus_mode.py`.*
- **NAV-029** The board and the content list are two views of the same work: both MUST show the same Board / List switch, and the switch keeps the filters. (D-183, Igor 2026-12-29.) *Built 2026-12-29: `web/templates/components/content_views.html`.*

| # | Item | Route (target, English) | Today | Who sees it ([PRM](../product/01-roles-permissions.md)) |
| --- | --- | --- | --- | --- |
| 1 | Dashboard | `/dashboard/` | Built (to change per D-65, [SCR-040](screens.md)) | All team roles |
| 2 | Clients | `/clients` | Built | All team roles (assigned clients) |
| 3 | CRM | `/crm/leads/` | Built; columns change per D-74 (route kept, G-35) | Owner; account manager with CRM access |
| 4 | Finance | `/finance` | Not built | Owner only (D-38) |
| 5 | Onboarding | `/onboarding` | Built; not a sidebar item (D-162) | Owner, account managers |
| 6 | Team | `/accounts/team/` | Built (route kept, G-35) | Owner manages; team roles see profiles (G-24) |
| 7 | Agenda | `/tasks/` | Tasks built; becomes the Agenda per D-72 (route kept, G-35) | All team roles |
| 8 | Brand X-ray | `/clients/:id/xray` (the item opens it for the selected client, or a client picker; PROPOSAL) | Not built (briefing built) | Team roles with access to the client (G-27) |
| 9 | Board | `/content/board/` | Built; columns change per D-54 (route kept, G-35) | All team roles |
| 10 | Approvals | `/approvals` | Not built as a team screen | All team roles (assigned clients); the link panel only for the owner and account managers (POR-019) |
| 11 | Calendar | `/content/calendar/` | Built; views change per D-73 (route kept, G-35) | All team roles |
| 12 | Boosts | `/boosts` | Not built | Owner, account managers (G-25) |
| 13 | Reports | `/reports` | Built | Per role matrix |

Moving the built routes to the target paths is PROPOSAL (English-route rule); old paths redirect. Route names for the client side: [POR](../modules/client-portal.md) (`/portal`, `/review/<token>/`).

## Evidence

- Breadcrumbs show on desktop (SCR-001, UXC-27): the hidden default now comes before the desktop rule in `web/static/css/app.css` (it used to win and hide the trail). Source check: `apps/core/tests/test_breadcrumb_css.py`. Browser check still needed.
- `apps/core/tests/test_public_site.py`: public entry, Portuguese text, protected
  dashboard, existing sign-in/logout, portal isolation, active entries, CRM grant,
  contact validation, CSRF, URL encoding, escaping and absence of outgoing email.
- `apps/core/tests/test_theme_toggle.py`, `test_theme_contrast.py`, `test_i18n.py`:
  theme controls, existing contrast pairs and language selection/catalog.
- NAV-012: Chrome layout checks on the rendered Django pages at 320–1440 px
  covered the closed and open menus, board columns and long table values in
  English and Portuguese.

## Behavior rules

- **NAV-010** Filters reflected in the URL when possible.
- **NAV-011** Back preserves context; navigation keeps the selected client.
- **NAV-012** No unnecessary horizontal scrolling on desktop or mobile. *Changed 2026-12-29 (D-164): the leads and production boards keep their columns side by side on phones and scroll inside their own area; the page does not.*
  Workspace menus fit within the viewport. The leads and production boards wrap
  their stage columns into rows as space narrows and stack them on phones.
- **NAV-013** Forms, uploads, alerts and confirmations work by touch and keyboard. *Not checked by a test: forms, questions and drag were tried by keyboard and emulated touch on 2026-12-29; a real phone is still open.*
- **NAV-014** Filter bars on the board, content list and calendar are collapsed by default and open when a filter is set (D-29). Confirmed (D-29): keeps phones free of a permanent filter block, and keeps the active filter visible. *Changed 2026-12-29: on the calendar the client is always visible and required (CAL-045); the other filters stay folded, and the ones in use are shown (NAV-027).* *Changed 2026-12-29 (D-185): every list uses the same panel (`web/templates/components/filter_bar.html`), boosts included; the filters in use are chips, each with its own remove button, and one button clears all.*

## Main flow

```text
LOGIN
  └── DASHBOARD
        ├── CLIENTS → Client → Briefing → Strategy → Calendar → Content
        ├── PRODUCTION → Kanban → Detail → Internal review → Client approval
        ├── CALENDAR → Item → Preview → Scheduling/Publishing
        ├── CRM → Lead → Diagnosis → Proposal → Contract → Onboarding → Client
        ├── METRICS → Report → Learnings → Next planning
        ├── INTELLIGENCE → DNA / Lab / Radar / Pulse / Trends / Updates
        ├── FINANCE → Costs → Margins → Alerts
        └── SETTINGS → Team / Permissions / Integrations

CLIENT PORTAL (restricted access)
  └── Home → Approvals → Content detail → Approve or request changes
           → Calendar → Results → Files
```

MVP flow after the SocialMind simplification (2026-12-15, D-52; replaces the internal part above for the MVP):

```text
LOGIN (accounts activated by email, D-80)
  └── DASHBOARD (today first)
        ├── CLIENTS → Client record (General / Social networks / Administrative) → Brand X-ray
        ├── CRM board → Contrato fechado → make a client → ONBOARDING checklist
        ├── BOARD → Post (Information / Media links / Status + notes / Feedbacks)
        │          → Aprovação → client review (portal or link) → Aprovado → Programado → Publicado
        ├── APPROVALS → links panel, filters, grid or list
        ├── CALENDAR (month / week / five days) → post quick preview
        ├── AGENDA (people × days / month)
        ├── FINANCE (owner) → entries, cash flow, annual view
        ├── BOOSTS ledger
        └── Person menu → Account / Settings / Audit / Companies

APPROVAL LINK (/review/<token>/) → Waiting / Approved → Approve or request adjustment → chats
```

## Acceptance criteria

- [ ] Login and dashboard work on desktop and mobile without unnecessary horizontal scrolling.
- [ ] Kanban has columns side by side on desktop and mobile, and a card can be dragged by touch (changed 2026-12-29, D-164). *Checked in an emulated phone only.*
- [ ] A client approves/requests a revision on mobile in a few steps, with readable art/video and caption.
- [ ] Calendar: month/week on desktop; on mobile a month with the number of items per day, the day's list on tap, and compact filters (D-172). *Checked in an emulated phone only.*
- [ ] Client context is kept while navigating and going back.
- [ ] Forms, uploads, alerts and confirmations work by touch and keyboard.
- [x] The sidebar is one flat list in the NAV-021 order, showing only built items the person may open; a creative never sees Finance or Boosts (NAV-021).
- [x] Settings and audit log are in the person menu (NAV-022); companies and account were already there.
- [x] The phone bottom bar shows Home, Clients, Calendar, Agenda, More (NAV-023).
- [ ] The WhatsApp button shows bottom right for team users only, opens `wa.me` in a new tab, and is absent when `SUPPORT_WHATSAPP_NUMBER` is empty, in the portal and on the link page (NAV-025). *Evidence: `apps/accounts/tests/test_support_and_legend.py` covers team users, client persons, an empty number and the public sign-in page. Not yet checked: bottom-right placement (CSS), the portal and the link page.*

## Open decisions

- SocialMind simplification decided 2026-12-15: D-53 sidebar, D-66 WhatsApp support button; G-01, G-14 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- D-02 Desktop sidebar items and D-03 Mobile bottom bar: settled for the MVP by D-53 and G-01 (NAV-021, NAV-023).
- D-35 Candidate sidebar: superseded 2026-12-15 by D-53 and G-01. D-38 Financeiro visibility: owner only (decided 2026-12-01).
