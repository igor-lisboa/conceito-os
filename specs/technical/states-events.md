---
id: evt
status: draft
phase: all
version: 1.12
updated: 2026-12-30
---

# States and events

Every transition records actor, timestamp, version, rationale and external ID when there is one.

## Content

`draft → planned → in_production → internal_review → client_review → changes_requested | approved → scheduled → published | failed`

The technical states stay (G-02). Since 2026-12-15 the team sees board columns instead of stages; each column has a kind, and the kind decides the state ([PRO-026 to PRO-042](../modules/production-approval.md)). Decided by Igor Lisboa on 2026-12-15 (D-54, D-55) with Claude's calls G-02 to G-05; pending Beatriz's confirmation. **Not built.**

### Board columns

| Column kind | Standard column(s) | Technical state of a card in it |
| --- | --- | --- |
| `work` | Cronograma, Revisão de copy, Copy aprovada, Gravação, Edição, Design, Revisão, and every column the agency adds | `draft`, `planned`, `in_production` or `internal_review` |
| `client_approval` | Aprovação | `client_review` |
| `adjustment` | Ajuste | `changes_requested`, or `failed` ("Publishing failed" message, D-85, G-38) |
| `approved` | Aprovado | `approved` |
| `scheduled` | Programado | `scheduled` (a failed publication moves to Ajuste, D-85) |
| `published` | Publicado | `published` |
| Unset (no column) | — | Unchanged: the `work` state it had when its column was removed (PRO-030) |

- In `work` columns (PROPOSAL, detail of G-02): a new post starts as `draft`; a move between `work` columns does not change the state; a card that enters a `work` column from another kind becomes `in_production`; an edit that returns a piece to internal review (PRO-013) sets `internal_review`.
- Removing a column archives it (`archived_at`); its cards go to Unset. "Restore standard columns" brings the standard set back (PRO-031).

### Board moves

Every drop is one server action, checked like the Status tab (PRO-034). With free drag (D-55) a card may go from any state to a state of the target kind when the checks below pass. Who may drop where: [PRO-035](../modules/production-approval.md).

| Drop into | Input asked | Technical effect |
| --- | --- | --- |
| `work`, from `work` | — | None (move logged). |
| `work`, from another kind | Confirmation when the client approved the current version | → `in_production`. An approved version gets an `approval_removed` record (PRO-042, PRO-024). `scheduled` / `failed` is unscheduled first. |
| `client_approval` | — | Records the internal approval; → `client_review`. Refused when the client does not require approval or nobody can approve (PRO-038). |
| `adjustment` | Reason (D-55) | → `changes_requested`. From `client_review` or `approved`, also records a `manual` `changes_requested` decision (PRO-040). |
| `approved` | Reason and the client approver(s) picked (G-03) | Records `manual` approvals for the current version. Rule met → `approved`; not met → `client_review` with "X of N" (PRO-039). Client approval not required → internal approval, → `approved` (PRO-014). |
| `undo_client_approval` | The signed-in client person's own approval, within 2 minutes; link visitors cannot undo (D-142, answer 11B; POR-013) | `approved` → `client_review` when she was the only approver. Refused after the window, when the decision was a request for changes, or when others approved (D-143). Recorded as an `APPROVAL_REMOVED` with the reason "Undone by the client within the undo time." Event `content.client_approval_undone`. |
| `scheduled` | Date and time in the future | → `scheduled`; refused unless the current version is approved (PRO-041, PRO-009). |
| `published` | Published link (TD-S6) | → `published`, same approval check; from `approved` the record goes through `scheduled` in the same action (PROPOSAL). |
| Unset | — | Refused. |

- A `published` card leaves only to `approved`, as the undo publication (PRO-025).
- Each drop writes a move record (`content.moved`) and, when it changes the state, `content.state_changed`.
- Built 2026-12-17 (DLV-034): `Content.move_on_board` (`apps/production/domain/content.py`) runs the table above; the steps reuse the piece page methods. The transitions the table needs are in `ALLOWED_TRANSITIONS` (`domain/states.py`, marked "board"), and `docs/api-contracts.md` lists them. The drop rules by column kind are `domain/board.py` (`needs_for`, `STATE_FOR_KIND`). A drop that ends in another state keeps the card in the column of that state (G-59).

### Mapping to production stages (superseded 2026-12-15 by D-54; built; to change)

The table below is today's built mapping (D-12 / D-19 answer 9A). It is replaced by the board columns above.

| Production stage (UI, pt-BR) | Technical state |
| --- | --- |
| Idea ("ideia") | `draft` |
| Planned ("planejado") | `planned` |
| Script ("roteiro") | `in_production` (sub-stage) |
| Production ("produção") | `in_production` |
| Internal review ("revisão interna") | `internal_review` |
| Client approval ("aprovação do cliente") | `client_review` → `changes_requested` or `approved` |
| Scheduled ("agendado") | `scheduled` |
| Published ("publicado") | `published` |
| Analyzed ("analisado") | `published` + `analyzed_at` set (flag, not a state) |

