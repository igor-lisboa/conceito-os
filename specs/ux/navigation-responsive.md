---
id: nav
status: draft
phase: MVP
version: 1.7
updated: 2026-12-10
---

# Navigation and responsiveness

## Platforms (approved decision)

- **NAV-001 Desktop**: primary experience; reference width ≥ 1024 px, prioritizing 1280–1440 px; sidebar and dense tables.
- **NAV-002 Mobile**: truly responsive (360–430 px), not a shrunk desktop.
- **NAV-003 Tablet**: NO dedicated experience, layouts or tests at this stage; if opened on a tablet, one of the responsive variants shows, with no specific optimization promised. **Do not build a separate tablet interface.**
- **NAV-004** Both allow: sign in, browse clients/tasks/content/calendar, approve/reject materials, receive alerts and follow indicators. Advanced strategy editing, bulk CRM, reports and settings prioritize desktop, but stay reachable on mobile through simplified flows when essential.
- **NAV-005** Browsers: current Chrome, Safari, Edge, Firefox; test Safari on iPhone and Chrome on Android.
- **NAV-006** Priorities: accessibility, keyboard, contrast, touch targets, offline/error states.

## Desktop (≥ 1024 px)

- Three-zone layout: persistent sidebar 220–260 px; top bar with global search, organization and client selector, notifications, help and account menu; fluid work area with content up to 1440 px.
- Sidebar (PROPOSAL unifying the two lists in the source, D-02): Home, CRM, Clients, Planning (strategy), Content, Production, Calendar, Metrics, Intelligence, Finance, Library, Administration (settings).
- Breadcrumbs on deep pages; tabs on the client page.
- Side panels for short edits; full screen for strategy creation and content editing.
- Clicking a number on the dashboard opens the module list already filtered.
- Never lose content when switching sections.
- **NAV-007** Unauthorized modules are hidden, and the server blocks them as well.
- **NAV-008** On desktop the sidebar can be hidden from the top bar, so the work area takes the full width. The choice is kept on the device (browser storage) and applied before the page is painted. It is a layout choice only: no content, route or permission changes, and on mobile the menu stays a drawer. *Built 2026-12-10, requested by Igor Lisboa; pending Beatriz's confirmation.*

## Mobile (360–430 px)

- Compact top bar with organization/client context; notifications in the header.
- Bottom bar (PROPOSAL per source §18.1, D-03): Home · Clients · Calendar · Tasks · More ("Início · Clientes · Calendário · Tarefas · Mais"); other modules under More. The source §15.1 had "Alerts" as a tab instead; the proposal keeps alerts in the header.
- Client page as tabs/segments: Summary, Strategy, Content, Metrics, Files, Approvals.
- Kanban → list by selectable status; tables → cards; filters in a drawer; calendar as daily/weekly agenda.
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
- **NAV-017** Desktop navigation groups currently implemented modules in a
  persistent sidebar (workspace, planning and owner administration). CRM visibility
  follows the per-person capability. Client users see only portal destinations.
  The top bar contains section context, notifications, a single sun/moon theme
  button and an account menu containing account, security, language and POST logout.
  The theme button has an accessible action label and remembers the choice.
- **NAV-018** Below 1024 px, a fixed bottom bar uses icons, text labels and an active
  state: Home, Clients, Calendar, Tasks, More. The client variant uses Approvals,
  Calendar, Files, Contact, More. More opens the full navigation drawer; Escape,
  close and backdrop dismiss it, focus stays inside while open and returns to the
  opener when dismissed. The bottom bar is hidden on desktop and public pages.

This implements the currently available module subset; it does not introduce the
future sidebar destinations proposed above or resolve their full scope (D-02).

## Candidate sidebar from Beatriz's mockups (received 2026-12-01)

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
- **NAV-020** Nothing in the candidate list is built until D-35 is decided; the current shell stays as implemented under NAV-017.

## Evidence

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
- **NAV-012** No unnecessary horizontal scrolling on desktop or mobile.
  Workspace menus fit within the viewport. The leads and production boards wrap
  their stage columns into rows as space narrows and stack them on phones.
- **NAV-013** Forms, uploads, alerts and confirmations work by touch and keyboard.
- **NAV-014** Filter bars on the board, content list and calendar are collapsed by default and open when a filter is set (D-29). Confirmed (D-29): keeps phones free of a permanent filter block, and keeps the active filter visible.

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

## Acceptance criteria

- [ ] Login and dashboard work on desktop and mobile without unnecessary horizontal scrolling.
- [ ] Desktop Kanban has columns; mobile has lists filterable by stage, no horizontal dragging.
- [ ] A client approves/requests a revision on mobile in a few steps, with readable art/video and caption.
- [ ] Calendar: month/week on desktop; daily agenda and compact filters on mobile.
- [ ] Client context is kept while navigating and going back.
- [ ] Forms, uploads, alerts and confirmations work by touch and keyboard.

## Open decisions

- D-02 Desktop sidebar items (see candidate list above; now D-35). D-03 Mobile bottom bar.
- D-35 Candidate sidebar: CRM, Automações, Biblioteca, Impulsionamentos, simulador de feed. D-38 Financeiro visibility.
