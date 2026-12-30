# Internal contracts: states, events and notifications (TD-49)

Written from the code, as of 2026-11-16. The specification these come from is
[specs/technical/states-events.md](../specs/technical/states-events.md); the rules
live in the code (`apps/production/domain/states.py`, `apps/notifications/adapters.py`).

**What this document covers.** Conceito OS has no public JSON HTTP API yet. Its
contracts are the internal ones below: state machines, the events each change writes to
the audit trail, and the notification kinds. Two things in the spec are **not built**, so
they have no contract here:

- **Jobs and queues.** Automated execution (automations, scheduled publishing by a worker)
  is a later phase (TD-21, TD-22, TD-46). Today publishing is marked by hand.
- **Webhooks and external APIs.** Social network connections are TD-20 (P2).

A test (`apps/production/tests/test_api_contracts.py`) reads the tables below and fails
if they differ from the code. Change the code and this file in the same piece of work.

---

## Content states

Source: `ContentState` and `ALLOWED_TRANSITIONS` in `apps/production/domain/states.py`.
Any change not in the table is rejected by the backend (EVT-001).

| From | To |
| --- | --- |
| `draft` | `planned` |
| `draft` | `internal_review` |
| `draft` | `changes_requested` |
| `planned` | `in_production` |
| `planned` | `internal_review` |
| `planned` | `changes_requested` |
| `in_production` | `internal_review` |
| `in_production` | `changes_requested` |
| `internal_review` | `in_production` |
| `internal_review` | `client_review` |
| `internal_review` | `changes_requested` |
| `internal_review` | `approved` |
| `client_review` | `in_production` |
| `client_review` | `internal_review` |
| `client_review` | `changes_requested` |
| `client_review` | `approved` |
| `changes_requested` | `in_production` |
| `changes_requested` | `internal_review` |
| `approved` | `in_production` |
| `approved` | `internal_review` |
| `approved` | `changes_requested` |
| `approved` | `client_review` |
| `approved` | `scheduled` |
| `scheduled` | `approved` |
| `scheduled` | `published` |
| `scheduled` | `failed` |
| `published` | `approved` |
| `failed` | `in_production` |
| `failed` | `internal_review` |
| `failed` | `changes_requested` |
| `failed` | `scheduled` |
| `failed` | `published` |

`published` can only go back to `approved`, when the publication was recorded by mistake (PRO-025). The states are: `draft`, `planned`, `in_production`,
`internal_review`, `client_review`, `changes_requested`, `approved`, `scheduled`,
`published`, `failed`.

Approval decisions recorded on a version: `approved`, `changes_requested`, `approval_removed` (the team confirmed a change after approval, PRO-024). Approval
stages: `internal`, `client`.

## Lead and proposal states

Source: `apps/crm/models.py`.

- Lead stage: `to_contact`, `cold`, `warm`, `hot`, `closed`, `declined` (CRM-001; the board order).
- Proposal status: `draft`, `sent`, `accepted`, `rejected`.
- Lead source: `referral`, `instagram`, `website`, `other`.

## Audit events

Every change writes one row to the append-only audit trail (`AuditEvent`, SEC-007). The
action names come from the code: constants and the events the content lifecycle emits.

| Action | Written when |
| --- | --- |
| `member.invited` | A team member is invited (`apps/accounts/team.py`) |
| `member.updated` | An owner changes a team member's role, CRM access or clients (`apps/accounts/team.py`) |
| `member.removed` | A member's access is removed |
| `organization.created` | A platform administrator creates a company and names its first owner (`apps/accounts/team.py`, D-47) |
| `client.created` | A client is created (`apps/clients/services.py`) |
| `client.updated` | A client's name, contact email or approval rule is changed; metadata lists each changed field as `from`/`to` (`apps/clients/services.py`) |
| `client.archived` | A client is archived |
| `client.data_exported`, `client.data_imported` | A client is copied to or from another instance (`apps/transfer/`) |
| `briefing.updated` | A client's brand briefing is saved |
| `briefing.sent` | A client person sends the briefing; metadata holds the version number, never the answers (`apps/onboarding/briefing.py`) |
| `proposal.document_created`, `proposal.document_sent`, `proposal.document_answered` | A version of a proposal or contract text is made, recorded as sent, or answered (`apps/crm/documents.py`) |
| `document_template.created`, `.changed`, `.reviewed`, `.deleted` | A template changes |
| `finance.invoice_recorded`, `finance.invoice_canceled` | An agency invoice is recorded or canceled (`apps/finance/invoices.py`) |
| `finance.rate_set`, `finance.scope_set` | The hourly cost of a person, or what was agreed with a client, is saved; never the amounts |
| `time.recorded`, `time.deleted` | A person records or deletes their own hours |
| `content.created` | A piece is created |
| `content.version_added` | A new version of a piece is saved |
| `content.state_changed` | A piece changes state (this also sends notifications) |
| `content.planned_date_changed` | A planned date changes (with its reason) |
| `content.approval_recorded` | An internal or client decision is recorded on a version |
| `content.client_approval_recorded` | One client person approves a version, but the rule needs more people; metadata holds the version, approvals so far and approvals needed |

