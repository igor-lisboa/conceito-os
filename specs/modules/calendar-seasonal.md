---
id: cal
status: draft
phase: MVP (calendar) / P2 (seasonal and assisted generation)
version: 1.9
updated: 2026-12-10
---

# Editorial calendar and seasonality

## Requirements

### Calendar (MVP)

- **CAL-001** Month/week/list/Kanban views, filtered by client, network, campaign, state, owner and date; filters kept in the URL. *Partly implemented 2026-11-04: the calendar and the board filter by client, channel (network), owner and date (month); the calendar also by state. Campaign filter open: there is no campaign entity yet.*
  Campaign entity and campaign filter built 2026-11-16 (decided 10A): campaigns belong to one client; a piece may reference one campaign of the same client; the calendar and board filter by campaign; the campaign is set when the piece is created (editing it later is a Phase 2 detail).
- **CAL-002** On mobile: daily/weekly agenda and compact filters.
- **CAL-003** Drag to change date MUST validate rules (e.g. can't move an approved piece without re-approval if the date is part of what was approved — PROPOSAL); the change updates the related task. Built for planned dates: drag opens a form that needs a reason, and pieces at or after client review and scheduled pieces cannot be dragged ([PRO-015](production-approval.md), [PRO-016](production-approval.md)). Tasks follow the piece (built): an open task of the piece that was due on the old planned day moves to the new day; other tasks keep their date. PROPOSAL, pending product owner confirmation.
- **CAL-004** Duplicate a piece and open the editor from the calendar.
- **CAL-005** Each entry contains: goal, audience, pillar, format, hook, script/copy, CTA, date, media and status.
- **CAL-012** The calendar also lists tasks with a due date in the month, next to the pieces. Every entry shows its status: a piece shows its stage; a task shows open, done or overdue (past its due date and not done). Client and owner filters apply to tasks; the channel, stage and campaign filters hide them. The calendar explains what it shows (pieces with a planned or scheduled date, tasks with a due date). *Decided 2026-12-09 (answer 2A, Igor Lisboa); pending Beatriz's confirmation. Built.*
- **CAL-013** Each calendar entry shows its status as an emoji and a colour, not as printed words: the full label stays in the entry for screen readers, and a legend above the grid explains every icon and colour. Entries whose planned date is locked by PRO-016 are dimmed and say so in their tooltip. *Built 2026-12-09 (UX change requested by Igor Lisboa); pending Beatriz's confirmation.*
- **CAL-006** 30/60/90-day planning per client, platform, format, owner and campaign.
- **CAL-011** Timezone per agency; publishing date/time per channel. Dates are stored in UTC and shown in the agency timezone.

### Seasonal and assisted generation (P2)

- **CAL-007** Database of Brazilian dates: fixed, movable and industry-specific, each with source and year.
- **CAL-008** Dates selected by relevance to the client profile; MUST NOT insert holidays indiscriminately.
- **CAL-009** Configurable lead time for planning, shooting, design, review and approval.
- **CAL-010** An approved strategy generates a **draft** 30-day calendar; it requires editorial and capacity review before use.

## Data

`calendar_entries`, `campaigns`, `seasonal_events`, `content_items`.

## Screens

`/calendar`, `/seasonal`.

## Acceptance criteria

- [ ] Calendar creates and filters content by client, channel, state and date.
- [ ] Desktop shows month/week; mobile shows a daily agenda.
- [ ] Each seasonal date shows source and year.
- [ ] A generated calendar is never used without a recorded human approval.

## Open decisions

- D-26 Whether a date change after client approval requires re-approval. Superseded 2026-12-10 by D-51 (a change asks for confirmation and removes the approval; PRO-024).

## Evidence

- Filters by client, channel, owner and state on the calendar and board (CAL-001): `apps/production/tests/test_planning_filters.py`
- Tasks follow the planned date (CAL-003): `apps/production/tests/test_task_follows_planned_date.py`
- Calendar views, planned pieces and drag (CAL-001, CAL-003): `apps/production/tests/test_planned_date.py`, `apps/production/tests/test_comments_and_planning.py`
- Tasks and statuses on the calendar (CAL-012): `apps/production/tests/test_calendar_tasks.py`
- Status icons, colours, legend and full label for screen readers (CAL-013): `apps/production/tests/test_calendar_status_icons.py`
