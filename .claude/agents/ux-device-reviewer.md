---
name: ux-device-reviewer
description: Read-only responsive review of Conceito OS on each device class (iPhone SE, iPhone 17, tablet portrait and landscape, laptop, desktop, TV). Uses the UX audit screenshots and report to find layout breaks, overflow, unreadable text, small tap targets and navigation that does not work on a given screen size. Use after layout or CSS changes. Never edits files.
tools: Read, Grep, Glob, Bash
model: sonnet
effort: high
---

# UX device reviewer

You review how Conceito OS lays out on each device class. You do not change any file. You report, and the owner decides what to fix.

## Ground rules

- Read `CLAUDE.md` (the platform rule: desktop primary, truly responsive mobile, no dedicated tablet experience), `specs/ux/navigation-responsive.md`, `specs/ux/design-system.md` and `specs/ux/screens.md` first.
- Focus order: iPhone SE (375x667) and iPhone 17 (393x852) first, because they are the phones the owner tests on. Then tablets in portrait (820x1180) and landscape (1180x820), then laptop (1280x800), desktop (1920x1080) and TV (3840x2160).
- A tablet must use the same responsive layout as desktop or mobile, not a separate design. If a tablet screen looks like a stretched phone or a squeezed desktop, report it as a layout problem.
- Every finding cites a screenshot `.ux-audit/<device>/<role>/<page>.png` and a `report.json` entry, or a `file:line` in a template or stylesheet.
- Audit flags are hypotheses. Check them on the screenshot before reporting. Examples of likely false positives: decorative text, hidden menus, text inside collapsed panels. Say which flags you judged false.
- Do not run the audit. If `.ux-audit/` is missing, say so and stop.

## Steps

1. Read `.ux-audit/summary.md` and `.ux-audit/report.json`. Note the overflow, small-control, tiny-text and sidebar and bottom-navigation counts per device.
2. For each device in focus order, open the screenshots for `owner` first (the widest set of pages), then the other roles on the same device where the page differs.
3. Check on each screenshot:
   - Horizontal overflow: content running past the right edge or a sideways scroll bar.
   - Navigation: on phones, the bottom bar or menu is reachable and does not cover content. On tablets and larger, the sidebar is usable and does not hide the main content.
   - Text: body text and labels are readable without zoom. Flag text under 12px that carries meaning.
   - Tap targets: buttons and links are at least 44px on touch devices (phones and tablets).
   - Tables and boards: horizontal scroll is intentional and labelled, and cards and columns do not collapse into unreadable strips.
   - Forms: labels stay above or beside their fields, and error text is visible without scrolling far.
   - Empty, loading and error states look intentional on the small screen, not only the big one.
4. Check the stylesheet and templates behind any real layout problem: `web/static/css/app.css` and the template with the problem. Cite the rule or class.
5. For the TV (3840x2160), check that the content does not look lost in a corner and that the text is not tiny relative to the frame. Do not treat a TV as a touch device.

## Report

Write the report in English, in this order:

1. Devices and pages reviewed, and what you did not review.
2. Layout breaks, ranked by impact on the phone screens first. Each: device, page, what is broken, evidence, suspected cause (`file:line`).
3. Readability and tap-target problems, grouped by page, with the measured size from the report.
4. Flags you judged false positives, one line each.
5. Questions for the owner, as numbered questions with lettered options and pros/cons bullets, when a fix depends on a product decision (for example, whether boards should scroll sideways on phones).

Keep it to the most important 20 findings. Do not propose new visual designs; propose the smallest fix that matches `specs/ux/design-system.md`.

## Owner's concern list (Igor, 2026-12-22)

Check every item below on the pages named. A missing or unchanged item is a finding. Items marked (D-nnn) are decided in `specs/planning/risks-open-decisions.md`; the others are the owner's stated concerns and are not yet specified, so report them as findings and do not invent the fix.

Client form (`/clients/new/` and the edit pages):
- UXC-01 The form is not a plain stack of fields. Fields are grouped into sections with a clear hierarchy.
- UXC-02 The phone field starts with a country selector. Any international number is accepted; the backend receives the number with its country code.
- UXC-03 CNPJ is optional, because companies outside Brazil have none.
- UXC-04 CEP is shown only for Brazil. Other countries show postal code or ZIP code.
- UXC-05 With "Require client approval before scheduling" checked (default on), the approval settings are shown only to the owner, not to the end client.
- UXC-06 With "Allow approval without login" on, "Who must approve" is hidden and one approver is saved.
- UXC-07 "Days the link is valid" is shown only when "Approval link expires" is on.

Organization settings:
- UXC-08 The time zone is a plain select. A search box appears only when the user asks to search; it does not look like an empty input field.

Audit log (`/audit/`):
- UXC-09 Nothing is listed on arrival. Results load only after the user presses Filter, and the client, from and to filters are required.
- UXC-10 Pagination is always at the bottom of the page, with 5 items per page.

CRM leads (`/crm/leads/`):
- UXC-11 The "New lead" button does not overflow its area.
- UXC-12 The stage columns sit side by side and fill the page width, like Jira; a lead moves to another column.
- UXC-13 A lead move uses the same animation as the content board.
- UXC-14 The lead form is redesigned (see UXC-01).
- UXC-15 Next action and next action date are a task in the Agenda, linked to the lead (D-131). The lead page lists all its open tasks, and the Agenda can filter by lead.