### Rules

- `changes_requested` returns to `in_production` with a new version.
- If the client's "client approval required" setting is off ([CLI-010](../modules/clients-briefing.md)), `internal_review → approved` is allowed directly, and the record says so.
- `approved` is bound to a specific content version; editing it afterwards returns it to `internal_review` ([PRO-013](../modules/production-approval.md)). When the client had already approved, the edit or planned-date change needs the person's confirmation, which records an `approval_removed` decision in the approval history ([PRO-024](../modules/production-approval.md)).
- `published → approved` is allowed only as an undo publication with a required reason (`undo_publish`, [PRO-025](../modules/production-approval.md)). While `published`, the text and the planned date cannot change.
- `scheduled` requires `approved`, a valid connection and permission.
- `failed` NEVER masquerades as `published`; controlled retry from `failed → scheduled`. Since 2026-12-15 (D-85, G-38) a `failed` card sits in the Ajuste column and keeps its approval: it may also go `failed → published` when the post was published by hand (link required, PRO-041); moving it to a work column to change the content follows D-51 (approval removed).
- Manual publishing (until integrations exist): a person schedules the piece, then marks it `scheduled → published` after posting it by hand. Each publication records `publish_method` (`manual` for now; existing published pieces are backfilled as `manual`) ([INT-010](../modules/social-integrations.md), PROPOSAL).

### Manual moves (built in `apps/production/domain/states.py`; superseded 2026-12-15 by D-55)

*Superseded by the board moves above (D-55 reverses D-28). Kept until rebuilt; built; to change per D-55.* A person may move a piece by hand only along these edges. Every other change needs a named decision (approve, reject, schedule, unschedule, publish, fail).

| From | To | Capability |
| --- | --- | --- |
| `draft` | `planned` | edit content |
| `planned` | `in_production` | edit content |
| `changes_requested` | `in_production` | edit content |
| `in_production` | `internal_review` | edit content |

Leaving `internal_review` requires a decision with a comment when rejecting.

### Approval records

- Every approval or change request records its method: `portal`, `link` or `manual` (D-61, G-03, [PRO-043](../modules/production-approval.md)). `manual` keeps the team member and the reason; `link` keeps the typed name, IP address, device and browser, and the link ([POR-017](../modules/client-portal.md)). All are bound to one version (PRO-008).
- Views: the first and last time each approver (or link access) opened a version ([POR-027](../modules/client-portal.md)). A view never changes a state.

## Strategy and visual identity versions

`draft → sent → approved | returned`

Built 2026-12-30 ([STR-009](../modules/diagnosis-strategy.md)). An answered version never changes; the next one starts as a new draft. The 30-day plan goes `draft → approved | discarded` ([CAL-010](../modules/calendar-seasonal.md)); asking for another plan discards the draft. Events: `strategy.*` and `identity.*` (`started`, `saved`, `sent`, `approved`, `returned`), `month_plan.*` (`created`, `approved`, `discarded`).

## Approval link

`active → revoked | expired` (D-62, G-09). Decided 2026-12-15; pending Beatriz's confirmation. Not built.

