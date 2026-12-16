---
id: sim
status: draft
phase: MVP
version: 1.2
updated: 2026-12-15
---

# Simplification plan: learning from SocialMind

Beatriz reviewed a competitor, **SocialMind** (socialmindapp.com.br, a Brazilian agency-management app made "by social media people, for social media people"). The review, with screenshots of the public site and of the product demo video, is in the Google Doc [SocialMind review](https://docs.google.com/document/d/1C_m5qKFHdLgGXgLxU4f1_pyOh_sW5p2snvqPCWKJg-I/edit) (2026-12-15).

**Direction (Igor Lisboa, 2026-12-15):** the platform is not in production yet, so every module is steered toward SocialMind's simple approach: short forms, a few clear columns, one-click actions, and today-first screens. **Our design, colours and brand stay as they are** ([design system](../ux/design-system.md)); only flows, fields and screen structure change.

Things Beatriz and Igor already said they want:

- **Client review:** the client chats with the team in real time on the post. Approving without a login is an option chosen per client. When a client needs more than one approval, its people sign in so we know who approved.
- **Money:** the SocialMind finance (entries, cash flow, annual view).
- **Posts and tasks:** the SocialMind board, post form, team agenda ("Pauta") and the way they are tracked.
- **Leads:** the SocialMind CRM kanban.
- **Board moves:** cards are dragged Trello-style, and every move is logged: who, when, from where to where, with an internal note (Beatriz, in the review doc).
- **Media:** we keep only the link to the media, not the file (Beatriz, in the review doc; already how PRO-018 works).
- **Support:** a WhatsApp button at the bottom right. It goes to Beatriz's WhatsApp for now and can be changed later (Beatriz, in the review doc).

The questions were answered on 2026-12-15 (section 3). Gaps were filled by Claude's calls (section 4). Items marked PROPOSAL are suggestions.

## 1. What SocialMind does, area by area, and where we stand

### 1.1 Navigation

**SocialMind:** one flat sidebar with 14 items: Dashboard, Clientes, CRM, Financeiro, Onboarding, Equipe, Pauta, Raio-X da Marca, Planejamentos, Aprovações, Calendário, Impulsionamentos, Logins e Senhas, Acessos. It can be collapsed, and the person and their role sit at the bottom. Which items show depends on the subscription plan. A floating "Suporte" WhatsApp button appears on every screen.

**Ours:** the shell from NAV-017. The candidate 12-item sidebar of D-35 is not built: it has Mia and Analytics, and CRM sits under Clients.

### 1.2 Dashboard: "I started my day, what do I do today?"

**SocialMind:**
- A greeting and today's date.
- Five counters: Active clients, Waiting for approval, Approved, In adjustment, Scheduled/Posted.
- "Posts of the day": thumbnail, network, client, title and stage.
- Clicking a post opens a read-only preview: image, network, stage, date, caption and the client's adjustment comment.
- No charts and no date range.

**Ours (SCR-040):**
- KPI cards: active clients, scheduled content, pending approvals, productivity.
- "Meu dia" (the person's tasks).
- Empty blocks for Mia Insights, clients that need attention and content performance. They wait for D-37 numbers that were never supplied.

### 1.3 Clients

**SocialMind list:** counters (total, active, inactive), one search box (client, contact person, niche), filter chips (All, Active, Inactive) and client cards. Each card shows the logo, the contact person, the status, the niche and the client's network icons.

**SocialMind client form:** a modal with three tabs, each saved on its own.

| Tab | Fields |
| --- | --- |
| General | logo, contact person, company, legal name, CNPJ, niche, phone, address, postcode (CEP) |
| Social networks | checkbox cards for Instagram, Facebook, TikTok, YouTube and LinkedIn; a checked card asks for the @handle (no passwords) |
| Administrative | plan, monthly fee, start date, contract period, due day, notes, contract (PDF), active/inactive switch, "generate approval link" |

**Ours:**
- Name, contact email, approval setting and rule (CLI-010, CLI-012).
- Briefing: objective, audience, tone of voice, competitors, notes.
- Brand assets as links, campaigns, archive.
- No niche, legal or company data, fee or social handles.

### 1.4 Production board ("Planejamentos")

**SocialMind board:**
- One kanban with 11 coloured columns, each showing its count: Cronograma, Revisão de copy, Copy aprovada, Gravação, Edição, Design, Revisão, Aprovação, Ajuste, Aprovado, Programado.
- "Programado" groups its cards into month folders, so the board stays clean.
- Filters: client, assignee and month. "Clear filters" appears only when a filter is set.
- A card shows the cover, client, title, labels, network icon, date, stage and assignees' initials.
- Cards are dragged freely between columns.
- Only cards in "Aprovação" are visible to the client.

**Ours:**
- Ten technical states, shown as 9 stages (PRO-001).
- Dragging is allowed only on the four manual moves (D-28, PRO-017). Approving, scheduling and publishing happen on the piece page.

### 1.5 New post form

**SocialMind:** one modal with four tabs and a fixed Save/Cancel footer.

| Tab | Fields |
| --- | --- |
| Information | client \*, post date \*, title \*, networks (multi-select chips, at least 1), format (chips: Estático, Carrossel, Reels, Reels teste, Shorts, Lo-fi, Story, Roteiro, Artigo), assignees (avatar picker, at least 1), card text ("Conteúdo dos cards": one text per carousel slide, separated by "—"), caption (character counter), art reference (URL, Drive folder or description) |
| Uploads | images, videos, documents; script document |
| Status | the 11 stage chips; internal notes marked "not visible to the client" |
| Feedbacks | the client's comments (an open conversation with the client) |

**Ours:**
- Fields: client, title, one channel (Instagram or TikTok), one format (Feed, Carousel, Reels, Stories, TikTok video), campaign, one owner, optional planned date, caption, CTA, script and media link.
- Every save makes a new version, and versions can be compared.
- Comments are internal. The portal shows only comments written by client-role people, so **today the team cannot answer the client where the client sees it**.

### 1.6 Approvals

**SocialMind, team side:**
- An "Approvals" screen with a "links for clients" panel: one fixed link per client and a Copy button.
- Filters: client, month and status, with a grid/list toggle.
- The client's adjustment comment appears on the card itself ("Ajuste solicitado: …").

**SocialMind, client side:**
- The link opens without a login.
- The page shows a greeting, a pending counter, Waiting (n) / Approved tabs, a list/calendar toggle and a network filter.
- Each post shows its preview, network, format, a friendly date, the title and the caption, with two large buttons: "Solicitar ajuste" and "Aprovar".
- Requesting an adjustment moves the card to "Ajuste", and approving moves it to "Aprovado".
- What the link page does not show: who approved (it does not know), when the link expires, or how to revoke it.

**Ours:**
- A signed-in portal with one or several approvers (PRO-022, POR-011).
- History per version, and re-approval after an edit (PRO-013, PRO-024).

### 1.7 Calendar

**SocialMind:**
- A month grid with a client filter and chips coloured by stage, using the same colours as the board.
- A legend, "+N more", and a "Posts of day N" pop-up.

**Ours:**
- Month, week and agenda views with many filters.
- Tasks are shown too (CAL-012), and status appears as emoji and colour with a legend (CAL-013).

### 1.8 Team agenda ("Pauta")

**SocialMind:**
- A "team demands calendar" with two views: a grid (people × days of the month) and a month calendar.
- Filters: collaborator and client.
- Coloured tags: Planejamento, Arte, Captação, Edição, Aprovação, Programação.
- The new-task form has title \*, collaborator, date \*, client (optional), tag and notes.

**Ours:** tasks with title, owner, due date, optional client and piece, and done. There are no types and no people × days view.

### 1.9 CRM

**SocialMind:**
- A kanban with six columns: Entrar em contato, Frio, Morno, Quente, Contrato fechado, Declinou.
- Each column shows a count, and an empty column says "Nenhum prospect". Cards are dragged between columns.

**Ours:** five stages (new, contacted, meeting, won, lost; decision CRM-001 13A). The spec text still describes a nine-stage pipeline with an approved-approach rule.

### 1.10 Finance

SocialMind has three tabs on one page.

**Entries ("Lançamentos"):**
- Table columns: description, type (income/expense), category, amount, due date, status (Pago, Pendente, Atrasado; changed in the row), optional client, and actions.
- An opening balance per month, labelled "not counted as income".
- The entry form has description, type, category, amount, due date, status, optional client, "repeats?" and notes. "Repeats?" asks for the day of the month and the frequency, then creates the entries for the next 12 months.
- Categories: Caixa, Despesas operacionais, Despesas variáveis, Despesas outros, Investimentos, Impostos, Despesas administrativas, Receita recorrente.

**Cash flow:** for the month, the opening balance, total income, total expenses, profit (income − expenses) and closing balance (opening + profit), plus income and expenses by category. Totals count pending and paid entries alike.

**Annual view:** a bar chart per month, yearly totals and a 12-month table.

**Ours:** FIN is P2 and complex (contracts, hours, margin, Pulse). Only the owner sees finance (D-38).

### 1.11 Onboarding and offboarding

**SocialMind:**
- One page with a client selector and an Onboarding/Offboarding toggle.
- Progress is shown as a %, a bar and "X of Y steps".
- Steps sit in four colour-coded areas, each with its own counter: Administrativo, Financeiro, Atendimento, Operacional.
- Each step is ticked with one click and has a note field. A custom step can be added inline, per client.

Default onboarding steps seen:

| Area | Steps seen |
| --- | --- |
| Administrativo | contract signed, briefing received, client registered |
| Financeiro | invoice (NF) data collected, fee entered in finance, first payment set up |
| Atendimento | kickoff meeting, WhatsApp group created, social network access requested, Meta Business Suite access requested |
| Operacional | first content plan created, visual identity mapped, logins and passwords registered |

Some steps were cut off in the screenshots.

Offboarding steps seen: termination signed, end date set, financial items settled, last invoice issued, closing meeting held, final feedback collected, social network access returned or removed, files delivered to the client, logins removed.

**Ours:** ONB-006 configurable checklist, P2.

### 1.12 Team and access

**SocialMind "Equipe" (team):** cards with initials, job title and birthday (day and month). The form has full name \*, job title \* (Diretor, Head de operações, Head de conteúdo, Atendimento, Assistente de atendimento, Social media, Planejamento de conteúdo, Designer, Videomaker, Editor de vídeos, Fotógrafo, Produtor audiovisual), birth date, phone and responsibilities.

**SocialMind "Acessos" (access):** three workspace-wide roles, Admin, Editor and Viewer ("Visualizador"), each with a one-line description, and an "invite member" button. There is no per-client restriction.

**Ours:** five roles plus flags and per-client access (the client wall, SEC-017). The team page shows role, CRM access and clients.

### 1.13 Brand X-ray ("Raio-X da marca")

**SocialMind:**
- A client selector, with an empty state until a client is chosen.
- Four free-text cards: Diagnóstico, Persona, Análise de concorrência, Objetivo.
- An action plan: a list of items whose status cycles To do → In progress → Done → To do with one click. Done items are struck through. Items are added and deleted inline.

**Ours:**
- The briefing (objective, audience, tone, competitors, notes).
- STR and BRD are large P2 modules: versions, sources, AI and moodboards.

### 1.14 Paid boosts ("Impulsionamentos")

**SocialMind:**
- A manual ledger with filters for month and client.
- Fields: date, client, theme, content link, audience, metric (e.g. followers), budget, duration in days, before, after, total spent, status, phase and result.
- New = after − before, and cost per result = spent ÷ new. A totals row sums the table.

**Ours:** left out of the roadmap (D-39).

### 1.15 Logins and passwords

**SocialMind:** stores, per client, the platform (social networks plus Google Ads, Meta Ads, Analytics, Canva, Notion, Trello, WordPress, Shopify and others), the login and **the password** (masked field with a show button), plus notes.

**Ours:** a product invariant forbids it. We never ask for or store social network passwords (SEC-014, ONB-007).

## 2. Layout patterns to copy (PROPOSAL, accepted with D-52)

These change layout and wording only, keep our design tokens, and do not touch rules or permissions:

- Counters on every list header and board column, e.g. "7 posts", "4 prospects in the funnel".
- Friendly empty states with an icon and the next step, e.g. "No post approved yet. Approved posts will appear here."
- "Clear filters" shown only when a filter is set.
- Clickable chips instead of dropdowns for networks, format and stage, and an avatar picker for people.
- Example placeholders ("Ex: …") and input masks (phone, CNPJ, CEP, money in R$ with a comma) instead of help paragraphs.
- A live character counter on the caption.
- One colour per stage, the same on the board, calendar, badges and legend, always with the text label too (DSG-014; our colours, not theirs).
- Month folders for finished posts on the board.
- A read-only quick preview of a post when it is clicked on the dashboard or calendar.

Mistakes of theirs to avoid:
- Money written with a dot ("R$ 10.00").
- "1 campanhas".
- English words in the pt-BR interface ("Owner").
- Two stage colours that look almost the same.
- Brand pink used as small text.
- Off-by-one checklist counters.
- The platform's brand, not the agency's, on the client's approval page.

## 3. Decisions (answered 2026-12-15)

Igor Lisboa answered all 29 questions on 2026-12-15 and asked Claude to fill the remaining gaps without further questions ("auto mode"). Each answer is recorded in [risks-open-decisions](risks-open-decisions.md) as D-52 to D-80. Question *n* is D-(51+*n*). The calls Claude made to fill gaps are listed in section 4 as G-NN (G-29 to G-36 were added the same day, while the specs were updated); they are binding until Igor or Beatriz steer them, and the specs mark them "Claude's call (G-NN)". All of it is pending Beatriz's confirmation, like the earlier answers by Igor.

The module specs own the rules; this section is the record of what was decided and why.

### D-52 MVP scope: answer 1C

Everything from the review goes into the MVP before go-live: board, post form, chat, approval links, dashboard, support button, client record, finance, team agenda, calendar, CRM board, onboarding and offboarding, people profiles, brand X-ray, boosts ledger and account activation. The heavy parts the answers moved later stay later: finance hours, margin and Pulse (D-68), and the full strategy and identity modules (D-78).

### D-53 Sidebar: answer 2A, keeping our sidebar style

A flat list showing only what is built and what the person may open. The look of our current sidebar does not change. Order: see G-01.

### D-54 Board columns: answer 3A, extended

- **Default.** SocialMind's 11 columns plus Publicado are the standard: Cronograma, Revisão de copy, Copy aprovada, Gravação, Edição, Design, Revisão, Aprovação, Ajuste, Aprovado, Programado, Publicado. Finished posts are grouped in month folders.
- **Customizing.** Each agency may reorder, rename, add and remove columns.
- **Reset.** A "Restore standard columns" button brings the default back.
- **Unset.** When a column is removed, its cards go to an "Unset" column. Unset shows only while it holds cards. The card's status history is kept, so the team can check where the card was and move it to the right column.
- **Publicado.** The final success column cannot be removed, renamed or moved, and it is always last.
- **Reverses D-19.** Which columns carry rules is decided in G-02.

### D-55 Dragging: answer 4B, with reasons and approval progress

- **Free drag.** Cards drag freely between columns, Ajuste and Aprovado included.
- **Reason.** Moving a card into Ajuste or Aprovado by hand needs a written reason.
- **Approval progress.** When the client's approval rule needs more than one approval, the card shows how many approvals are still pending, who approved, who asked for changes, and which approvers have seen the post.
- **History.** Every move, approval and view is kept in the history.
- **How a manual approval counts.** See G-03.

### D-56 Networks: answer 5A

A post has at least one network. The networks are Instagram, Facebook, TikTok, YouTube and LinkedIn. One approval covers all of the post's networks.

### D-57 Assignees: answer 6A

A post has at least one assignee and may have several. All of them are notified.

### D-58 Post date: answer 7A, with two changes

- **Required.** The post date is required when the post is created.
- **Reason stays required.** Every date change needs a reason, every time. D-27 stays.
- **Versions stay visible.** Versions, the history and the compare page stay as they are today. They are not hidden.

### D-59 Post form: answer 8A

- **Tabs.** The new-post modal has four tabs: Information, Media links, Status with internal notes, and Feedbacks (the client chat).
- **Formats.** The nine SocialMind formats replace ours.
- **New fields.** Card text and art reference are added.
- **Versions.** Every save that changes what the client sees still makes a version.

### D-60 What the client sees: answer 9A

**Shown to the client:** media, networks, format, date, title and caption.

**Hidden from the client:**
- card text
- art reference
- internal notes
- move history
- assignees (G-07)

### D-61 Approval without login: answer 10, Igor's own rule

- **The setting.** The client record has a checkbox "Allow approval without login".
- **Rule when ticked.** The approval rule is fixed at one approval (minimum and maximum 1): the first approval approves the post.
- **Evidence kept.** Every decision made through the link records:
  - the typed name (G-08)
  - date and time
  - IP address
  - device and browser
  - the link used
  - the approved version

  This is kept in case a question is raised later.
- **When not ticked.** The client's people sign in, and the configured rule applies (any, all, or minimum N; PRO-022).

### D-62 Approval link: answer 11, Igor's own rule

- **Expiry setting.** The client record has a checkbox "Approval link expires". Unticked, the link does not expire. Ticked, it expires after a number of days: 30 by default, editable per client.
- **Kept history.** We keep:
  - the past links: created, expired or revoked, by whom
  - who opened each link: date and time, IP, device, and the typed name when one was given
- **Login required.** If the client needs a login, the link only shows content after the person signs in.
- **No login.** If not, anyone with a valid link can open it, approve and request adjustments.
- **Revoke and regenerate.** See G-09.

### D-63 Chat: answer 12B

- **Two chats.** One chat per post (the Feedbacks tab) and one general chat per client.
- **Who sees them.** Both are seen by the client's people and by the team members who can see that client.
- **Internal notes.** They stay separate and are never shown to the client.

### D-64 Real time: answer 13A, configurable

- **Polling.** The chat and the approval status refresh by polling every N seconds. N is a setting with a default value (G-12).
- **Zero means live.** When N is 0, the app tries a live connection by websocket.
- **Fallback.** If the live connection cannot be opened, the app falls back to polling and logs it.
- **Hosting limit.** Our hosting (Vercel) does not keep websocket connections open, so 0 only works on a host that does (G-12).

### D-65 Dashboard: answer 14A

- **Layout.** Today first: a greeting and date; five counters; today's posts with a quick preview; my tasks today.
- **Removed.** The Mia, attention and chart blocks are taken out.
- **D-37.** Its dashboard formulas are no longer needed for the MVP.

### D-66 WhatsApp support button: answer 15C

- **Where the number lives.** In an environment variable only. The initial value is Igor Lisboa's number, given on 2026-12-15 and set in the hosting settings, not in the code. Beatriz's number replaces it later.
- **The button.** It opens WhatsApp directly, in a new tab.

### D-67 Client record: answer 16A, editable

- **Three tabs.** General, Social networks (with handles) and Administrative.
- **Contract.** A link or free text.
- **Fee to finance.** The monthly fee creates the recurring income in Finance automatically.
- **Editable.** Each generated entry can be edited when something happens, such as a discount, a different due date, or a skipped month.

### D-68 to D-71 Finance: answers 17A, 18A, 19A, 20A

- **Scope.** SocialMind's finance is in the MVP, owner only: entries, recurring entries, cash flow and annual view. FIN-001, FIN-002 and FIN-008 (hours, margin, Pulse) move to a later phase.
- **Totals.** Realized (paid) and Forecast (paid plus pending) are shown side by side.
- **Categories.** A default list, split by type, that the owner can edit.
- **Opening balance.** Carried over from last month's closing balance, and typed by hand only for the first month or to correct it.

### D-72 Team agenda (Pauta): answer 21A

- **Fields.** Title\*, date\*, one person, client, tag, notes, and a done tick.
- **Tags.** Six fixed, coloured tags: Planejamento, Arte, Captação, Edição, Aprovação, Programação.
- **Views and filters.** Two views: people × days, and month. Filters by person and by client.

### D-73 Content calendar: answer 22A, with two extra views

- **Month grid.** Client filter, stage colours with a legend, "+N more", and a "posts of the day" pop-up.
- **Week view.** Sunday to Saturday.
- **Five-day view.** Two days before, today, and two days after.
- **Tasks.** They leave the content calendar (reverses CAL-012) and live in the team agenda.
- **Phone.** It keeps the daily agenda.

### D-74 CRM: answer 23A

- **Columns.** Entrar em contato, Frio, Morno, Quente, Contrato fechado, Declinou.
- **Drag.** Free, with every move logged.
- **Contrato fechado.** It offers "make a client and start onboarding".
- **Opt-out.** It still blocks contact.
- **Reverses** CRM-001 answer 13A.

### D-75 Onboarding and offboarding: answer 24B

- **Steps.** Fixed default steps in four areas, plus custom steps per client added inline.
- **Progress.** A note per step and a progress percentage.
- **Accesses.** The step "logins and passwords registered" becomes "accesses granted", and offboarding's "logins removed" becomes "accesses removed".
- **Missing steps.** ~~Beatriz sends the steps that were cut off in the screenshots.~~ D-81: the current lists stay as the standard; D-82: a default step can be hidden per client.

### D-76 People profile: answer 25A, extended

- **Team members.** Job title, birthday (day and month, plus a "birthday today" note on the dashboard), phone, responsibilities and notes.
- **Client people.** Client people with a login get the same fields: job title, birthday, phone and notes.
- **Lawyer gate.** The D-45 lawyer gate applies before real personal data is entered.

### D-77 Roles: answer 26A

We keep our roles and the per-client access (client wall). The access screen shows a short legend, one line per role.

### D-78 Brand X-ray: answer 27A

- **One page per client.** It holds four cards (Diagnosis, Persona, Competition analysis, Objective), plus Tone of voice.
- **Action plan.** Simple items: To do → In progress → Done.
- **Briefing.** The briefing becomes this page.
- **Later.** The full strategy (STR) and identity (BRD) modules stay in their later phases.

### D-79 Paid boosts: answer 28A (reopens D-39)

- **The ledger.** A manual ledger in the MVP.
- **Calculated.** New results (after − before), cost per result, and a totals row.
- **Option lists.** Decided by D-83: metric, status, phase and result lists from the SocialMind screenshots.

### D-80 Logins and passwords: answer 29, Igor's own rule

- **No password storage.** No password of a social network or any other tool is stored. There is no "Logins e Senhas" page.
- **Client access.** Client people use their own login, as today.
- **Nobody sets a password for anyone.** Every new account (team member, client person, company owner) gets an activation email with a link to set its own password, like the "forgot password" email.

### Second round: D-81 to D-89 and D-41 (answered 2026-12-15)

Igor Lisboa answered the questions for "things that need someone else" on 2026-12-15 (numbers below are that list's). Beatriz confirms them herself (answer 10); nothing else is needed from Claude for that.

- **D-41 closed.** 7A: invoices stay two tables, one per financial context (D-11 stands; the one-table answer 12b is withdrawn). 8A: the four-tab post modal (PRO-050) is the phone editor, so 12f is closed by D-59. 9A: the grace period is one environment variable, default 3 days (12a; D-09 changed). 12c is superseded by D-54, 12d is answered by D-84, 12e and 12g are confirmed.
- **D-81 Onboarding and offboarding default steps (1A, 2A).** The current default lists ([ONB-013](../modules/proposals-contracts-onboarding.md)) stay as the standard; they can change later. Each client's checklist can add its own steps.
- **D-82 Hiding a default step (3B).** A default step can be hidden on one client's checklist. Hiding is logged and can be undone; the hidden step leaves the percentage.
- **D-83 Boost option lists (4–6, with SocialMind screenshots).** Metric: Seguidores, Mensagens, Cliques. Status: Análise, Ativo, Finalizado (new boosts start in Análise). Phase: Validação, Análise, Movimento, or empty. Result: Escala, Troca de post, or empty. Replaces the G-25 PROPOSAL lists.
- **D-84 Stage colours (11A, 12A, 14A).** All work columns share one colour; each rule column has its own. Publicado moves to a dark blue, so it no longer looks like Aprovado. Claude derived the dark-theme values; the designer approves or changes them ([DSG](../ux/design-system.md)).
- **D-85 Failed publication is Ajuste (13A, Igor's rule).** A failed publication is not a separate badge: the card goes to the Ajuste column with the failure as its message, in the Ajuste colour. See G-38.
- **D-86 Legal bases (15A to 18A).** Approval-link evidence (IP, device, typed name): contract performance, kept as long as the approval record, anonymized at contract end or on request. Birthday and phone: optional fields, contract performance. The lawyer still confirms before real data (gate DLV-006).
- **D-87 Birthday celebration (17, Igor's rule).** On their birthday, a person sees fireworks and a birthday animation when they open or refresh a screen; other people see a 🎂 after that person's name. See G-39.
- **D-88 Providers (19 to 21).** Production database: Igor handles it (out of Claude's scope). Email: Resend with a verified Conceito domain (20A). Live websocket mode: stay on Vercel with polling; decide after go-live (21A).
- **D-89 Time zones (Igor's request).** The company keeps its time zone, and each user may have their own. The list of time zones grows from 8 Brazilian entries to the full world list. See G-40 and G-41.

## 4. Calls made by Claude to fill gaps (G-NN, steerable)

*Confirmed by Beatriz on 2026-12-16 (DLV-001): all G-01 to G-41 as recorded. G-28 and G-29's basis are replaced by D-91 and D-93 for the approval link.*

Igor asked for no more questions on 2026-12-15. Where an answer left a gap, Claude chose the option below. Each one can be changed by saying "G-NN: …".

| # | Gap | Call |
| --- | --- | --- |
| G-01 | Sidebar order and items that SocialMind has no place for | **Order:** Dashboard, Clients, CRM, Finance, Onboarding, Team, Agenda, Brand X-ray, Board, Approvals, Calendar, Boosts, Reports.<br>**Elsewhere:** Settings, audit log, companies (platform admin) and the account page sit in the person menu at the bottom.<br>**Phone bottom bar:** Home, Clients, Calendar, Agenda, More (D-03, with Tasks renamed Agenda). |
| G-02 | Which columns carry rules | Every column has a fixed **kind**: work, client approval, adjustment, approved, scheduled or published.<br>**Defaults:** Cronograma to Revisão are work; Aprovação is client approval; Ajuste is adjustment; Aprovado is approved; Programado is scheduled; Publicado is published.<br>**Custom columns:** always work.<br>**Removable:** any work column.<br>**Rule columns:** Aprovação, Ajuste, Aprovado and Programado can be renamed and reordered but not removed, because client approval and scheduling depend on them.<br>**Publicado:** cannot be changed at all.<br>**Unset:** a card goes there only when its work column is removed.<br>**Technical states:** they stay underneath (EVT). The column is the label the team sees. |
| G-03 | How a manual move to Aprovado counts when the rule needs several approvals | The team member writes the reason and picks which client approver(s) gave the approval outside the platform (e.g. "Ana approved on WhatsApp"). Each pick counts as that approver's approval and is marked **manual**, with the team member and reason kept.<br>**Rule met:** the card enters Aprovado.<br>**Rule not met:** the card stays in Aprovação and shows "X of N approved", who is pending and who has seen it.<br>**"Any one" rule, or no-login link mode:** one manual approval with a reason is enough. |
| G-04 | Who may drag into Aprovação (send to the client) | Only people allowed to approve internally today: owner and account manager. Creatives and freelancers drag between work columns only. This keeps the internal review rule (PRO, PRM). |
| G-05 | Programado, Publicado, and failed publishing | Dropping in Programado asks for the date and time, and needs the post approved when the client requires approval. Dropping in Publicado asks for the published link (TD-S6). ~~A failed publication shows a red "Failed" badge on the card in Programado~~ (changed by D-85: the card goes to Ajuste, G-38); it is never hidden and never moved silently. D-51 (changes after approval, undo publication) stays. |
| G-06 | Format mapping and selection | **One format per post:** Estático, Carrossel, Reels, Reels teste, Shorts, Lo-fi, Story, Roteiro, Artigo.<br>**Existing posts:** feed → Estático, carousel → Carrossel, reels → Reels, story → Story, TikTok video → Reels (network TikTok).<br>**Fields kept:** campaign, CTA and script stay as optional fields on the Information tab. |
| G-07 | Assignees and the client | The client does not see the assignees. |
| G-08 | Name on a no-login decision | The link page asks for the person's name before the first approve, adjust or chat message. The browser remembers it. The name is evidence, not identity, and is labelled "via link". |
| G-09 | Link management | **One active link per client.** The team can copy, revoke or regenerate it; regenerating revokes the old one.<br>**Expiry:** editable from 1 to 365 days.<br>**Who manages it:** owner and the client's account managers.<br>**Old link:** an expired or revoked link shows a friendly "this link is no longer valid, ask your agency" page. |
| G-10 | What a no-login link shows | **Shown:** the client's posts waiting for approval and the approved ones (tabs, list and calendar, network filter), the post chat and the general chat.<br>**Not shown:** briefing, X-ray, reports, finance, or any other client. |
| G-11 | Chat details | **Content:** text and links only (media stays link-only).<br>**Adjustments:** "Request adjustment" needs a message, which goes into the post chat.<br>**Editing:** the author may edit or delete their own message (like D-30).<br>**Notifications:** a new message notifies the other side in the app. Email goes out at most once per chat per person per hour. A client message notifies the post's assignees and the client's account managers. |
| G-12 | Real-time setting | **Setting:** environment variable `REALTIME_POLL_SECONDS`, default 5 (PROPOSAL).<br>**Value 0:** the browser tries a websocket and falls back to 5-second polling if it cannot connect, logging the fallback. A websocket server needs a host other than Vercel, or a separate small service: a hosting task in the delivery plan.<br>**Scope:** polling covers the chats and the approval progress. The board refreshes on load. |
| G-13 | Dashboard counters and scope | **Counters:** the current count of posts in Aprovação, Aprovado and Ajuste, plus active clients and "Programado / published this month".<br>**Lists:** today's posts, my agenda tasks for today with an overdue count, and today's birthdays.<br>**Client wall:** everything is limited to the clients the person can see. |
| G-14 | Support button details | **Variable:** `SUPPORT_WHATSAPP_NUMBER`, digits with country code.<br>**Link:** `https://wa.me/<number>` in a new tab (`rel="noopener"`).<br>**Who sees it:** team users only, on every app page, bottom right. It is hidden when the variable is empty and not shown in the client portal. |
| G-15 | Client record fields | **General:** logo (link), contact person, company name, legal name, CNPJ, niche, phone, email, address, CEP.<br>**Social networks:** the 5 networks, each with a handle, no passwords.<br>**Administrative:** plan, monthly fee, start date, contract period (months), due day, contract (link or text), notes, active switch, and the approval settings: approval required, approval without login, rule, link expiry.<br>**Administrative tab:** owner only (D-38). |
| G-16 | Fee to finance | Fee, start date and due day create a monthly "Receita recorrente" entry for the client, kept 12 months ahead.<br>**Fee change:** the owner chooses the month from which future pending entries change. Paid entries never change.<br>**Client set inactive:** the owner is asked whether to remove future pending entries. Paid entries are never deleted.<br>**Editing:** every generated entry can be edited or deleted on its own. |
| G-17 | Overdue status | "Atrasado" (overdue) is computed: a pending entry past its due date. It is not set by hand. |
| G-18 | Default categories | **Income:** Receita recorrente, Caixa, Outras receitas.<br>**Expense:** Despesas operacionais, Despesas variáveis, Despesas administrativas, Impostos, Investimentos, Despesas outros.<br>PROPOSAL: SocialMind's list split by type, plus "Outras receitas". A category in use is archived, never deleted. |
| G-19 | Opening balance details | Carried over from the previous month's realized closing balance (paid only). A typed opening balance overrides that month, and later months chain from it. Every override is audited. |
| G-20 | Agenda details | **Person:** optional, defaults to the creator.<br>**Linked post:** the optional link to a post stays.<br>**Existing tasks:** they move to the agenda with no tag.<br>**Due-date reminders:** NTF-007 stays. |
| G-21 | Calendar filters | **Visible:** the client filter.<br>**Under "More filters":** network, assignee and campaign.<br>**Stage:** shown by colour and the legend, no filter.<br>**Changing a date by drag:** asks for the reason (D-58). |
| G-22 | CRM stage mapping | new → Entrar em contato; contacted → Frio; meeting → Morno; won → Contrato fechado; lost → Declinou. Quente starts empty. |
| G-23 | Onboarding details | **Start:** onboarding starts automatically when a client is created; offboarding starts when the owner chooses "Start offboarding".<br>**Who ticks:** the owner and the client's account managers. Who ticked and when is kept.<br>**Default steps:** the steps seen in the review until Beatriz sends the full list. |
| G-24 | People profile details | **Birthday:** stored as day and month only, with no year (less personal data).<br>**Job title:** team members pick from SocialMind's list plus "Other"; client people type it.<br>**Who edits:** the person and the owner.<br>**Who sees:** team members who can see that client see client people's profiles. Client people never see team phones or birthdays.<br>**Dashboard birthdays:** team birthdays and the birthdays of client people of visible clients. |
| G-25 | Boosts details | **Who:** owner and the client's account managers see and edit it.<br>~~PROPOSAL option lists~~ replaced by D-83 (Beatriz's lists from SocialMind)<br>**Cost per result:** N/D when new ≤ 0. |
| G-26 | Activation email | **Link validity:** 7 days (PROPOSAL; password reset stays 24 hours).<br>**Pending account:** shows "Waiting for activation" with "Resend activation email".<br>**Welcome email:** sent after activation instead of at creation.<br>**First platform administrator:** `create_initial_admin` creates the account without a password and sends the activation email; in development it also prints the link. |
| G-27 | X-ray details | **Briefing fields:** objective → Objective, audience → Persona, competitors → Competition analysis, tone → Tone of voice, notes → Diagnosis.<br>**Who sees it:** team members who can see the client; client people do not.<br>**History:** edits are audited. |
| G-28 | Personal data added by these decisions | **What:** IP and device on link decisions, phone and birthday on profiles.<br>**Basis:** proof of approval and running the contract (PROPOSAL), until the lawyer confirms (D-45, D-17).<br>**Where:** recorded in `docs/data-types.md`. |
| G-29 | Copying the link again when the token is stored as a hash | The token is looked up by its hash and also kept encrypted at rest (same key handling as the authenticator secret). The team can copy the active link at any time. It is never stored or logged in plain text ([SEC-018](../technical/security-privacy.md)). |
| G-30 | Who edits the approval settings (G-15 had put them on the owner-only tab) | The approval settings (approval required, without login, rule, link expiry) get their own "Approval" section of the client record. The owner and the client's account managers edit them, as today. The Administrative tab (plan, fee, contract) stays owner only. |
| G-31 | "Inactive" vs "archived" clients | One concept: inactive = archived. The switch archives or restores the client, and the "Inactive" chip lists archived clients. |
| G-32 | Column colours | **Non-work columns:** each has a colour by kind, so renaming keeps it.<br>~~**Standard work columns:** each has its own colour.<br>**Custom work columns:** use the generic work colour.~~ Changed by D-84: all work columns share one colour.<br>**For the designer (DLV-004):** our palette has 9 distinct status colours for 13 columns, Aprovado and Publicado look alike, and the dark theme has no status colours yet ([DSG-016](../ux/design-system.md)). |
| G-33 | Creatives and Ajuste | Creatives and freelancers may move a card from Ajuste back into a work column (to do the adjustment). Other drops into or out of non-work columns stay with the owner and account managers. |
| G-34 | Month folders | On Programado and Publicado, as in SocialMind. |
| G-35 | Routes | Existing routes are kept (`/content/board/`, `/content/calendar/`, `/tasks/` for the Agenda, `/accounts/team/`, `/crm/leads/`). Only new screens get new routes (`/approvals/`, `/finance/`, `/boosts/`, `/onboarding/`, `/clients/:id/xray/`, `/settings/board/`). |
| G-36 | Onboarding "mandatory steps" | No step is mandatory or blocking in the MVP; progress is a percentage. |
| G-37 | Boost without a client | SocialMind allows "Sem cliente". We keep the client required: who may see a boost depends on its client (BST-009, client wall). |
| G-38 | Failed publication in Ajuste (D-85) | **Where:** the card moves to the Ajuste column; its message reads "Publishing failed" with the reason, in the Ajuste colour.<br>**Approval kept:** a failure is not a content change, so the approval stays; the card may go straight back to Programado (new date) or Publicado (link). Changing the content follows D-51 (re-approval).<br>**Never hidden:** the failure stays in the history and still notifies (NTF-007, INT-006). Technically the state stays `failed`, shown in Ajuste; it never becomes `published` without a link. |
| G-39 | Birthday celebration (D-87) | **Whose day:** the person's birthday in their own time zone (G-40).<br>**Animation:** on every full page load that day, a short fireworks and "Happy birthday" animation (under 3 seconds) that never blocks clicks; a "Stop for today" button turns it off until midnight. With "reduce motion" on, a static banner replaces it.<br>**🎂 for others:** shown after the name wherever names are shown, only to people allowed to see that person's birthday (AUTH-039: client people never see team birthdays). No birthday filled in, no celebration. |
| G-40 | Which time zone applies (D-89) | **User time zone:** optional, on the person's account (not per company), default "Use the company's time zone". The profile suggests the browser's zone.<br>**Shown in the viewer's zone:** every date and time (post date and time, scheduled time, history, chat, audit, emails to that person). When it differs from the company's zone, the zone is named next to the time.<br>**Company zone:** date-only business rules: due today and overdue, reminder send day, month folders, finance months, the calendar's and agenda's day boundaries for shared views, and approval-link visitors (no account).<br>**Storage:** UTC, as today (DAT-008). |
| G-41 | Time zone list (D-89) | The full IANA list (Africa, America, Antarctica, Asia, Atlantic, Australia, Europe, Indian, Pacific, plus UTC), with no legacy aliases. Each option shows the current offset and the city, e.g. "(UTC−03:00) São Paulo". Brazil's zones come first with today's friendly names. The select is searchable. Values outside the list are refused on the backend. |

## 5. To-do list

The full, ordered delivery list is in [delivery-plan](delivery-plan.md). It replaces the SM-NN list that was here. SM-01 to SM-26 map to DLV items, and each DLV item names its SM item.

## Open decisions

None from this plan. D-52 to D-89 and D-41 are decided (section 3); the gaps are Claude's calls G-01 to G-41 (section 4), pending Beatriz's confirmation.

## Evidence

— (nothing built yet)
