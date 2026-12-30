---
id: crm
status: partially-implemented
phase: MVP board (D-52, D-74) / P2 research and AI drafts
version: 1.21
updated: 2026-12-30
---

# CRM and prospecting

## Goal

Follow leads on a simple six-column board, from first contact to a signed contract or a decline, in SocialMind's style (D-74). Research and outreach drafts, when they come later, are always reviewed by a human.

## Actors and permissions

Owner (yes); account manager only if an owner grants the CRM flag (D-16); others not by default. Moving a lead follows the same rule. See [roles](../product/01-roles-permissions.md).

## Requirements

- **CRM-001** The CRM board MUST have six columns, in this order: Entrar em contato (`to_contact`), Frio (`cold`), Morno (`warm`), Quente (`hot`), Contrato fechado (`closed`), Declinou (`declined`). English UI labels (PROPOSAL): To contact, Cold, Warm, Hot, Contract signed, Declined. Existing leads map new → Entrar em contato, contacted → Frio, meeting → Morno, won → Contrato fechado, lost → Declinou; Quente starts empty (G-22 Claude's call). Technical values in [states-events](../technical/states-events.md#lead). *Changed 2026-12-15 by D-74 (answer 23A by Igor Lisboa): supersedes answer 13A of 2026-11-16 (five stages: new, contacted, meeting, won, lost) and the older nine-stage text (researched → qualified → approach approved → contacted → meeting → proposal → negotiation → won/lost). Built with the five stages of 13A; to change per D-74.*
- **CRM-002** Search potential clients by niche, region and digital-presence signals, **only through allowed sources and methods** (D-13). P2.
- **CRM-003** Each lead records the information source, lookup date, fit assessment, rationale and owner. *Built 2026-12-22 (D-123): the source; the lookup date (today by default, editable); the fit assessment (Low, Medium or High, required); the owner (one person who can see the CRM, required); and the rationale (optional). Leads from before these fields show N/D. Evidence: `apps/crm/tests/test_lead_research_fields.py` (9 tests).* *Changed 2026-12-29 (D-187): the fit is no longer chosen in advance on a new lead; the person chooses it.* *An old lead without a fit opens with none chosen, so saving it never sets one by accident.*
- **CRM-004** The system MAY generate personalized DM/email drafts from evidence; it MUST require human review before anything is sent. *Changed 2026-12-15 by D-74: this approved-approach rule applies only to these AI drafts, in a later phase (P2). Moving a lead on the board needs no approved approach.* *Built 2026-12-30 with a simulated provider: CRM-020.*
- **CRM-005** The system MUST NOT send bulk campaigns/spam. *Not checked by a test: the product has no feature that sends a message to a lead (D-119).*
- **CRM-006** Interaction history, reminders and next steps per lead. *Built in part: the next action is a task (CRM-018) and stage moves are kept (CRM-015). The history of conversations is not built.*
- **CRM-007** Opt-out/objection MUST be recorded and respected. *Changed 2026-12-15 by D-74: opt-out still blocks contact. An opted-out lead shows an "Opted out" badge on its card, and the system MUST NOT offer or record new outreach for it (drafts, contact interactions). PROPOSAL (Claude's reading): the card can still be moved between columns.* *The block is built 2026-12-30: no draft is written, changed or approved for an opted-out lead (CRM-020).*
- **CRM-008** A lead with an accepted proposal MUST be convertible into a client that starts onboarding ([ONB](proposals-contracts-onboarding.md)). *Changed 2026-12-15 by D-74: when a lead is moved to Contrato fechado, the board MUST offer "Create client and start onboarding". The person may decline; the lead stays in the column and the offer stays on the lead page. Accepting creates the client from the lead's data and links them; onboarding then starts as [ONB](proposals-contracts-onboarding.md) and [CLI-006](clients-briefing.md) describe. Only people who can create clients see the offer (PROPOSAL).*
- **CRM-009** No researched content without source and date. *Built for the drafts (2026-12-30): each keeps the rationale and its lookup date.*
- **CRM-010** A lead goes to Declinou only with a reason (free text, up to 300 characters): the board asks after the drag or the Move menu, and the lead page and form have the field. Cancel leaves the card where it was. The reason shows on the lead and on its card. (D-217.) *Built 2026-12-30: `apps/crm/tests/test_decline_and_duplicates.py`, `e2e/flow_team.py`. A lead that declined before this rule shows N/D.*
- **CRM-011** When a lead is added, the platform warns about leads of the same company with the same email, profile or website in the contact, and lists them. The person can save anyway. Domains that many people share are ignored. (D-217.) *Built 2026-12-30: `apps/crm/duplicates.py`; `apps/crm/tests/test_decline_and_duplicates.py`.*
- **CRM-012** A lead has a detail page (`/crm/leads/:id/`) with its data and stage, and an edit form (`/crm/leads/:id/edit/`). Implemented 2026-12-09.
- **CRM-013** Anonymizing a lead's personal data (DAT-011) is offered once. After it, the lead is read-only and the anonymize action is hidden. The state is stored as a time (`anonymized_at`), not as a name. Implemented 2026-12-09. *Changed 2026-12-29 (D-187): offered only on the lead's own page, not on the board card.*
- **CRM-014** Each column MUST show how many leads it holds. An empty column MUST say "No prospects" ("Nenhum prospect") (D-74). *Changed 2026-12-29 (D-165, Igor): Contrato fechado and Declinado have no count; their leads are grouped by month inside the column.*
- **CRM-015** A lead card MUST be dragged freely between any two columns, backwards included, by a person allowed to move leads; the backend MUST check that permission on every move (D-74, D-16). A keyboard alternative (a stage menu on the card) MUST exist. PROPOSAL for the keyboard alternative. *Changed 2026-12-29 (D-164, Igor): on phones the six columns stay side by side in their own scroll area, and a card is moved by press and hold, then drag (`web/static/js/touch-drag.js`). The stage menu stays.*
- **CRM-016** Every move MUST be logged: who, when, from which column, to which column (D-74). The log is shown, newest first, on the lead page and is never edited. An anonymized lead (CRM-013) cannot be moved.
- **CRM-017** The board has empty, loading, success, recoverable-error (a failed move puts the card back and says so) and forbidden states. *Changed 2026-12-28 (Igor): after a move the board reloads from the server, so the stage control and the convert button show the new state without F5. Each stage column pages on its own parameter (`<stage>_page`, twenty a page); totals count the whole stage.* *Changed 2026-12-29 (D-165): in the two finished columns each month opens inside the column and loads its leads then. An open month is not paged (Claude's call). A month that fails to load says so and can be opened again.*
  *Changed 2026-12-28 (Igor): after a move, from the card's stage menu, the drag or the Move button, the board reloads from the server, so the buttons and the stage menu match the saved stage without a page reload. Also added (Igor, same day): contract signed and declined leads are grouped by the month of their outcome (the last move into that stage, or the creation date); the board shows the months with counts, and a month's leads load when it is opened (`apps/crm/outcomes.py`, `web/static/js/lead-outcomes.js`, tests `apps/crm/tests/test_lead_outcomes.py`).*
- **CRM-018** A lead's next action is a task linked to the lead (D-131, UXC-15; the Agenda is the one place for tasks). A lead task is visible to everyone who can see the task, and the task shows its lead (answer 9B, Igor 2026-12-28). Only people with CRM access can link a lead on the task form, open the lead page or filter the Agenda by lead (Claude's call). Each lead that already had a next-action text got one task by a data migration (answer 8B, Igor 2026-12-28): the title is the text, the expected date is the lead's next-action date, the owner is the lead's owner or else the organization's first owner (Claude's call, PROPOSAL). A lead with no date gets a task with no date. Anonymized leads are skipped. The lead's own next-action text and date are kept; they are not synced with the task after the migration (Claude's call, to confirm). *Decided 2026-12-28. Built 2026-12-28 (auto mode): `apps/tasks/models.py` (Task.lead), `apps/tasks/queries.py` (visibility), `apps/tasks/views.py` (form field for CRM people), `apps/crm/views.py` and `web/templates/crm/lead_detail.html` (open tasks), `apps/production/planning.py` (agenda filter by lead), migrations `tasks/0006_task_lead` and `tasks/0008_lead_next_action_tasks`. Evidence: `apps/tasks/tests/test_task_lead.py` (visibility to task viewers, the lead on the task page, CRM-only form field), `apps/tasks/tests/test_lead_next_action_migration.py` (8 tests: one task per lead, owner rule, no date, no text, anonymized, idempotent).*
- **CRM-019** The lead card shows, in this order: initial and name, source and contact, fit (coloured dot plus the word), the opted-out badge when it applies, the next action, and a footer with the Move control and the owner. The stage menu (CRM-015) opens from Move, so a closed card stays short. PROPOSAL for the layout. *Built 2026-12-29 (D-195, Igor asked for a better card): `web/templates/crm/_lead_card.html`. Evidence: `apps/crm/tests/test_lead_card.py`.*
- **CRM-020** With the AI on, a person with CRM access can ask for the draft of a first message to a lead. It is written from the rationale only; the name and contact fields are not sent to the provider. The person changes and approves it, and who approved it and when is recorded. The platform sends nothing: the approved text is copied. An approved text never changes, and a failure keeps the earlier draft. A simulated provider is labelled as such. (D-214.) *Built 2026-12-30: `apps/crm/drafts.py`; `apps/ai/tests/test_drafts.py`. Off by default. A name typed inside the rationale would be sent: to be solved before a real provider is chosen.*

