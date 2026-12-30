---
id: dat
status: draft
phase: all
version: 1.47
updated: 2026-12-30
---

# Data model — initial entities

## From the source spec

| Entities | Responsibility |
| --- | --- |
| `organizations` | Companies/agencies; future subscriptions. `contact_email` (optional, added 2026-12-30, D-221): what the agency's clients see in the portal |
| `users`, `memberships`, `roles` | Users and permissions |
| `clients`, `social_accounts` | Clients and authorized social accounts |
| `brand_dna`, `strategies`, `strategy_versions` | Knowledge and versioned strategy. *Strategy versions built 2026-12-30 as `StrategyVersion`; no `brand_dna` table (D-208).* |
| `competitors`, `research_sources` | Research with source and date. *Built 2026-12-30 as `Competitor` and `ResearchClaim`.* |
| `content_items`, `assets`, `content_versions` | Content, media and revisions |
| `calendar_entries`, `campaigns`, `seasonal_events` | Schedule, campaigns, seasonality. *Seasonal dates built 2026-12-30, see below.* |
| `tasks`, `comments`, `approvals`, `audit_events` | Operations, feedback and trails |
| `platform_metrics`, `metric_snapshots` | Metrics, source and period |
| `leads`, `interactions`, `deals`, `proposals` | Prospecting and sales |
| `contracts`, `invoices`, `costs`, `time_entries` | Finance, scope, effort |
| `trend_signals`, `platform_updates`, `experiments` | Intelligence and experiments |
| `notifications`, `automations`, `executions` | Alerts, workflows and errors |
| `connectors`, `oauth_tokens` | Configuration and secure credentials |

## Added in the review (PROPOSAL)

| Entity | Why | Source |
| --- | --- | --- |
| `invitations` | Expiring invitations with role, client scope, flags | AUTH-011, PRM-007 |
| `member_client_access` | Which clients each member can access (could also live in `memberships`) | PRM-002 |
| `notification_preferences` | Per-user preferences by type/channel | NTF-005 |
| `brand_identity_versions` | Versioned identity proposals and approvals. *Built 2026-12-30 as `IdentityVersion`.* | BRD-008 |
| `proposal_templates`, `contract_templates` | Reusable templates. *Built as one table, `document_templates`.* | ONB-001, ONB-003 |
| `onboarding_checklists` | Checklist templates and per-client instances | ONB-006 |
| `subscriptions`, `platform_invoices`, `payment_events` | SaaS billing kept separate from agency finance | BIL-*, D-11 |
| `agency_invoices` | Rename of `invoices` for context A if D-11 splits them | FIN-*, D-11 |

## Added by the SocialMind simplification (2026-12-15)

- Built 2026-12-17 (DLV-033): `content_versions` gets `title`, `content_format` and `networks` (comma-separated network codes), so each version keeps what the client saw (PRO-051, PRO-052). Migration `0011_version_snapshot` fills existing versions from the piece's current values (PROPOSAL: earlier versions did not keep them, so their history is approximate). The snapshot is in `apps/production/models.py` (`ContentVersion`).

- Built 2026-12-16 (DLV-030, D-112, D-113): `BoardColumn` (`apps/production/models.py`) with `standard_key`, `name`, `kind`, `position` and `archived_at`; `content_items.column` (nullable, null means Unset). Migration `0009_board_columns` creates the standard set for each company and maps existing pieces by state; technical states do not change. The rules are in `apps/production/domain/board.py`.

