---
id: pro
status: partially-implemented
phase: MVP
version: 1.9
updated: 2026-12-09
---

# Production, content and approval

## Requirements

- **PRO-001** Production stages shown to users: `idea → planned → script → production → internal review → client approval → scheduled → published → analyzed`. They map onto the fixed technical content states in [states-events](../technical/states-events.md#content). Whether agencies can rename/add stages is D-19.
- **PRO-002** A content item has briefing, artwork/file, script, full caption, hashtags, CTA, date/channel and versions.
- **PRO-003** Editor with autosave, attachments, per-network preview and "send to review". On phones, the MVP uses one page (decided 2026-11-16, answer 2A, confirms D-29). The step-by-step editor (`Text → Media → Date/network → Review → Send for approval`) is Phase 2.
- **PRO-004** Versions, revision count, comments (with mentions), owners and due dates. *PROPOSAL (2026-11-02, built, pending D-30): the author may edit their own comment, which is then marked as edited, and delete it. An edit notifies a person mentioned for the first time, and does not notify people already mentioned (decided 2026-11-16, D-30). Only the author changes a comment; others get forbidden. Comments are not edited from the client portal. Version comparison (PROPOSAL, built 2026-11-16): any internal person who can see a piece can compare two of its versions side by side, read-only, at `/content/:id/compare/`, with the earlier and later version chosen by number (default: the last two). Changed fields are marked in text, not by colour alone. Not available from the client portal.*
- **PRO-005** Production Kanban: move cards according to rules and permissions; comment; log time; flag blockers. On mobile, a list filterable by stage (no horizontal dragging).
- **PRO-006** Preview of images, carousels and videos, and the full caption text.
- **PRO-007** Client approval: approve, or request changes with a comment; the decision returns to the editor with history.
- **PRO-008** Auditable approval history **per publication**, tied to the exact approved version.
- **PRO-009** Automatic publishing NEVER happens without the required approval.
- **PRO-010** A rejection creates a new version without losing the previous one.
- **PRO-011** Edit conflicts are detected and handled without losing content.
- **PRO-012** Scope, copy and guideline (DNA) check before sending for approval (AI-assisted, human-approved; P2+).
- **PRO-013** Editing a piece after it was approved invalidates that approval and returns it to review. PROPOSAL — follows from PRO-008.
- **PRO-014** If the client's "client approval required" setting is off ([CLI-010](clients-briefing.md)), internal approval is sufficient, and the record says so.
- **PRO-015** A piece that is not scheduled yet MAY have a planned date. Each change MUST record a reason, the old and the new date, in the audit log. Changing the date does not change the state. Confirmed (D-27): the planned date is an internal planning date.
- **PRO-016** The planned date MUST NOT change once the piece reaches client review, nor while it is scheduled or published ([PD-46](../planning/risks-open-decisions.md)). Confirmed (D-26, D-27): the lock applies after client review.
- **PRO-017** On the production board a card MAY be moved by drag only along the manual moves of PD-41 (draft → planned, planned → in production, changes requested → in production, in production → internal review). The drop sends the same action as the piece page, so the server applies the same rule. Approvals, rejections, scheduling and publishing stay on the piece page, because they need a comment, a date or a link. A card the person cannot edit is not draggable. Confirmed (D-28).
- **PRO-018** The media link is optional when a piece is created or a version is saved, and the form says so. Implemented 2026-12-09.
- **PRO-019** On the piece page the planned date is a closed panel: it shows the date, and the change form opens only when the person asks for it. The production board cards show the channel, planned date, client and responsible person. UI rules only; no state or permission changes. Implemented 2026-12-09.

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
