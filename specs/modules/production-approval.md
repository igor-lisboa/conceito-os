---
id: pro
status: partially-implemented
phase: MVP
version: 2.6
updated: 2026-12-10
---

# Production, content and approval

## Requirements

- **PRO-001** Production stages shown to users: `idea → planned → script → production → internal review → client approval → scheduled → published → analyzed`. They map onto the fixed technical content states in [states-events](../technical/states-events.md#content). Whether agencies can rename/add stages is D-19.
- **PRO-002** A content item has briefing, artwork/file, script, full caption, hashtags, CTA, date/channel and versions.
- **PRO-003** Editor with autosave, attachments, per-network preview and "send to review". On phones, the MVP uses one page (decided 2026-11-16, answer 2A, confirms D-29). The step-by-step editor (`Text → Media → Date/network → Review → Send for approval`) is Phase 2.
- **PRO-004** Versions, revision count, comments (with mentions), owners and due dates. *PROPOSAL (2026-11-02, built, pending D-30): the author may edit their own comment, which is then marked as edited, and delete it. An edit notifies a person mentioned for the first time, and does not notify people already mentioned (decided 2026-11-16, D-30). Only the author changes a comment; others get forbidden. Comments are not edited from the client portal. Version comparison (PROPOSAL, built 2026-11-16): any internal person who can see a piece can compare two of its versions side by side, read-only, at `/content/:id/compare/`, with the earlier and later version chosen by number (default: the last two). Changed fields are marked in text, not by colour alone. Not available from the client portal.*
- **PRO-005** Production Kanban: move cards according to rules and permissions; comment; log time; flag blockers. On mobile, a list filterable by stage (no horizontal dragging).
- **PRO-006** Preview of images, carousels and videos, and the full caption text.
- **PRO-007** Client approval: approve, or request changes with a comment; the decision returns to the editor with history. Several people of the client may approve the same version (PRO-022); a request for changes from anyone sends it back at once.
- **PRO-008** Auditable approval history **per publication**, tied to the exact approved version.
- **PRO-009** Automatic publishing NEVER happens without the required approval.
- **PRO-010** A rejection creates a new version without losing the previous one.
- **PRO-011** Edit conflicts are detected and handled without losing content.
- **PRO-012** Scope, copy and guideline (DNA) check before sending for approval (AI-assisted, human-approved; P2+).
- **PRO-013** Editing a piece after it was approved or sent to the client returns it to internal review, and the client approval for the old version no longer applies: the client must approve the new version again (PRO-007, PRO-008). The owner must confirm before the save, and sees a warning saying so (PRO-024). PROPOSAL — follows from PRO-008; confirmed by Igor Lisboa on 2026-12-10 (answer to the open items), pending Beatriz's confirmation.
- **PRO-014** If the client's "client approval required" setting is off ([CLI-010](clients-briefing.md)), internal approval is sufficient, and the record says so.
- **PRO-015** A piece that is not scheduled yet MAY have a planned date. Each change MUST record a reason, the old and the new date, in the audit log. Changing the date does not change the state. Confirmed (D-27): the planned date is an internal planning date.
- **PRO-016** The planned date MAY change at any state until the piece is published, except while it is scheduled. A scheduled piece MUST first be unscheduled before its planned date changes. A published piece MUST NOT change its planned date (PRO-025 undoes the publication first). If the client has already approved the current version, a change MUST ask the person to confirm, and the confirmation removes that approval (PRO-024). Answered by Igor Lisboa on 2026-12-10 (open item 2, which replaces the earlier lock of D-50 option B); pending Beatriz's confirmation ([D-50](../planning/risks-open-decisions.md)). PD-46 is superseded for this point.
- **PRO-017** On the production board a card MAY be moved by drag only along the manual moves of PD-41 (draft → planned, planned → in production, changes requested → in production, in production → internal review). The drop sends the same action as the piece page, so the server applies the same rule. Approvals, rejections, scheduling and publishing stay on the piece page, because they need a comment, a date or a link. A card the person cannot edit is not draggable. Confirmed (D-28).
- **PRO-018** The media link is optional when a piece is created or a version is saved, and the form says so. Implemented 2026-12-09.
- **PRO-019** On the piece page the planned date is a closed panel: it shows the date, and the change form opens only when the person asks for it. The production board cards show the channel, planned date, client and responsible person. UI rules only; no state or permission changes. Implemented 2026-12-09.

- **PRO-023** The new-content form explains, in text only, what is required to save (client, title, channel, format), what is optional and can be added later, how the planned date works (PRO-015, PRO-016: internal planning date, a reason per change, open until the piece reaches client review), how editing works (no time limit; each save is a new version; approved or client-reviewed pieces return to internal review; a scheduled piece must be unscheduled first; published pieces cannot be edited), and that the publishing date is set after approval and must be in the future. No rule is set by the text. *Built 2026-12-10, requested by Igor Lisboa; pending Beatriz's confirmation. The 'no time limit' answer is what the code does today; Beatriz has not stated a window.*
- **PRO-022** The client's approval rule (CLI-010) decides how many people must approve a version before it is approved: `any` (one person, default), `all` (every person with access at decision time, at least one), or `minimum` (a set number from 0 to the number of people with access right now; 0 means approval is not required). Each person approves once per version; approvals on an older version do not count. Until the rule is met the piece stays in client review and the progress is shown ('N of M approvals so far for this version'); the event `content.client_approval_recorded` is audited, and the client people who have not approved yet get a message with the new count (`client_approval_progress`, NTF-011). A piece cannot be sent to client review while nobody on the client's side can approve it (any mode). The rule is read when the decision is made. Sending to client review needs at least one person who can approve (answer 2B); the portal shows counts only (POR-011). *Built 2026-12-09 (requested by Igor Lisboa); pending Beatriz's confirmation (D-48).*
- **PRO-020** The content list filters by stage, client, date (the scheduled date, or the planned date when nothing is scheduled) and client approval: waiting for client, approved by client (for the current version only, PRO-007, PRO-013), or not required (PRO-014). The list shows the date and the client approval. Filters are kept in the URL; a client outside the person's access is never offered or shown (SEC-017). *Built 2026-12-09 (requested by Igor Lisboa); pending Beatriz's confirmation.*
- **PRO-021** The new-content form and the piece page are simplified without changing any rule: the form groups fields into the piece, the text and media, with campaign and responsible person in a closed section. The piece page has one card for the next step, one for the text (with a closed editor for a new version), and closed sections for the planned date, comments, approval history and duplication. *UX change, built 2026-12-09; pending Beatriz's confirmation.*
- **PRO-024** A change to the planned date or to the text (a new version) of a piece whose current version the client has already approved MUST show a confirmation before saving. If the person confirms, the save MUST remove that client approval (a `approval_removed` record in the approval history, which keeps earlier approvals), and the piece MUST return to internal review; the client must approve the new version again. Without confirmation nothing changes. The change is audited with the reason. PROPOSAL — answer by Igor Lisboa on 2026-12-10 (open item 2), pending Beatriz's confirmation. The text-edit case is also asked of Beatriz (open item 6 in the open-decisions document).
- **PRO-025** A piece in state "published" MAY be sent back to "approved" by an action with a required reason (undo publication), for a mistake such as a wrong status change. While the piece is published, its text and planned date MUST NOT change. The undo clears the published date, link and method. The action needs the schedule permission (AUTH capability `SCHEDULE_CONTENT`) and is audited. PROPOSAL — answer by Igor Lisboa on 2026-12-10 (open item 3A), pending Beatriz's confirmation.

## Data

`content_items` (with `planned_for`, PRO-015), `content_versions`, `assets`, `approvals`, `tasks`, `comments`, `time_entries`.

## Screens

`/production`, `/content/:id`, `/approvals`.

## Acceptance criteria

- [ ] Kanban changes state with permission checks and an audit trail.
- [ ] Content has briefing, artwork, script, caption, CTA and versions.
- [ ] A piece only reaches "scheduled" with a recorded approval of its current version.
- [ ] Notifications are not duplicated.

## Open decisions

- D-19 Configurable stages vs fixed states.
- D-21 Client approval required: per client / per content.

## Evidence

- Comment edit and delete (PRO-004, PROPOSAL): `apps/production/tests/test_comment_edit_delete.py`
- Version comparison (PRO-004, PROPOSAL): `apps/production/tests/test_version_compare.py`
- Domain rules: `apps/production/tests/domain/test_content.py`, `test_states.py`
- Use cases and permissions: `apps/production/tests/application/test_content_service.py
- Persistence round-trip: `apps/production/tests/adapters/test_django_repository.py
- Screens: `apps/production/tests/test_views.py`, read side: `apps/production/tests/test_queries.py`
- Planned date, reason and lock (PRO-015, PRO-016): `apps/production/tests/test_planned_date.py`
- Board drag along the manual moves (PRO-017): `apps/production/tests/test_board_drag.py`
- Optional media link and closed planned-date panel, board card content (PRO-018, PRO-019): `apps/production/tests/test_content_form_layout.py`
- Content list filters and columns (PRO-020): `apps/production/tests/test_content_list_filters.py`
- Simplified form and piece page (PRO-021): `apps/production/tests/test_content_form_layout.py`, `apps/production/tests/test_content_list_filters.py`
- Content guide (PRO-023) and card headers that show Show/Hide (PRO-021): `apps/production/tests/test_content_guide_and_disclosure.py`
- Planned-date rule by state (PRO-016), confirmation and approval removal for date and text (PRO-013, PRO-024), undo publication (PRO-025): `apps/production/tests/test_planned_date_lock_and_edits.py` (680 tests OK on SQLite and on local PostgreSQL 17, 2026-12-10)
- Collapsible desktop menu (NAV-008): `apps/core/tests/test_sidebar_collapse.py`