## Main flow

The older flow (research → qualification → approved approach → contact → meeting → proposal → negotiation → won/lost) is replaced by D-74:

New lead (Entrar em contato) → dragged through Frio, Morno and Quente as the conversation warms up → Contrato fechado (offers "Create client and start onboarding") or Declinou (with reason). Every move is logged.

## MVP vs P2

The CRM board is in the MVP (D-52, D-74; [roadmap](../planning/roadmap.md)). MVP = board with six columns, lead page, interactions, opt-out, move log and conversion (CRM-001, 003, 005 to 008, 010 to 017). P2 = research assistance and AI drafts (CRM-002, 004); CRM-009 applies whenever researched content exists.

## States and events

The lead stage values are `to_contact`, `cold`, `warm`, `hot`, `closed`, `declined`, owned by [states-events](../technical/states-events.md#lead). Free drag: any stage to any stage (D-74).

## Data

`leads` (stage), the lead move log (lead, from stage, to stage, actor, at), `interactions`, `deals`, `proposals`, `research_sources`. See [data model](../technical/data-model.md).

## Screens

`/crm/leads/` (the six-column board), `/crm/leads/:id/`. See [screens](../ux/screens.md).

## Exceptions

Source unavailable; duplicate lead; contact who opted out; draft generation failure (keep data); a move refused by the server (the card returns to its column with a message).

## Acceptance criteria

- [x] The board shows the six columns in order, with a count on the open ones (D-165), and "No prospects" when empty (CRM-001, CRM-014). *Built 2026-12-21 (DLV-060).*
- [x] A lead can be dragged from any column to any other, and the move log records who, when, from and to (CRM-015, CRM-016). The keyboard path is the stage menu on each card. *Built 2026-12-21 (DLV-060); the drag was tried in a browser by mouse and by emulated touch on 2026-12-29.*
- [x] A person without the CRM permission cannot move a lead, even by calling the server directly (CRM-015). *Built 2026-12-21 (DLV-060).*
- [x] Moving to Contrato fechado offers "Create client and start onboarding"; accepting creates the client and starts onboarding (CRM-008). *Built 2026-12-21 (DLV-061): the offer is on the board card and the lead page, for people who can create clients (PROPOSAL); declining leaves the lead in its column.*
- [x] A recorded opt-out blocks new outreach (CRM-007). *Evidence 2026-12-30: `apps/ai/tests/test_drafts.py` (`test_somebody_who_opted_out_gets_nothing`).*
- [ ] Every researched fact shows source and date (CRM-009).
- [x] An AI draft cannot be sent without a recorded human approval (CRM-004, CRM-020). *Evidence 2026-12-30: `apps/ai/tests/test_drafts.py`; the platform sends nothing.*

## Out of scope

Automatic message sending; scraping that violates platform terms.

## Open decisions

- SocialMind simplification decided 2026-12-15: D-74, with Claude's call G-22 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- D-01 MVP scope (the CRM board itself is settled in the MVP by D-52 and D-74).
- D-13 Which prospecting sources are actually allowed (platform terms, LGPD).

## Evidence

- Column titles translated on the page (CRM-001; UI flow test finding 6): `apps/crm/tests/test_board_column_titles.py` (pt-BR and English titles); the board view passes the translated title as the third item of each column (`apps/crm/views.py`, `web/templates/crm/lead_board.html`).
- Lead detail, edit and anonymized state (CRM-012, CRM-013): `apps/crm/tests/test_lead_detail_edit.py`
- Six columns, counts and "No prospects" (CRM-001, CRM-014), move log and move rules (CRM-015 to CRM-017), opt-out flag and badge (CRM-007, partly), stage migration (G-22): `apps/crm/tests/test_board_moves.py` (20 tests). Board script: `web/static/js/lead-board.js`.
- Months inside the finished columns, no count (CRM-014, CRM-017, D-165): `apps/crm/tests/test_lead_outcomes.py`, `test_board_column_titles.py`, `test_board_paging.py`. Touch drag (CRM-015, D-164): moved a card by touch in an emulated phone (Chromium, 393 px), 2026-12-29; not tried on a real iPhone.
- Conversion of a signed lead into a client, the link on the lead, the offer and its permissions (CRM-008): `apps/crm/tests/test_lead_conversion.py` (16 tests). Code: `apps/crm/conversion.py` (`convert_lead`), `LeadConvertView`, migration `crm/0004_lead_client`.
- Lead detail page and edit (CRM-012) and anonymization (CRM-013), DLV-084 coverage pass 2026-12-28: `apps/crm/tests/test_lead_detail_edit.py` and `apps/crm/tests/test_lead_anonymize.py` (IDs cited in the test docstrings).
