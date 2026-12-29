---
id: cal
status: draft
phase: MVP (content calendar and team agenda) / P2 (seasonal and assisted generation)
version: 1.30
updated: 2026-12-29
---

# Editorial calendar, team agenda and seasonality

## Requirements

### Calendar (MVP)

- **CAL-001** Month/week/list/Kanban views, filtered by client, network, campaign, state, owner and date; filters kept in the URL. *Partly implemented 2026-11-04: the calendar and the board filter by client, channel (network), owner and date (month); the calendar also by state. Campaign filter open: there is no campaign entity yet.* *Changed 2026-12-29 (D-169): campaigns are managed inside the client ([CLI-025](clients-briefing.md)); a campaign that ended or was deleted is not offered in filters or forms.*
  Campaign entity and campaign filter built 2026-11-16 (decided 10A): campaigns belong to one client; a piece may reference one campaign of the same client; the calendar and board filter by campaign; the campaign is set when the piece is created (editing it later is a Phase 2 detail).
  *Superseded 2026-12-15 by D-73 (answer 22A by Igor Lisboa) and G-21 (Claude's call): the calendar views are CAL-014, CAL-017 and CAL-018, and its filters are CAL-019. The board is owned by [PRO](production-approval.md). Built; to change per D-73 (the state filter goes away; filters stay in the URL).*
- **CAL-002** On mobile: daily/weekly agenda and compact filters. *Changed 2026-12-15 by D-73: on a phone the calendar MUST show the daily agenda, with the client filter and "More filters" (CAL-019).*
- **CAL-003** Drag to change date MUST validate rules (e.g. can't move an approved piece without re-approval if the date is part of what was approved — PROPOSAL); the change updates the related task. Built for planned dates: drag opens a form that needs a reason, and pieces at or after client review and scheduled pieces cannot be dragged ([PRO-015](production-approval.md), [PRO-016](production-approval.md)). Tasks follow the piece (built): an open task of the piece that was due on the old planned day moves to the new day; other tasks keep their date. PROPOSAL, pending product owner confirmation. *Note 2026-12-15 (D-58, G-21): every date change by drag, in any view, asks for the reason, every time. Which pieces may move is owned by [PRO-016](production-approval.md).*
- **CAL-004** Duplicate a piece and open the editor from the calendar.
- **CAL-005** Each entry contains: goal, audience, pillar, format, hook, script/copy, CTA, date, media and status.
- **CAL-012** The calendar also lists tasks with a due date in the month, next to the pieces. Every entry shows its status: a piece shows its stage; a task shows open, done or overdue (past its due date and not done). Client and owner filters apply to tasks; the channel, stage and campaign filters hide them. The calendar explains what it shows (pieces with a planned or scheduled date, tasks with a due date). *Decided 2026-12-09 (answer 2A, Igor Lisboa); pending Beatriz's confirmation. Built.* *Superseded 2026-12-15 by D-73: tasks leave the content calendar (CAL-020) and live in the team agenda (CAL-021 to CAL-030). Built; to remove per D-73.*
- **CAL-013** Each calendar entry shows its status as an emoji and a colour, not as printed words: the full label stays in the entry for screen readers, and a legend above the grid explains every icon and colour. Entries whose planned date is locked by PRO-016 are dimmed and say so in their tooltip. *Built 2026-12-09 (UX change requested by Igor Lisboa); pending Beatriz's confirmation.* *Changed 2026-12-15 by D-73: the colour follows the post's board column (CAL-015). Built; to change per D-73.*
- **CAL-006** 30/60/90-day planning per client, platform, format, owner and campaign.
- **CAL-011** Timezone per agency; publishing date/time per channel. Dates are stored in UTC and shown in the agency timezone. *Changed 2026-12-15 by D-89: times are shown in the viewer's own time zone when set; the calendar's day boundaries stay in the agency's zone ([AUTH-046](auth-organization.md)).*
- **CAL-014** The calendar MUST open on a month grid. Each day shows its posts as chips; when a day has more posts than fit, it shows "+N more" (D-73).
- **CAL-015** Each chip MUST be coloured by the post's board column, with the same colours as the [board](production-approval.md), and a legend MUST explain every colour (D-73). Colour is never the only signal: the chip keeps the column name for screen readers (CAL-013). PROPOSAL: the colour comes from the column's kind (G-02), so renamed and custom columns stay coloured; a post in "Unset" has its own neutral colour. Built 2026-12-16 (D-90): Planned, In production and Internal review share one colour; the icon and label tell them apart. *Completed 2026-12-29: a draft takes the work colour, as DSG-016 says (it was grey), and the board columns show their colour.*
- **CAL-016** Clicking a day or its "+N more" MUST open a "Posts of the day" pop-up listing all that day's posts. Each post has a read-only quick preview (media link, networks, format, date, title, caption and column) and a link that opens the post. Nothing can be edited in the pop-up (D-73).
- **CAL-017** The week view MUST run from Sunday to Saturday (D-73).
- **CAL-018** The five-day view MUST show two days before today, today and two days after (D-73). PROPOSAL: previous and next move the window by five days, and "Today" brings it back.
- **CAL-019** The client filter MUST be visible. Network, assignee and campaign MUST sit under "More filters". There is no stage filter: stage is shown by colour and the legend. Filters are kept in the URL (G-21). *Changed 2026-12-29 (D-172): the client is now required first (CAL-045).*
- **CAL-020** The content calendar MUST NOT list tasks (D-73, reverses CAL-012). Tasks are in the team agenda. *Superseded 2026-12-22 by D-133: the calendar and the agenda are one page (CAL-031).*
- **CAL-045** The calendar MUST show posts and tasks only after a client is chosen; without one it asks for a client. A person with only one client gets that client directly. The agency's own tasks stay a choice of the same field. The page never shows all clients together. The choice stays in the URL when the period or view changes. (D-172, Igor 2026-12-29: the client filter is mandatory.) *Built 2026-12-29: `apps/production/planning.py`; tests `apps/production/tests/test_calendar_views.py`. This ends the earlier rule that posts of all clients show without a choice (UXC-39, [SCR-052](../ux/screens.md)).*

### Team agenda ("Agenda", SocialMind's "Pauta") (MVP)

Decided by D-72 (answer 21A by Igor Lisboa, 2026-12-15) and G-20 (Claude's call). Pending Beatriz's confirmation. The existing tasks become the agenda; who may create, edit and tick tasks is in the [roles matrix](../product/01-roles-permissions.md) (unchanged).

- **CAL-021** An agenda task has: title (required), expected date (required), deadline (optional, D-134), one person, client (optional), tag (optional), notes (optional), a done tick and an optional linked post (D-72, G-20). Deadline built 2026-12-23 (DLV-220, D-134): optional, not before the expected date (`due_date`).
- **CAL-022** The person field MUST default to the person creating the task and MAY be cleared (G-20). A task without a person is shown in a "No one" row in the people × days view (PROPOSAL). *Changed 2026-12-29 (D-167, Igor): a task made from a post, boost, X-ray item or lead comes with that link and its client filled in, and the form hides "Where it belongs".*
- **CAL-023** A task's tag is one of six fixed tags, each with its own colour: Planejamento, Arte, Captação, Edição, Aprovação, Programação (`planning`, `art`, `capture`, `editing`, `approval`, `scheduling`). The agency cannot add, rename or remove tags. English UI labels (PROPOSAL): Planning, Art, Capture, Editing, Approval, Scheduling. Colour is never the only signal: the tag name is shown or read out.
- **CAL-024** The agenda MUST have a people × days view: one row per team member, one column per day of the chosen month, and each cell lists that person's tasks of that day coloured by tag (D-72). *Superseded in part 2026-12-23 by D-141: the calendar is one page (CAL-031). The grid is rebuilt as the "People" month view, decided 2026-12-23 (D-148, answer 2B): see CAL-034.*
- **CAL-025** The agenda MUST have a month calendar view of the tasks, coloured by tag (D-72).
- **CAL-026** The agenda MUST filter by person and by client; filters are kept in the URL (D-72). Only tasks the person may see are listed, and only clients they can see are offered ([SEC-017](../technical/security-privacy.md)).
- **CAL-027** The done tick MUST be one click in both views and in the task form; ticking records who and when, and unticking clears it. A done task stays shown as done.
- **CAL-028** Existing tasks MUST keep working with no tag (G-20). PROPOSAL: an existing task with no date is listed under "No date" on the agenda until someone gives it one; editing it asks for a date.
- **CAL-029** Due-date reminders ([NTF-007](notifications.md)) and the task-assigned notification stay as they are (G-20).
- **CAL-030** The agenda has empty ("No tasks this month", with "New task"), loading, success, recoverable-error (a failed save keeps what was typed) and forbidden states. On a phone it is reached from the bottom bar ("Agenda", G-01) and shows one day at a time (PROPOSAL).
- **CAL-031** The agenda and the content calendar are one page (D-133). *Changed 2026-12-28 (D-161, Igor 1A): a task's contents can be checked from the calendar: the day pop-up (desktop) and the agenda's Details (phones) show a read-only preview, and an open task there has a one-click "Mark as done" (`components/task_preview.html`; tests `apps/production/tests/test_calendar_tasks.py`). The people × days grid has the same done tick beside each open task. The month chips link to the edit page; their day pop-up holds the preview.* It shows posts and tasks on their dates, and both can be filtered by client, person and network, with the filters kept in the URL. The board stays a separate page ([PRO-026 to PRO-031](production-approval.md)). *Decided 2026-12-22 (D-133). UXC-39 (built 2026-12-23): tasks load only after a client is chosen; with exactly one client visible, that client is chosen automatically. A note asks for a client when none is chosen, and a link shows the agency's own tasks, the tasks with no client (the client filter value `agency`, a Claude's call to confirm). The people × days view (CAL-034) follows the same rule. Partly built 2026-12-23 (DLV-219): tasks and posts on their dates in every view, the client filter first and auto-selected when there is one client. The separate Agenda page still exists and the navigation change (NAV-021) is open.*
- **CAL-032** The page has four views: week (Sunday to Saturday, CAL-017), month, five days (two days before today, today and two days after, CAL-018) and four days (today and the three days after). The view and the date are kept in the URL. *Decided 2026-12-22 (D-133). Built 2026-12-23 (DLV-219); the four-day view is new.*
- **CAL-033** On a phone the views show one day at a time, or the five-day view in a horizontally scrollable grid inside its own area; the page itself never scrolls sideways. PROPOSAL. *Decided 2026-12-22 (Igor's no-overflow concern, UXC-37). Not built yet.* *Changed 2026-12-29 (D-172, Igor): on phones the month is a grid that shows only how many items each day has; tapping a day opens its list. The day views stay a list.*
- **CAL-034** The people × days view (CAL-024) stays as an option of the month view, not a separate page. PROPOSAL, pending Igor's confirmation; the request did not name it. *Reopened 2026-12-23: removed from the calendar build (D-141, Claude's call). Undated tasks are listed on the calendar page under "Tasks without a date".* *Decided 2026-12-23 (D-148, answer 2B): the people × days view is built as the "People" month view. One row per team member, one column per day, the days side by side and scrolling sideways; each cell lists that person's tasks due that day, coloured by tag. Tasks with nobody on them go to a "No person" row. On phones each person's days stack. Client and person filters apply. Built 2026-12-23: `apps/production/tests/test_calendar_people.py` (6).* *Restored 2026-12-28 (answer 12B, Igor): the People view stays on the calendar on desktop and on phones. The phone layout hid the whole calendar area, so the view did not show on phones; each person's days stack on phones (CAL-034 layout), and it needs a client chosen or the agency's own tasks (UXC-39). The CSS request to the lead: the phone rule that hides `.calendar-shell` must keep `.calendar-people` visible.*
- **CAL-035** Attached post tasks (PRO-057) show on their post's day, with the post. A task with no post is shown on its own date, as before. *Decided 2026-12-22 (D-133).* Tasks on their dates built 2026-12-23 (DLV-219). The tasks of a post on its page (PRO-057): `test_task_links_post_xray_boost.py`.
- **CAL-036** The home page lists the work due today and in the next days, at least tomorrow, from the same tasks and posts (home concern, UXC-61). How many days ahead is not decided by Igor; PROPOSAL (Claude's call, DLV-218): one week ahead, set in `UPCOMING_DAYS` (`apps/core/dashboard.py`). *Requested 2026-12-22 by Igor Lisboa. Built 2026-12-23 (DLV-218).*
- **CAL-037** Tasks can be deleted by the people who can edit tasks (EDIT_CONTENT). A deleted task is a soft delete (DAT-007, D-137, answer 13A, Igor 2026-12-28): it keeps who deleted it and when, and is hidden from the agenda, the lists, the dashboard and counts. Owners and account managers (APPROVE_INTERNAL, Claude's call) see the **Deleted tasks** page (`/tasks/deleted/`) and restore a task; a restored task is live again, and a canceled task stays canceled. Both writes are audited (`task.deleted`, `task.restored`). *Decided 2026-12-28. Built 2026-12-28 (auto mode): `apps/tasks/services.py`, `apps/tasks/views.py`, `web/templates/tasks/deleted_tasks.html`, migration `tasks/0007_task_deleted_at_task_deleted_by`. Tests: `apps/tasks/tests/test_task_soft_delete.py` (10).*

### Seasonal and assisted generation (P2)

- **CAL-007** Database of Brazilian dates: fixed, movable and industry-specific, each with source and year.
- **CAL-008** Dates selected by relevance to the client profile; MUST NOT insert holidays indiscriminately.
- **CAL-009** Configurable lead time for planning, shooting, design, review and approval.
- **CAL-010** An approved strategy generates a **draft** 30-day calendar; it requires editorial and capacity review before use.

### Holiday calendar (MVP for finance; D-156, answer C, 2026-12-28)

Used by agency finance for business-day repeats (FIN-014 rule C). It is not the seasonal database of CAL-007 to CAL-008.

- **CAL-041** *Built 2026-12-28 (auto mode): `apps/holidays/models.py` (`Holiday`), `apps/holidays/business_days.py`, `apps/holidays/management/commands/import_holidays.py`.* The holiday calendar is one country-agnostic table: a row is one national holiday of one country on one date, with its name and a source label (for example `csv:holidays-2027.csv`). No country is special in the rules; a rule names the country it uses. Rows come only from an import command run on a local file, never from a web request. The import is idempotent: rows are matched on country, date and name, so running it again changes nothing. Nothing is fetched from the network by the command; the snapshot file is downloaded first.
- **CAL-042** *Built 2026-12-28 (download added the same day): `apps/holidays/providers.py`, two providers.* (a) **csv**: a UTF-8 CSV with a header row and the columns `date` (YYYY-MM-DD) and `name`; other columns are ignored; the country is given to the command. (b) **openholidays**: the file `src/<cc>/holidays/holidays.public.csv` of the repository https://github.com/openpotato/openholidaysapi.data (semicolon-separated, columns Id, Country, StartDate, EndDate, Type, RegionalScope, TemporalScope, Name; the name lists languages as `PT ...,EN ...,DE ...`). Only rows of Type `Public` and RegionalScope `National` are imported (Claude's call: optional, regional and half-day rows are not holidays for business days). A multi-day row gives one record per day. The name is the English one when present, otherwise the first. The command downloads the file itself when no `--file` is given: `python manage.py import_holidays --source openholidays --country BR` fetches `https://raw.githubusercontent.com/openpotato/openholidaysapi.data/develop/src/br/holidays/holidays.public.csv` (https only, 30 seconds timeout; `--url` gives another file). A file can still be imported by hand with `--file`. The network is used only by this command, never at request time. Re-running it adds nothing. Brazil is the first country checked (2020 to 2025 in that file; 56 holiday days were imported on 2026-12-28, run twice to check it is idempotent).
- **CAL-043** *Built 2026-12-28: `apps/finance/preferences.py`, `apps/holidays/business_days.py`.* A **business day** is a Monday to Friday that is not a holiday of the organization's business-day country (set in the finance settings, FIN-030). Claude's call: a blank country means no business-day rule is allowed (the repeat is refused with a message that names the setting), and a year with no imported holidays for that country is refused rather than counting its holidays as working days.
- **CAL-044** *Built 2026-12-28: `nth_business_day` in `apps/holidays/business_days.py`; tests `apps/holidays/tests/test_holidays.py` (13 tests) and `apps/finance/tests/test_repeat_days.py`.* The n-th business day of a month counts from 1 (1 to 23 allowed); a month with fewer business days uses its last one (Claude's call, the same clamp as FIN-014). *Changed 2026-12-29 (D-195): the rule is for every finance repeat counted in months: monthly, every 2 months, quarterly, every 4 months and yearly.*

## Data

`calendar_entries`, `campaigns`, `seasonal_events`, `content_items`. Agenda: `Task` (existing) plus `tag` and `notes` ([data model](../technical/data-model.md)).

## Screens

`/calendar` (content calendar: month, week, five-day; daily agenda on phones), `/seasonal`. Team agenda: PROPOSAL, the existing tasks page `/tasks/` becomes the Agenda (people × days and month views). See [screens](../ux/screens.md).

## Acceptance criteria

- [x] Calendar creates and filters content by client, and by network, assignee and campaign under "More filters"; there is no stage filter (CAL-019). *Built 2026-12-21 (DLV-051).*
- [x] Desktop shows month, week (Sunday to Saturday) and five-day views; a phone shows a daily agenda (CAL-002, CAL-014, CAL-017, CAL-018). *Built 2026-12-21 (DLV-052); the phone layout is not checked in a browser yet.*
- [x] A day with more posts than fit shows "+N more"; the day pop-up lists them all with a read-only preview (CAL-014, CAL-016). *Built 2026-12-21 (DLV-051).*
- [x] Chip colours match the board, and the legend explains them (CAL-015). *Evidence 2026-12-29: `test_calendar_status_icons.py` (`BoardAndCalendarColoursTests`, `test_legend_explains_every_icon`).*
- [ ] No task appears on the content calendar (CAL-020). *Superseded 2026-12-23 by D-133: tasks appear on the calendar on their dates (CAL-031, DLV-219). The rule was built on 2026-12-21 (DLV-051) and is reversed.*
- [ ] A date change by drag always asks for a reason (CAL-003). *The server refuses a change with no reason (`test_planned_date.py`, `test_the_reason_is_required`). The drag dialog itself has no automated test.*
- [x] A new agenda task needs a title and a date; the person defaults to its creator (CAL-021, CAL-022). *Built 2026-12-21 (DLV-050): the date is required on create and edit (G-105); the person defaults to the creator (G-106).*
- [x] The agenda shows people × days and month views, filtered by person and client, within the client wall (CAL-024 to CAL-026). *Built 2026-12-21 (DLV-050); the phone layout and a browser check are not done yet.*
- [x] Existing tasks without a tag still show and can be ticked; reminders still go out (CAL-028, CAL-029). *Built 2026-12-21 (DLV-050, tests in `apps/tasks/tests/test_agenda.py`).*
- [ ] Each seasonal date shows source and year.
- [ ] A generated calendar is never used without a recorded human approval.

## Open decisions

- Claude's calls made while building the team agenda (DLV-050, 2026-12-21, auto mode), pending Beatriz's confirmation:
  - **G-105** A task needs a date on create and on edit (CAL-021). Older tasks without a date stay, under "No date" (CAL-028), until someone gives them one.
  - **G-106** The person defaults to whoever creates the task (CAL-022), and the edit page exists (`task_edit`) with the same rules. A task may have no person.
  - **G-107** The agenda opens on "By person" (people × days); "Month" is the second view. Both keep the person and client filters in the URL (CAL-026). `?mine=1` still means the signed-in person's tasks.
  - **G-108** PROPOSAL: a "No one" row holds tasks without a person, and the "No one" filter shows only those.
  - **G-109** The done tick returns to the same agenda view (`next`); only a link to this site is followed (CAL-027).
  - **G-110** Tag colours reuse the stage tokens of DSG-017: Planning = planned, Art = review, Capture = production, Editing = draft, Approval = client, Scheduling = scheduled. The tag's name is always shown as text.
- SocialMind simplification decided 2026-12-15: D-72 and D-73, with Claude's calls G-20 and G-21 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- Claude's calls made while building DLV-051 and DLV-052 (2026-12-21, auto mode), pending Beatriz's confirmation:
  - **G-95** PROPOSAL: a month cell shows up to three posts, then "+N more" (CAL-014). The number is a placeholder.
  - **G-96** The day pop-up opens from the day number and from "+N more". In the week and five-day views every post is listed in its day column, so no pop-up is needed there.
  - **G-97** Filters stay in the URL when the view or the period changes ("Previous", "Next", "Today" and the view switch keep them). Only the client filter is visible; network, assignee and campaign sit under "More filters" (CAL-019).
  - **G-98** Day boundaries use the company's time zone in every view (CAL-011, D-89). The month grid used the viewer's zone before, which this corrects. Times still show in the viewer's zone.
  - **G-99** The five-day view moves by five days and the week by seven. Drag to reschedule is enabled in every view, through the same validated dialog (CAL-003); not yet checked in a browser.
- D-26 Whether a date change after client approval requires re-approval. Superseded 2026-12-10 by D-51 (a change asks for confirmation and removes the approval; PRO-024).

## Evidence

- Home lists tomorrow to one week ahead: posts the person can see and their open tasks, grouped by day, empty days left out (CAL-036, UXC-61): `apps/core/tests/test_dashboard_upcoming.py`.

The calendar evidence below covers the behaviour before D-73 (2026-12-15), and the rows marked with a date after that. The tests for CAL-014 to CAL-020 are in `apps/production/tests/test_calendar_views.py` and `apps/production/tests/test_calendar_tasks.py`.

- Filters by client, channel, owner and state on the calendar and board (CAL-001): `apps/production/tests/test_planning_filters.py`
- Tasks follow the planned date (CAL-003): `apps/production/tests/test_task_follows_planned_date.py`
- Calendar views, planned pieces and drag (CAL-001, CAL-003): `apps/production/tests/test_planned_date.py`, `apps/production/tests/test_comments_and_planning.py`
- Tasks on the calendar on their expected dates, with status, in four views, client filter (CAL-031, CAL-032, D-133; DLV-219): `apps/production/tests/test_calendar_tasks.py`, `apps/production/tests/test_calendar_status_icons.py`.
- Status icons, colours, legend and full label for screen readers (CAL-013): `apps/production/tests/test_calendar_status_icons.py`
- Calendar views, the "+N more" pop-up, the preview, the state filter removed and the filter placement (CAL-014, CAL-016, CAL-017 to CAL-019), and the time-zone day boundary (CAL-011): `apps/production/tests/test_calendar_views.py`, `apps/production/tests/test_planning_filters.py` (`test_calendar_filters_by_channel_and_has_no_state_filter`)
- Client first, the phone's count per day and the choice kept while moving (CAL-033, CAL-045, D-172): `apps/production/tests/test_calendar_views.py`; day tapped in an emulated phone, 2026-12-29.
- Task deadline not before the expected date (D-134, DLV-220): `apps/tasks/tests/test_task_dates_and_links.py`.
- Team agenda (CAL-021 to CAL-030): `apps/tasks/tests/test_agenda.py` and `apps/tasks/tests/test_tasks.py`; the date rule is also in `apps/notifications/tests/test_task_and_email_settings.py`
- Calendar legend explains every colour and icon (CAL-015), DLV-084 coverage pass 2026-12-28: `apps/production/tests/test_calendar_status_icons.py` (`test_legend_explains_every_icon`).