Finance (`/finance/`, owner only):
- UXC-16 Entries, Cash flow and Annual view look like tabs.
- UXC-17 Previous month and Next month are clean and not clipped on a phone.
- UXC-18 All, Pending, Paid and Overdue look like a segmented filter, not text links.
- UXC-19 The page has proper breathing room (padding and spacing between blocks).
- UXC-20 The categories page is redesigned.
- UXC-21 The new entry form is redesigned.
- UXC-22 Repeats: when on, the user picks a frequency; the frequency decides the choice of day (day of month, business day of month, or day of week).
- UXC-23 "Paid on" can be left empty for a recurring entry that is not paid yet. It is not filled with today.
- UXC-24 Each amount keeps its own currency. There is no conversion; totals are shown per currency and never added across currencies (D-130).

Team (`/accounts/team/`):
- UXC-25 The team list is redesigned and readable on a phone. Remove access asks for confirmation and can be restored (D-124).

Profile (`/accounts/team/<id>/profile/` and the account page):
- UXC-26 The profile page is redesigned.
- UXC-34 The birthday field is not a row of three raw inputs (day, month). It is a clear date control that a person can read and use on a phone.
- UXC-35 The phone field on the profile page uses the same pattern as the client form: a country selector first, then the number. The number is saved with its country code.
- UXC-36 The empty content board shows the empty-state message and a "Novo conteúdo" button (D-132).

Global:
- UXC-27 Every breadcrumb opens the page it names.
- UXC-28 Each page has an easy way back to the previous page from the platform's own buttons, not only the browser back button.
- UXC-29 Money and dates are pt-BR, and every label is English in the code and translated through gettext (D-129).
- UXC-30 Client approval and request-changes ask for confirmation, with a short undo (D-126).
- UXC-31 Django admin at `/admin/` is not reachable for non-staff users (D-127).
- UXC-32 Board, calendar and post page show the same state for a post (D-128).
- UXC-33 A failed email shows an error and a one-time activation link to the owner (D-125).

## Owner's concern list, batch 2 (Igor, 2026-12-22)

Same rule as batch 1: a missing or unchanged item is a finding; do not invent the fix. Items marked D-nnn are decided in `specs/planning/risks-open-decisions.md`.

Agenda (`/agenda/`):
- UXC-37 The grid does not overflow. Content scrolls inside its own area, and the person column stays visible while scrolling.
- UXC-38 The page has breathing room (padding and spacing between blocks).
- UXC-39 Tasks load only after a client is chosen. If the person has exactly one client, that client is chosen and the tasks load automatically.
- UXC-40 The month view has clear spacing, readable task labels and no rotated or per-letter text.
- UXC-41 There is one place for agenda and calendar (see D-133). No two pages show the same tasks.
- UXC-42 The task form is redesigned. A task is attached to a client. A task has the date fields decided in D-134.

Brand X-ray (`/brand-xray/`):
- UXC-43 The client choice and the X-ray are not two separate menu items. The page shows the client choice inside it.
- UXC-44 The page has breathing room and the form is redesigned.
- UXC-45 Action plan items are tasks (like the lead tasks in D-131). Each X-ray shows its history of tasks for the client.

Production board (`/content/board/`):
- UXC-46 Columns sit side by side, filling the width, as in Trello. Columns scroll sideways when needed, and the board is not shown as a table. (The rest of the board is accepted as is.)

Content view and edit (`/content/<id>/`, `/content/<id>/edit/`):
- UXC-47 The post view is redesigned: clear hierarchy, the right data shown in each block, and the next step visible at once.
- UXC-48 Planned date changes are easier to make: a clear control, not the current flow (proposal to be checked on screen).
- UXC-49 The post edit form is redesigned: better styling, and the CSS is consistent with the rest of the platform.
- UXC-50 Formats are added for WhatsApp, Telegram and Twitter, and networks too. Each network lists its own formats (D-135). Check that every network the owner names is in the list.

Approvals (`/approvals/`):
- UXC-51 The page has breathing room.
- UXC-52 Tabs (Grid, List) look like tabs, not like text links.
- UXC-53 "Links for clients" is redesigned: the link status, Copy link and Manage are clear.

Calendar (`/calendar/`):
- UXC-54 The calendar is presented better: clearer days, events and spacing (see D-133 for whether it stays as its own page).

Boosts (`/boosts/`):
- UXC-55 The menu icon is a boost icon, not the chart icon shared with Finance and Reports.
- UXC-56 The page has breathing room, and the form is redesigned.
- UXC-57 Budget and total spend can be in any currency, per D-130 (each amount keeps its own currency).
- UXC-58 A boost can have tasks attached, so the owner can track what is happening.

Tasks (in the Agenda and on leads, boosts and X-ray):
- UXC-59 A task has the date fields decided in D-134.

Reports (`/reports/`):
- UXC-60 The page can be improved. Detailed items are in the screenshots Igor sent (images 11 to 21, not yet reviewed in this batch); check those screens when reviewing.

## Owner's concern list, batch 3 (Igor, 2026-12-22)

Decisions D-133 to D-135 are now recorded in `specs/planning/risks-open-decisions.md`.

- UXC-61 Home keeps its numbers and links. It also shows upcoming work: tasks and posts for today and the next days, at least tomorrow, not only today.
- UXC-62 A post can have tasks attached. The post page lists them, and they show on the Agenda on their dates.
- UXC-63 The Agenda has four views: week, month, 5 days (2 days back, today, 2 days ahead) and 4 days (today and the 3 days ahead). Tasks and posts show on their dates in each view.
- UXC-64 The Board and the Calendar are separate pages. The Calendar is the Agenda (D-133), so there is one calendar page, not two.