Decided 2026-12-15 (D-52 to D-80, answers by Igor Lisboa; gaps filled by Claude's calls G-NN; [plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation. **Not built.** Field lists are the shared names; types, indexes and migrations are set when built. Every new table has `organization_id` (DAT-001), a UUID key (DAT-010) and soft delete (DAT-007). The module specs own the rules.

### New entities

| Entity (table) | Fields | Notes | Source |
| --- | --- | --- | --- |
| `BoardColumn` (`board_columns`) | organization, name, kind (`work`, `client_approval`, `adjustment`, `approved`, `scheduled`, `published`), position, is_standard, archived_at | Per organization. "Unset" is not a row (DAT-014). | [PRO](../modules/production-approval.md), D-54, G-02 |
| `ContentMove` (`content_moves`) | content_item, from_column, to_column, actor, at, note, reason | The move log; append only. `reason` is required for a manual move into Ajuste or Aprovado. | D-55, G-03 |
| `ApprovalView` (`approval_views`) | content_item, version, viewer (user) or approval_link with typed_name, created_at | "Who saw" a version. Built 2026-12-17 (DLV-035): one append-only row per open with the viewer and the version (migration `0013_approval_views`); first and last seen are derived from the rows, not stored (G-63). The link viewer built 2026-12-29 (migration `0020_view_through_link`): the link and the typed name are kept in the row, as in `comments`. | D-55, D-61 |
| `ApprovalLink` (`approval_links`) | client, token_hash (lookup), token (encrypted at rest; for Copy, G-29), created_by, created_at, revoked_at, revoked_by | One active link per client (DAT-016): a partial unique index on client where revoked_at is null. Built 2026-12-18 (DLV-040; `apps/portal/models.py`, migration `portal/0001_initial`). Expiry is not stored: created_at plus the client's days, or none (POR-020, G-71). | [POR](../modules/client-portal.md), D-62, G-09 |
| `ApprovalLinkAccess` (`approval_link_accesses`) | approval_link, at, ip_address, user_agent, typed_name | One row per opening. Personal data (G-28). Built 2026-12-18 (DLV-041; migration `portal/0002`): append-only in the model; the link page writes it. | D-62, G-08 |
| `ChatMessage` (`chat_messages`) | organization, client, content_item (null = the client's general chat), author (user, nullable), link_name, via_link, body, edited_at, deleted_at | Text and links only (G-11). Internal notes stay in `comments` (team only). | D-63, G-11 | *Decided 2026-12-30 (D-198): this table holds the client's general chat only (`ClientChatMessage`; G-88). The chat of a post is in `comments` with `kind` = chat, `typed_name` and `approval_link`; internal notes have `kind` = note.* |
| `ClientNetworkHandle` (`client_network_handles`) | client, network, handle, enabled | Several rows per network (CLI-027, D-186). `enabled` false: taken off the client, kept for the posts that name it. No password field, ever (SEC-014, D-80). | D-67, G-15, D-186 |
| `FinanceCategory` (`finance_categories`) | organization, type (`income`, `expense`), name, archived_at | A category in use is archived, never deleted (G-18). *Built 2026-12-21 (DLV-070): `apps/finance/models.py`, migration `finance/0001_finance_categories`.* | [FIN](../modules/agency-finance.md), D-70 |
| `FinanceSettings` (`finance_settings`) | organization (one per organization), business_day_country (ISO alpha-2, blank allowed) | *Added 2026-12-28 (D-156, FIN-030).* |
| `Holiday` (`holidays_holiday`) | country (ISO alpha-2), date, name, source | *Added 2026-12-28 (D-156, CAL-041). Not per organization: one country-agnostic calendar, unique per country, date and name, filled by the `import_holidays` command.* |
| `FinanceEntry` (`finance_entries`) | organization, description, type, category, amount, due_date, paid_at, status (`pending`, `paid`), client (nullable), series (nullable), notes, fee_month (nullable; the month a client fee entry is for, FIN-016), edited_by_hand (FIN-017) | "Overdue" is computed, not stored (G-17). Money per DAT-009. Agency finance (context A), never SaaS billing (D-11). *Built 2026-12-21 (DLV-071, DLV-072): `apps/finance/models.py`, migrations `finance/0002_finance_entries` and `finance/0003_recurring_entries`; `series` links to `RecurringSeries`.* | D-68, D-69 |
| `RecurringSeries` (`recurring_series`) | organization, client (nullable), kind (`manual`, `client_fee`), frequency (`weekly`, `monthly`, `bimonthly`, `quarterly`, `four_monthly`, `yearly`), month (yearly only, D-195), filled_until and stopped (D-196, D-197), day_of_month, business_day, weekday, starts_on | *Changed 2026-12-28 (D-156): one day rule per series: `weekday` (weekly), `business_day` (monthly) or `day_of_month`.* | *Built 2026-12-21 (DLV-072); the `client` and `kind` columns added 2026-12-22 (DLV-073). Named `kind` as in the code (D-121).* | `client_fee` series come from the client's monthly fee (D-67, G-16). | D-67, G-16 |
| `MonthOpeningBalance` (`finance_month_opening_balances`) | organization, year, month, currency, amount | *Changed 2026-12-28 (D-158): one per organization, month and currency; no conversion.* | Only for a typed override; other months carry over (G-19). Every override is audited. *Built 2026-12-22 (DLV-074); unique per organization and month. No `typed_by` column: the actor is in the audit event (D-121).* | D-71, G-19 |
| `Checklist` (`checklists`) | client, kind (`onboarding`, `offboarding`), started_at, started_by | Replaces the PROPOSAL `onboarding_checklists` above. | [ONB](../modules/proposals-contracts-onboarding.md), D-75, G-23 |
| `ChecklistStep` (`checklist_steps`) | checklist, area (`administrative`, `financial`, `client_service`, `operational`), title, is_default, position, done_at, done_by, note, hidden_at, hidden_by | Progress % = done steps ÷ steps not hidden. Only default steps are hidden; custom steps are deleted (ONB-014). *Built 2026-12-21 (DLV-062): `apps/onboarding/models.py`, migration `onboarding/0001_initial`; the table names are `checklists` and `checklist_steps`.* | D-75, D-82 |
| `StandardStep` (`checklist_standard_steps`) | organization, kind, area, standard_title (the step of ONB-013 it comes from, or empty), name (what the owner wrote, or empty), position, deleted_at | The list new checklists start from. Written the first time the owner opens it. Not copied with a client (DTR-003). *Built 2026-12-30.* | [ONB](../modules/proposals-contracts-onboarding.md), D-199 |
| `Briefing` (`briefings`) | organization, client (one each), answers (the draft), revision, updated_at | What the client writes in the portal. The team never reads the draft. *Built 2026-12-30.* | [ONB-020](../modules/proposals-contracts-onboarding.md) |
| `BriefingVersion` (`briefing_versions`) | organization, briefing, number, answers, sent_by, sent_at | One per send; never changed. *Built 2026-12-30.* | ONB-020 |
| `StrategyVersion` | organization, client, number, state (`draft`, `sent`, `approved`, `returned`), content, revision, who sent and answered, evidence | One row per version. *Built 2026-12-30.* | [STR](../modules/diagnosis-strategy.md), STR-009 |
| `IdentityVersion` | The same, plus chosen_direction | *Built 2026-12-30.* | [BRD](../modules/brand-identity.md) |
| `Competitor` | organization, client, name, link, notes, observation date | *Built 2026-12-30.* | STR-007 |
| `ResearchClaim` | organization, client, kind (`fact`, `hypothesis`), topic, text, source, date | The database refuses a fact without source and date. *Built 2026-12-30.* | STR-002 |
| `SeasonalProfile` | organization, client (one each), segments | *Built 2026-12-30.* | [CAL](../modules/calendar-seasonal.md), CAL-008 |
| `SeasonalPick` | organization, client, key, name, day, source | *Built 2026-12-30.* | CAL-046 |
| `SeasonalLeadTime` | organization (one each), five numbers of days | Not copied with a client. *Built 2026-12-30.* | CAL-009 |
| `AgencyDate` | organization, name, day, source | Not copied with a client. *Built 2026-12-30.* | CAL-007 |
| `MonthPlan` | organization, client, strategy, starts_on, formats, assignee, rows, state (`draft`, `approved`, `discarded`), approved_by, posts_created | *Built 2026-12-30.* | CAL-010 |
| `OutreachDraft` | organization, lead, text, evidence and its date, provider, edited_at, approved_by, approved_at | One not approved per lead. Deleted when the lead is anonymized. *Built 2026-12-30.* | [CRM-020](../modules/crm-prospecting.md) |
| `AiCall` | organization, task, provider, units, cost, worked, who and when | Never the text. Not copied with a client. *Built 2026-12-30.* | AI-003 |
| `Email` | organization, recipient, kind, address, subject, language, text, HTML, secret kind, status, date | Never a personal link. Platform administrator only. Not copied with a client. *Built 2026-12-30.* | NTF-017, NTF-018 |
| `EmailAttempt` | company (empty when the email has none), email, date, worked, error, who asked | Only added. *Built 2026-12-30.* | NTF-019 |
| `EmailOpen` | company, email, date, IP address, device, headers | At most 200 per email. *Built 2026-12-30.* | NTF-021, NTF-022 |
| `DocumentTemplate` (`document_templates`) | organization, kind (`proposal`, `contract`), name, sections, reviewed_by, reviewed_on, deleted_at | Not copied with a client. *Built 2026-12-30.* | ONB-021 |
| `ProposalDocument` (`proposal_documents`) | organization, proposal, kind, number, sections, created_by, sent_on, sent_by, in_portal, accepted, answered_on, answered_by, signed_url, recorded_by | One row per version; frozen once sent. *Built 2026-12-30.* | ONB-021 |
| `AgencyInvoice` (`agency_invoices`) | organization, client, number, issued_on, amount, currency, url, canceled_at | `FinanceEntry.invoice` points to it. The number is unique among the ones not canceled. *Built 2026-12-30.* | [FIN-031](../modules/agency-finance.md) |
| `TimeEntry` (`time_entries`) | organization, client, membership, day, minutes, note, deleted_at | *Built 2026-12-30.* | FIN-032 |
| `PersonRate` (`person_rates`) | organization, membership, starts_on, amount, currency | Not copied with a client. *Built 2026-12-30.* | FIN-033 |
| `ClientScope` (`client_scopes`) | organization, client, minimum_margin, monthly_hours, revisions_per_post | All optional. *Built 2026-12-30.* | FIN-034 |
| `BrandXray` (`brand_xrays`) | client, diagnosis, persona, competition, objective, tone_of_voice | One per client; replaces the briefing (D-78). Edits audited (G-27). | [CLI](../modules/clients-briefing.md), D-78, G-27 |
| `XrayActionItem` (`clients_xrayactionitem`) | organization, xray, text (200), status (`todo`, `in_progress`, `done`), position | The action plan of the brand X-ray (CLI-021). Every change audited (CLI-024). Done 2026-12-16. |  |
| `XrayActionItem` (`xray_action_items`) | xray, text, status (`todo`, `in_progress`, `done`), position | | D-78 |
| `Boost` (`boosts`) | organization, client, date, theme, content_link, audience, metric (`followers`, `messages`, `clicks`), budget, budget_currency, duration_days, before, after, spent, spent_currency (D-130, UXC-57; built 2026-12-23, migration `boosts.0002_boost_currency`), status (`analysis`, `active`, `finished`), phase (`validation`, `analysis`, `movement`, or empty), result (`scale`, `post_swap`, or empty) | `new_results` and `cost_per_result` are computed, not stored (DAT-019). | [BST](../modules/paid-boosts.md), D-79, D-83 |

### Changed entities

| Entity | Change | Source |
| --- | --- | --- |
| `ContentItem` (`content_items`) | Adds `networks` (a set of `instagram`, `facebook`, `tiktok`, `youtube`, `linkedin`, `whatsapp`, `telegram`, `twitter` (D-135, built 2026-12-23), at least one; replaces the single `channel`), `format` (`static`, `carousel`, `reels`, `trial_reels`, `shorts`, `lofi`, `story`, `script`, `article`; replaces today's formats, mapping in G-06), `card_text`, `art_reference`, `assignees` (one or more users; replaces the single `owner`), `column` (`BoardColumn` or null = Unset). The planned date becomes required. Built 2026-12-17 (DLV-032): table `content_networks` (`ContentNetwork`, one row per network, unique per piece) and the `assignees` many-to-many; `channel` and `owner` are removed by migration `0010_post_networks_assignees`, which copies them over; card text and art reference are on the piece. | Added 2026-12-23 (D-137): soft delete with `deleted_at` (DAT-007), migration `production.0017_content_soft_delete`; a deleted post is hidden everywhere and its open tasks are canceled. Added 2026-12-28 (answer 13A): `deleted_by` (who deleted it), migration `production.0018_contentitem_deleted_by`; restore clears both (PRO-058). | D-56 to D-59, G-06, D-137 |
| `Approval` (`approvals`) | Adds `method` (`portal`, `link`, `manual`), `recorded_by` (the team member, for `manual`), `reason` (for `manual`), `typed_name`, `ip_address`, `user_agent`, `approval_link`. Built 2026-12-17 (DLV-034): `method` and `recorded_by` (migration `0012_board_moves`); the reason is the approval's comment. Built 2026-12-18 (DLV-043; migration `production/0014`): the evidence of a link decision (typed name, IP, device and browser, link), kept on the row (G-78). | D-55, D-61, G-03, G-08 |
| `Client` (`clients`) | Approval section (DLV-022): `approval_without_login`, `link_expires`, `link_valid_days` (default 30, 1 to 365). General: logo (link), contact person, company name, legal name, CNPJ, niche, phone, email, address, postal code (renamed from CEP, D-144; migration `clients.0010`). Administrative: plan, monthly fee, fee currency (D-197), start date, contract period (months), due day, contract (link or text), notes, active. Approval settings: `approval_required` (today `client_approval_required`), `approval_without_login`, `approval_rule` (today `approval_mode`), `approval_minimum`, `link_expires`, `link_valid_days` (default 30, 1 to 365). | D-61, D-62, D-67, G-09, G-15 |
| `Task` (`tasks`) | Adds `tag` (`planning`, `art`, `capture`, `editing`, `approval`, `scheduling`; empty for tasks moved from before) and `notes`. This is the team agenda ("Pauta"). Added 2026-12-23 (DLV-220, D-134): `deadline` (optional, not before `due_date`, which is the expected date), `boost` (optional link to a boost of the same client) and `xray_item` (optional link to an X-ray action of the same client). | [CAL](../modules/calendar-seasonal.md), D-72, G-20 | *Built 2026-12-21 (DLV-050, migration `tasks/0002_agenda_tag_notes`).* Added 2026-12-23 (D-137): `canceled_at`, `cancel_reason` (for example `post_deleted`), `cancel_details` (the facts known at deletion); migration `tasks/0004_task_canceled`. A canceled task cannot be marked done. Added 2026-12-28 (answer 13A, D-137): soft delete with `deleted_at` and `deleted_by` (CAL-037), migration `tasks/0007_task_deleted_at_task_deleted_by`. Tasks are hidden from every list when deleted; restore clears both. Migration `tasks/0008_lead_next_action_tasks` makes a task from each lead's next action (CRM-018; data migration, no reverse).
| `Lead` (`leads`) | Adds `decline_reason` (CRM-010, cleared on anonymize), `lookup_date`, `fit` (`low`, `medium`, `high`; required on the form), `owner` (a membership that can see the CRM; required on the form, nullable for older leads), `rationale` (optional; cleared on anonymize). Stage values become `to_contact`, `cold`, `warm`, `hot`, `closed`, `declined` (mapping from today's values in G-22). Every move goes to a lead move log (`lead_moves`: lead, from_stage, to_stage, actor, at; append only, like DAT-015). Table name PROPOSAL; the brief named no entity for it. *Built 2026-12-21 (DLV-060): `apps/crm/models.py` (`Lead.opted_out_at`, `LeadMove` as the table `crm_leadmove`), migration `crm/0003_lead_six_stages` with the stage mapping. The table name `lead_moves` is not used yet. Built 2026-12-21 (DLV-061): `Lead.client` link (set on conversion, CRM-008), migration `crm/0004_lead_client`.* | [CRM](../modules/crm-prospecting.md), D-74, G-22 |
| `Membership` (`memberships`) | Profile fields: `job_title`, `birthday_day`, `birthday_month` (no year), `phone`, `responsibilities` (team only), `notes`. Client people with a login get the same fields except `responsibilities`. | [AUTH](../modules/auth-organization.md), D-76, G-24 |
| `User` (`users`) | `timezone` (optional IANA name; empty = use the organization's). On the person's account, not per company, because one person may belong to several companies. | [AUTH-045](../modules/auth-organization.md), D-89, G-40 |

Settings by environment variable, not tables: `SUPPORT_WHATSAPP_NUMBER` (D-66, G-14) and `REALTIME_POLL_SECONDS` (default 5; 0 = try a websocket; D-64, G-12).

Every new table MUST be listed in `apps/transfer/registry.py`: copied with the client, matched, or not copied ([DTR-003](../modules/data-transfer.md)).

## Mandatory rules

- **DAT-001** Every business table has `organization_id`; every query filters on it.
- **DAT-002** Authorization by organization, user and client; RLS tested where applicable.
- **DAT-003** Private storage; versions; audit; no secrets in the browser. *Not checked by a test: there is no file storage (D-106); versions, audit and secrets have their own rules (DAT-005, DAT-006, SEC-005).*
- **DAT-004** Researched records store `source` and `observed_at`; metrics store source, window and availability.
- **DAT-005** Versioned records (strategy, content, identity) are append-only per version.
- **DAT-006** Relevant events record actor, timestamps, version, rationale and external ID.
- **DAT-007** Soft delete always: no business record is ever removed from the database (decided 2026-11-16, D-17). Deleted rows are hidden from every screen and kept for audit.
- **DAT-012** A campaign belongs to one client. A piece may reference one campaign of its own client; the service rejects any other (decided 2026-11-16, CAL-001). Campaigns are soft deleted like every other record. *Extended 2026-12-29 (D-169, migration `clients/0012`): a campaign also has `objective`, `brief` (the agenda), `audience` and `reference_url` (PROPOSAL), and `deleted_by`. Its moment is worked out from the dates, not stored. `CampaignMessage` holds the team chat: organization, campaign, author, body, created, edited and deleted times.*
- **DAT-011** Personal data is anonymized, not deleted (decided 2026-11-16, D-17): on a person's request or when a contract ends, names, emails and contact fields are replaced by an anonymous marker; the record and its links stay. Anonymization is audited. Applies to team members and client-role contacts ([AUTH-024](../modules/auth-organization.md)) and to leads (name, contact, notes, next action), by a CRM user. *Completed 2026-12-29: anonymizing a person also clears their phone, birthday, job title, responsibilities, notes and time zone, as docs/data-types.md says; before, only the name and the email went. Anonymizing a lead also clears the title and notes of its tasks (CRM-018) and takes the name out of its proposals' titles. Claude's call (D-174): an account that is still active in another company is not anonymized; the owner is told to contact support.*
- **DAT-020** `clients` holds the contact email (`email`, optional, lower case, PII: anonymized with the client's contact fields per DAT-011), the approval rule (`approval_mode`: `any`, `all` or `minimum`, default `any`) and the number (`approval_minimum`, 1 to the number of people with access, default 1; used only in `minimum` mode; checked by the service, not the database; changed 2026-12-10, the 0 value no longer means not required, the checkbox does that). Migrations `clients.0004` and `clients.0005`. The people who approve are not a column: they are the client-role memberships with access (`client_accesses`). *Built 2026-12-09; pending Beatriz's confirmation (D-48).*
- **DAT-021** `content_items` and `content_versions` have `network_formats` (JSON): each network of the post with its list of formats, in the order of the catalogue. `format` keeps the first one. (D-170, PRO-047; migration `production/0019`. Rows from before it are empty and read as their one `format` on every network.)
- **DAT-022** `client_network_handles` accepts several accounts per client and network, unique by client, network and handle. `content_items` and `content_versions` have `network_accounts` (JSON): each network with the ids of its accounts. A version also keeps their handles of that day (`account_handles`), so renaming an account changes the post but not what the client approved. (D-186, PRO-061; migrations `clients/0013`, `production/0021`, `production/0022`. Older rows are empty and read as no account chosen.)
- **DAT-023** `content_items` has `published_links` (JSON): the link of each account, by account id. `published_url` keeps the first. (D-193, PRO-062; migration `production/0023`. Older rows are empty and show `published_url`.)
  Leads store the time of anonymization in `leads.anonymized_at` (migration crm 0002), not a marker name; see [CRM-013](../modules/crm-prospecting.md). Implemented 2026-12-09.
- **DAT-010** Every record has a GUID (UUID) as its primary key, including people (users). Numbers are never used as record identifiers, so URLs and events cannot reveal how many records exist. Documentation codes (requirement IDs such as `CRM-001`, decision IDs `PD-NN`, debt IDs `TD-NN`) are names for people to read, not record keys. Evidence: `apps/core/tests/test_identifiers.py`.
- **DAT-008** Timestamps stored in UTC; display in the organization's timezone. PROPOSAL. *Changed 2026-12-15 by D-89: date and time values are shown in the viewer's time zone (the user's own when set, otherwise the organization's); date-only business rules use the organization's zone ([AUTH-045 to AUTH-047](../modules/auth-organization.md), G-40).*
- **DAT-009** Money stored as integer cents (or exact decimal) with currency. PROPOSAL. *2026-12-29 (D-195): `Proposal` has `currency` too (reais by default).*
- **DAT-013** Every table added on 2026-12-15 MUST carry `organization_id`, child rows included (moves, views, link accesses, chat messages, checklist steps, X-ray items). The service MUST check that it matches the parent's organization (DAT-001; D-52).
- **DAT-014** Removing a board column MUST archive it (`archived_at`), never delete it. Its cards get `column = null` and show in the "Unset" column; the move log keeps the old column (D-54, G-02).
- **DAT-015** `content_moves`, `approvals`, `approval_views` and `approval_link_accesses` MUST be append only: rows are never edited or removed (D-55, D-61, D-62).
- **DAT-016** A client MUST have at most one active approval link (not revoked and not expired). Regenerating MUST set `revoked_at` and `revoked_by` on the old link in the same transaction (G-09).
- **DAT-017** The approval link token MUST be stored only as a hash; the plain token never goes to logs or audit events (D-62, SEC). How the team copies the link later is an open point (see Open decisions).
- **DAT-018** The personal data added on 2026-12-15 (`ip_address`, `user_agent`, `typed_name`, `link_name`, `phone`, birthday day and month) MUST follow DAT-011 anonymization and be listed in `docs/data-types.md` (G-28, D-45).
- **DAT-019** Derived values MUST be computed, not stored: overdue finance entries (G-17), carried-over opening balances (G-19), checklist progress (D-75), boost `new_results` = after − before and `cost_per_result` = spent ÷ new_results, which is `N/D` when new_results ≤ 0 (G-25).

## Main relationships

```text
Organization
  ├── Memberships → Users / Roles (profile fields, 2026-12-15)
  ├── BoardColumns
  ├── Clients
  │     ├── SocialAccounts → MetricSnapshots
  │     ├── ClientNetworkHandles
  │     ├── BrandXray → XrayActionItems
  │     ├── BrandDNA → Strategies → Versions
  │     ├── Competitors / ResearchSources
  │     ├── ApprovalLinks → ApprovalLinkAccesses
  │     ├── ChatMessages (general chat: content_item null)
  │     ├── Checklists → ChecklistSteps
  │     ├── Boosts
  │     ├── Campaigns → CalendarEntries → ContentItems → BoardColumn (or Unset)
  │     │                                  ├── Assets / Versions
  │     │                                  ├── Approvals / ApprovalViews
  │     │                                  ├── ContentMoves
  │     │                                  ├── ChatMessages (post chat)
  │     │                                  └── Tasks / Comments (internal notes)
  │     └── Contracts / Costs / TimeEntries
  ├── FinanceCategories / FinanceEntries ← RecurringSeries / MonthOpeningBalances
  ├── Tasks (team agenda, with or without a client)
  ├── Leads → Interactions → Deals → Proposals
  └── Automations → Executions → Notifications
```

## Open decisions

- D-11 Single `invoices` table or split by context (recommendation: split).
- Detailed fields and indexes: to be defined in the ER model and migrations ([deliverables](../planning/engineering-deliverables.md)).
- SocialMind simplification decided 2026-12-15: D-54 to D-63, D-67 to D-80; G-02, G-03, G-06, G-08, G-09, G-11, G-12, G-14 to G-20, G-22 to G-28 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- Link token storage decided 2026-12-15 by Claude's call G-29: a hash for lookup plus the token encrypted at rest, so the team can copy the active link again ([SEC-018](security-privacy.md)).
- Housekeeping (resolved 2026-12-16): DAT-012 was defined twice (campaign rule, and client approval fields). The client row keeps its meaning and becomes DAT-020; DAT-012 stays the campaign rule. IDs are never reused.