Each audit row holds: organization, actor, action, entity type and ID, metadata, time.

## Notification kinds

Source: `KIND_MESSAGES`, `CLIENT_KINDS` and `REJECTION_KINDS` in
`apps/notifications/adapters.py`. Each notification is unique per recipient and event
key, so a repeated event creates no duplicate (EVT-002).

Triggered by a state change (`NOTIFICATION_KINDS` in
`apps/production/application/content_service.py`), or by a comment mention.

| Kind | Triggered by | Recipients |
| --- | --- | --- |
| `internal_review` | `in_production` → `internal_review` | Owners and account managers with access to the client, plus the piece's assignees who can open it (NTF-013), except the actor |
| `client_review` | `internal_review` → `client_review` | Client members with access to the brand |
| `client_approval_progress` | A client person approves, but more approvals are needed (PRO-022) | Client members with access to the brand who have not approved this version yet; one message per new count |
| `changes_requested` | `client_review` → `changes_requested` | Owners and account managers with access to the client, plus the piece's assignees who can open it (NTF-013), except the actor. A decision through the link names the typed name (NTF-016) |
| `approved_by_client` | `client_review` → `approved` | Owners and account managers with access to the client, plus the piece's assignees who can open it (NTF-013), except the actor. A decision by hand or through the link ends with who gave it (NTF-016) |
| `internal_rejected` | `internal_review` → `in_production` | The piece's owner, if it has one; otherwise owners and account managers |
| `publish_failed` | `scheduled` → `failed` | Owners and account managers with access to the client; carries the failure reason |
| `mention` | A comment that mentions a person | Internal members whose email is mentioned and who can open the piece, except the author (NTF-006, D-31). |
| `task_assigned` | A new task is saved with a responsible person (NTF-007) | The responsible person only, if they can see the task (its client); not when they assign it to themselves |
| `piece_assigned` | A person is added as an assignee of a post, on create or when the assignees change (NTF-012) | That person only, if a team member who can open the post; once per post; not the actor |
| `general_chat_message` | A new message in a client's general chat (NTF-014, DLV-045): a client person's message notifies the client's account managers; a team member's message notifies the client people with a login | Not the author; a link message names the typed name. Chat email at most once per chat per person per hour (NTF-015) |
| `chat_message` | A new post-chat message (NTF-014): a client person's message notifies the assignees and the client's account managers; a team member's message notifies the client people with access to the brand | Not the author, not anyone the same message mentions by email (they get `mention`); only people who can open the post. Chat email at most once per chat per person per hour (NTF-015) |
| `task_due_soon` | `python manage.py send_due_reminders` (run once a day): an open task with a responsible person is due within the company's reminder days (default 3) | The responsible person only, if they can see the task; once per task and due date |
| `briefing_sent` | A client person sends the briefing (ONB-020); once per version | Owners and account managers with access to the client |
| `strategy_sent` | The team sends a version of the strategy or of the visual identity to the client (STR-004, BRD-007); once per version | The people of the client who approve |
| `identity_sent` | The team sends a version of the strategy or of the visual identity to the client (STR-004, BRD-007); once per version | The people of the client who approve |
| `strategy_approved` | A person of the client answers in the portal; once per version | Owners and account managers with access to the client |
| `strategy_returned` | A person of the client answers in the portal; once per version | Owners and account managers with access to the client |
| `identity_approved` | A person of the client answers in the portal; once per version | Owners and account managers with access to the client |
| `identity_returned` | A person of the client answers in the portal; once per version | Owners and account managers with access to the client |
| `plan_assigned` | A 30-day plan is approved and its posts are created (CAL-010); once per plan, instead of one message per post | The person chosen for the posts |
| `entry_overdue` | Once a day: a client's income entry passed its due date without being paid (FIN-035); once per entry and due date, without the amount | Owners |