- One `active` link per client. Regenerating revokes the active link and creates a new one.
- `expired` is computed from `expires_at` (only when the client's "Approval link expires" is on); `revoked` records who and when. Both are final.
- Each opening of an active link is recorded (`ApprovalLinkAccess`). Rules: [POR-019 to POR-023](../modules/client-portal.md).

## Lead

Changed 2026-12-15 by D-74 (answer 23A, Igor Lisboa; reverses CRM-001 answer 13A; G-22 Claude's call; pending Beatriz's confirmation). Not built.

`to_contact | cold | warm | hot | closed | declined`

- Free drag between any two stages; every move is logged (`lead.moved`: from, to, who, when).
- `closed` offers "make a client and start onboarding" ([CRM-008](../modules/crm-prospecting.md)).
- Opt-out (`opted_out_at`) still blocks contact ([CRM-007](../modules/crm-prospecting.md)). Built 2026-12-21 as the timestamp `opted_out_at` (blocking waits for outreach).

| Built stage (today) | New stage (G-22) |
| --- | --- |
| `new` | `to_contact` |
| `contacted` | `cold` |
| `meeting` | `warm` |
| — | `hot` (starts empty) |
| `won` | `closed` |
| `lost` | `declined` |

### Earlier pipeline (superseded 2026-12-15 by D-74)

`new → researched → qualified → contact_pending → contacted → meeting → proposal → negotiating → won | lost`

| CRM pipeline stage | Technical state |
| --- | --- |
| (just created) | `new` |
| Researched | `researched` |
| Qualified | `qualified` |
| Approach approved | `contact_pending` |
| Contacted | `contacted` |
| Meeting | `meeting` |
| Proposal | `proposal` |
| Negotiation | `negotiating` |
| Won / lost | `won` / `lost` (with reason) |

- `contacted` requires a recorded approved approach.
- Opt-out is a flag (`opted_out_at`) that blocks `contact_pending → contacted` from any state ([CRM-007](../modules/crm-prospecting.md)).

## Automated execution

`queued → running → succeeded | retryable_failed | permanently_failed | cancelled`

- `retryable_failed → queued` up to a configured limit, then `permanently_failed` (dead-letter).

## SaaS subscription

`trialing → active → past_due → grace_period → suspended → canceled`; `past_due | grace_period | suspended → active` with a gateway-confirmed payment. Durations per plan. See [saas-billing](../modules/saas-billing.md).

## Finance entry

`pending → paid` (sets `paid_at`). "Overdue" is computed: a `pending` entry past its due date; it is never stored or set by hand (D-69, G-17). Rules: [agency-finance](../modules/agency-finance.md). Not built.

## Simple statuses (no transition rules)

- Brand X-ray action item: `todo → in_progress → done → todo`, one click each ([CLI-021](../modules/clients-briefing.md), D-78).
- Paid boost status: PROPOSAL list Planned, Active, Paused, Finished, chosen freely (G-25, [paid-boosts](../modules/paid-boosts.md)).
- Onboarding and offboarding steps are done or not done (`done_at`, `done_by`); no state machine ([ONB](../modules/proposals-contracts-onboarding.md), D-75).

## Trends and updates

- Trend: `emerging | growing | established | declining`
- Platform update: `confirmed | testing | rumor`

## Rules

- **EVT-001** Invalid transitions are rejected by the backend.
- **EVT-002** Notification events are idempotent (no duplicates).
- **EVT-003** New states MUST be recorded here before being implemented.
- **EVT-004** Each state machine is implemented once, server-side, and covered by tests of every allowed and a sample of forbidden transitions. PROPOSAL.
- **EVT-005** A content item's column kind and technical state MUST agree with the [board columns](#board-columns) table; the backend rejects a drop or save that breaks it. (G-02; 2026-12-15, pending Beatriz's confirmation.)
- **EVT-006** Every board move and every lead move MUST be logged with from, to, who and when; the log is append-only. (D-55, D-74.)
- **EVT-007** A client MUST NOT have more than one `active` approval link; `revoked` and `expired` links never become active again. (G-09.)
- **EVT-008** The events below MUST be audited (actor, time, organization, and the client when there is one). Added 2026-12-15 (D-54, D-55, D-61 to D-63, D-74); names PROPOSAL; not built.

| Event | When | Main data |
| --- | --- | --- |
| `content.moved` | A card changes column (drag, Status tab, column removal) | from and to column, reason or note |
| `content.approval_recorded` (exists) | An internal or client decision is recorded | stage, decision, version, method (`portal`, `link`, `manual`), recorded by, reason |
| `content.approval_viewed` | An approver or link access opens a version for the first time | version, viewer or link access |
| `client.approval_link_created` | A link is created or regenerated | link, expiry |
| `client.approval_link_revoked` | A link is revoked (by hand or by regenerating) | link, who |
| `client.approval_link_opened` | An active link is opened | link, IP address, device, typed name |
| `chat.message_posted` / `chat.message_edited` / `chat.message_deleted` | A post-chat or general-chat message changes | client, post (or general), author or link name |
| `campaign.created` / `campaign.updated` / `campaign.deleted` / `campaign.restored` | A campaign of a client changes (D-169, CLI-025). Its chat messages are not audited | client |
| `person.data_exported` / `lead.data_exported` | A copy of a person's or a lead's data is downloaded (SEC-009) | whether it was the person's own |
| `client.data_exported` / `client.data_imported` | A client's data is read by, or arrives from, another instance (DTR-013). No actor: it is done with the instance's token | whether existing records were replaced |
| `board.columns_changed` | A column is added, renamed, moved or removed | column, before and after |
| `board.columns_reset` | "Restore standard columns" | — |
| `lead.moved` | A lead changes stage | from and to stage |
| `outreach_draft.written` / `.approved` / `.discarded` | The AI draft of a first message (CRM-020) | lead and provider, never the text |

## Open decisions

- SocialMind simplification decided 2026-12-15: D-54, D-55, D-61, D-62, D-63, D-69, D-74, D-78 (G-02 to G-05, G-09, G-17, G-22, G-25) ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
