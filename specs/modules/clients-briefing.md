---
id: cli
status: partially-implemented
phase: MVP
version: 1.27
updated: 2026-12-30
---

# Clients, brands and briefing

## Goal

A structured record and history for each client (brand), isolated per organization and per client.

Since 2026-12-15 (SocialMind simplification, [plan](../planning/simplification-socialmind.md)) the client list and record follow SocialMind's simple approach (D-67), and the briefing becomes the **Brand X-ray** page (D-78). The X-ray rules live here (CLI-020 to CLI-024) because the X-ray replaces the briefing; the full strategy ([STR](diagnosis-strategy.md)) and identity ([BRD](brand-identity.md)) modules build on it in a later phase. All of this is pending Beatriz's confirmation.

## Requirements

- **CLI-001** Create a client with brand, plan, channels, status and owners. Changed 2026-12-15 by D-67: the fields are those of the three tabs (CLI-014 to CLI-018); channels are the social networks tab (CLI-016) and the plan sits on the Administrative tab (CLI-017).
- **CLI-002** Client page with tabs: Summary, Briefing, Identity, Strategy, Content, Metrics, Files (plus Approvals on mobile). Superseded 2026-12-15 by D-67 and D-78: the client record has three tabs (CLI-014), and the briefing becomes the Brand X-ray page (CLI-020). Identity and Strategy stay in their later phases ([BRD](brand-identity.md), [STR](diagnosis-strategy.md)).
- **CLI-003** Briefing organized in sections, with save draft, attachments, versions, missing-data indicators and correction requests. Superseded 2026-12-15 by D-78: the briefing becomes the Brand X-ray (CLI-020 to CLI-024). The simple briefing form (objective, audience, tone, competitors, notes) is built; to change per D-78.
- **CLI-004** Invite authorized users (team, freelancer, end client) with scope and expiry ([AUTH-011](auth-organization.md)).
- **CLI-005** Archive a client with explicit confirmation; never delete silently. *The confirmation was missing until 2026-12-29: turning Active off now asks first.*
- **CLI-006** Creating a client creates an isolated space and an initial checklist (UC-01). Changed 2026-12-15 by D-75 (G-23 Claude's call): the initial checklist is the client's onboarding checklist, started automatically; its rules are in [ONB](proposals-contracts-onboarding.md).
- **CLI-007** File library per brand with search and permissions; private upload and short-lived URLs.
- **CLI-008** Change history of the client record (audit).
- **CLI-009** List with one search box and status filter chips; search and filter are kept in the URL. The search matches the client name, the contact person and the niche. The chips are All, Active and Inactive. Changed 2026-12-15 by D-67 (answer 16A, Igor Lisboa).
- **CLI-010** Per-client setting **"client approval required"** (default: on), used by the content state machine ([EVT](../technical/states-events.md)). PROPOSAL, D-21. Since 2026-12-09 it is edited on the client's edit page (`/clients/:id/edit/`) and can be turned off as well as on, by the people who can create clients. The approval rule (PRO-022, D-48) is also set there: any one person (default), every person with access, or a set number. The rule fields show only while the checkbox is on, and the number field shows only in the set-number mode. In the set-number mode the number runs from 1 up to the number of people with access to the client right now; 0, a negative number or one above that is refused, and a new client with nobody yet must add people first. The number is no longer a way to switch approval off: the checkbox does that. Changed 2026-12-10 (Igor Lisboa; this replaces the 0 rule, which was D-48 item 5). Implemented 2026-12-09, changed 2026-12-10; pending Beatriz's confirmation of the rule. Changed 2026-12-15 by D-67 (G-15 Claude's call): the setting and rule move to the Administrative tab, which only the owner may see and edit (CLI-017); built; to change per D-67.
- **CLI-011** A client's name is unique within its organization. Name, contact email and approval changes are audited with before and after values (CLI-008). Implemented 2026-12-09.
- **CLI-012** Each client has a contact email (optional, stored in lower case: the brand's own address). The people who approve its content are the end-client people with access to it (members with the client role and a client access row; removed people do not count). They are listed on the client page, and added through the team invitation. Implemented 2026-12-09; pending Beatriz's confirmation (D-48).
- **CLI-013** The client list shows three counters (total, active, inactive) and one card per client. A card shows the logo, the contact person, the status, the niche and the client's enabled networks as text chips until the designer draws the icons (D-103, answer 9A, Igor Lisboa, 2026-12-16; built 2026-12-21, DLV-020). Counters and cards only count clients the person can see (SEC-017). (D-67, answer 16A, Igor Lisboa, 2026-12-15; pending Beatriz's confirmation.)
- **CLI-014** The client record has three tabs: General, Social networks and Administrative. Each tab is saved on its own; a failed save keeps what was typed. (D-67.)
- **CLI-015** The General tab holds the client name (CLI-011), logo (a link), contact person, company name, legal name, CNPJ, niche, phone, email (CLI-012), address and postal code. Only the name is required (PROPOSAL). (D-67; G-15 Claude's call.) *Changed 2026-12-23 by D-144: the Brazilian CEP is one kind of postal code, so the field is the generic postal code (free text, up to 20 characters, no Brazil mask). Confirmed by Igor 2026-12-23 (answer 5A, D-151). Renamed in the data (migration `clients.0010`).* *Changed 2026-12-28 (Igor): the General tab has a company country (`Client.country`, two letters, empty means Brazil, migration `clients.0011`). The company document is the CNPJ mask only when the country is Brazil; for any other country it is free text.*
- **CLI-016** The Social networks tab has one group per network of posts (PRO-046), with rows to add and remove accounts, each with its @handle. The tab MUST NOT ask for or store any password ([SEC-014](../technical/security-privacy.md), D-80). (D-67; G-15.) *Changed 2026-12-29 (D-186): the eight networks of posts (PRO-046) are offered, and each one holds several accounts (CLI-027).*
- **CLI-017** The Administrative tab holds plan, monthly fee, start date, contract period (months), due day, contract (a link or free text), notes, and the active/inactive switch. Inactive means archived ([CLI-005](#requirements); G-31 Claude's call): switching a client to inactive archives it, switching it back restores it, and the "Inactive" chip of the list shows archived clients. Only the owner sees and edits this tab; the backend refuses everyone else (D-38). (D-67; G-15.)
- **CLI-018** The approval settings (CLI-010) sit in their own "Approval" section of the client record, not in the owner-only Administrative tab (built 2026-12-16 as a section on the General tab page, saved with it; a call, not a separate tab, because CLI-014 keeps three tabs); the owner and the client's account managers edit them, as today (G-30 Claude's call). They also hold "Allow approval without login" and "Approval link expires" with a number of days (default 30, from 1 to 365). While "without login" is ticked, the approval rule is fixed at one approval. The link and how a no-login approval works are owned by the [client portal](client-portal.md). (D-61, D-62; G-09.)
- **CLI-019** Saving a monthly fee, start date and due day creates the client's recurring monthly income in Finance, and each generated entry stays editable on its own. How entries are generated, changed and removed is owned by [agency finance](agency-finance.md). (D-67; G-16 Claude's call.) *Built 2026-12-22 (DLV-073): saved from the Administrative tab; tests in `apps/finance/tests/test_client_fee.py`.*
- **CLI-028** The monthly fee has its own currency, chosen on the Administrative tab from the company's currencies (Organization settings). A new fee starts in the first one; a currency the fee already has stays in the list. Nothing is converted (D-130). Changing it needs the month it applies from, like a change of the amount (FIN-017). *Built 2026-12-29 (D-197, Igor): `Client.fee_currency`, migration `clients/0014_fee_currency`; existing fees are in reais. Evidence: `FeeCurrencyTests` in `apps/finance/tests/test_client_fee.py`.*
- **CLI-020** Each client has one Brand X-ray page with five free-text cards: Diagnosis, Persona, Competition analysis, Objective and Tone of voice. The page opens from the client record only (a Brand X-ray button on the client page), not from the sidebar, and has no client selector. Without a client it goes to the client list. (D-78, answer 27A, Igor Lisboa, 2026-12-15; G-01; pending Beatriz's confirmation.) *Changed 2026-12-28 at Igor's request, pending Beatriz's confirmation; who may open the page is unchanged.*
- **CLI-021** The X-ray has an action plan: a list of items, each with a text and a status. One click moves an item To do → In progress → Done → To do. Done items are shown struck through. Items are added and deleted inline. (D-78.)
- **CLI-022** The existing briefing is carried into the X-ray: objective → Objective, audience → Persona, competitors → Competition analysis, tone of voice → Tone of voice, notes → Diagnosis. No text is lost. (G-27 Claude's call.)
- **CLI-023** Team members who can see the client see the X-ray; editing it needs the same permission as editing the briefing today. Client people do not see it, and the no-login approval link does not show it. (G-27; G-10.)
- **CLI-024** Every change to the X-ray and its action plan is audited (CLI-008). (G-27.)
- **CLI-025** Campaigns are managed inside the client, at `/clients/:id/campaigns/`: name, start and end, objective and agenda. The page separates Running, Upcoming, Past and Deleted, worked out from the dates in the agency's time zone. A past or deleted campaign MUST NOT be offered in a form or filter; a post that already has it keeps it. (D-169, Igor 2026-12-29.) PROPOSAL: the audience and reference-link fields. Claude's calls: an upcoming campaign can be chosen; people who create content add, edit and delete campaigns; owners and account managers restore them. *Built 2026-12-29: `apps/clients/campaigns.py`, `campaign_views.py`, migration `clients/0012_campaign_details_and_chat`.*
- **CLI-026** Each campaign has a chat for the team only. It MUST NOT reach the portal or the approval link. Its messages follow the edit and delete rules of [POR-024](client-portal.md). It sends no notification (Claude's call). (D-169.) *Built 2026-12-29.*
- **CLI-027** A client MAY have several accounts on the same network. The form adds and removes accounts under each network; the same handle cannot be repeated on one network. Removing an account keeps its name on the posts made for it. No password is asked for or stored (SEC-014). The client's page lists the accounts for owners, managers and creatives. (D-186, Igor 2026-12-29.) *Built 2026-12-29: `apps/clients/tests/test_client_record_tabs.py`, `apps/production/tests/test_network_accounts.py`.*

## Data

`clients`, `social_accounts`, `assets`, `brand_dna`, `memberships`.

Added 2026-12-15 (D-67, D-78; entities owned by the [data model](../technical/data-model.md)): the new client fields of G-15 and its approval settings (`approval_without_login`, `link_expires`, `link_valid_days`); `ClientNetworkHandle(client, network, handle)`; `BrandXray(client, diagnosis, persona, competition, objective, tone_of_voice)`; `XrayActionItem(xray, text, status[todo|in_progress|done], position)`. The fee feeds `RecurringSeries` with source `client_fee` ([FIN](agency-finance.md)).

## Screens

`/clients`, `/clients/:id/summary`, `/clients/:id/briefing`, `/library`.

Since 2026-12-15: `/clients` (counters, search, chips, cards; CLI-009, CLI-013), the client record with three tabs (CLI-014), and the Brand X-ray page (CLI-020), which replaces `/clients/:id/briefing`. Routes and states (empty, loading, success, recoverable error, forbidden) are listed in [screens](../ux/screens.md).

## Exceptions

Duplicate client name; briefing with missing required sections (show gaps, allow draft); upload failure (keep the rest of the form). Since 2026-12-15: a non-owner opening the Administrative tab gets forbidden; a failed tab save keeps the typed values; the X-ray with no client chosen shows its empty state; a failed fee-to-finance step is shown, never hidden, and the client record stays saved.

## Acceptance criteria

- [x] Briefing creates a structured record with files and history. *Evidence 2026-12-30: ONB-020, `apps/onboarding/tests/test_client_briefing.py`; files are links (D-106).*
- [x] A user only lists clients they are assigned to. *Evidence 2026-12-29: `test_scope.py`, `test_client_list.py`.*
- [ ] A private file cannot be opened without a valid signed URL.
- [x] Archiving asks for confirmation and keeps all data. *Evidence 2026-12-29: `test_client_record_tabs.py`; the question was checked in a browser (a "no" sends nothing).*
- [x] The client list counters and cards only include clients the person can see (CLI-013). *Evidence 2026-12-29: `test_client_list.py` (`ClientWallOnListTests`).*
- [x] Only the owner can open or save the Administrative tab, checked on the backend (CLI-017).
- [x] No field on the client record asks for a password (CLI-016).
- [x] The existing briefing text appears in the matching X-ray cards (CLI-022). *Evidence 2026-12-29: `test_brand_xray.py` (`BriefingCarriedOverTests`).*
- [x] An action plan item cycles To do → In progress → Done → To do with one click (CLI-021). *Evidence 2026-12-29: `test_brand_xray.py` (`ActionPlanTests`).*

## Open decisions

- SocialMind simplification decided 2026-12-15: D-67 client record, D-78 brand X-ray and briefing; G-15, G-16, G-27 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- D-21 Client approval required: per client, per content type, or both.
- Interim (DLV-021, 2026-12-16): the approval rule sits in the Approval section of the General tab, editable by the owner and account managers (DLV-022, built). CLI-010 text still says Administrative; CLI-018 governs.
- Call (DLV-023, 2026-12-16): the Brand X-ray page is `/clients/xray/?client=:id` with a selector, as CLI-020 describes, instead of `/clients/:id/xray` in SCR-049. The old briefing address redirects to it.
- Built (DLV-010, 2026-12-16): phone, CNPJ, CEP and monthly fee have input masks and examples (monthly fee shown as R$ 1.234,56; typed 1.500,00 or 1,500.00 both read as 1500.00). The masks only shape what is typed; CNPJ and CEP are still not checked as real numbers. Network chips on the client card are text, not icons, until icons are designed (DLV-020).

## Evidence

- Client form: with 'Allow approval without login' on, 'Who must approve' is hidden; 'Days the link is valid' shows only while 'Approval link expires' is on (UXC-06, UXC-07): script `web/static/js/app.js`; source check `apps/clients/tests/test_client_form_toggles.py`. Browser check still needed.
- X-ray task history and task links to an X-ray action or a boost of the same client (DLV-220, UXC-45): `apps/tasks/tests/test_task_dates_and_links.py`. Creating a task from an action item: `test_task_links_post_xray_boost.py` (`test_each_xray_action_offers_a_task_for_its_client`).
- Phone with a country selector (DLV-217, UXC-02): the number keeps the Brazilian mask only when the selector is Brazil (+55) and not when the number starts with "+"; `apps/core/tests/test_phone.py`, `apps/core/tests/test_input_masks.py`. *Changed 2026-12-28 (Igor): the phone mask follows the country selected (`web/static/js/input-masks.js`, `PHONE_PATTERNS` by calling code). The per-country shapes are confirmed by Igor 2026-12-28; they cover the countries in the list and fall back to plain text for the rest.*
- Fee to Finance (DLV-073, CLI-019): the fee, start date and due day create and change the recurring income entries; a change needs its month; inactive asks for the future entries (FIN-016 to FIN-018): `apps/finance/tests/test_client_fee.py`, `apps/finance/client_fee.py`, wired in `apps/clients/services.py` (`update_client_admin`) and `apps/clients/forms.py`.
- Client list (DLV-020, CLI-009, CLI-013): counters, search over name, contact and niche, All / Active / Inactive chips, cards with logo, contact, niche and the enabled networks as text chips (D-103; `apps/clients/tests/test_client_record_tabs.py`, `test_the_card_shows_enabled_networks_only`), client wall in the counters: `apps/clients/tests/test_client_list.py`. Network chips on the cards (enabled networks, text): `apps/clients/tests/test_client_record_tabs.py` (`ClientCardNetworksTests`). *Not yet: network icons (text chips are shown instead).*
- Approval section (DLV-022, CLI-018, D-61, D-62, built 2026-12-16): approval without login fixes the rule at one approval; the link expiry is on by default with 30 days, 1 to 365; tests: `apps/clients/tests/test_client_approval_section.py`.
- Brand X-ray (DLV-023, CLI-020 to CLI-024, D-78, G-27, built 2026-12-16): model `BrandXray` and `XrayActionItem`, migration 0009 copies every briefing field (`apps/clients/tests/test_brand_xray.py`). Team who see the client view it; editing needs the briefing permission; client people get 403; every change audited. The old briefing rows are kept, not deleted.
- Campaigns and their team chat (CLI-025, CLI-026, DAT-012, D-169): `apps/clients/tests/test_campaign_pages.py`, `test_campaigns.py`.
- Client record with three tabs (DLV-021, CLI-014 to CLI-017, built 2026-12-16): tab bar, each tab saved on its own, networks tab with one checkbox and handle per network (changed 2026-12-29 to several accounts, CLI-027) (`ClientNetworkHandle`, no password field), Administrative tab owner only with the active switch that archives and restores (nothing deleted), company data on General (CLI-015). Tests: `apps/clients/tests/test_client_record_tabs.py` (the record tests: networks rules, handle format, audit, owner-only admin on the backend, archive and restore, scope). Full suite passes on SQLite (see apps/clients/tests/), ruff clean, makemigrations clean. Not verified: PostgreSQL run, browser check of the tabs.

- General fields `contact_name`, `phone`, `niche`, `logo_url` (CLI-014 General tab fields): `apps/clients/tests/test_client_list.py` (`ClientGeneralFieldsTests`).
- Client scope and visibility: `apps/clients/tests/test_scope.py
- Services and audit: `apps/clients/tests/test_services.py
- Screens: `apps/clients/tests/test_views.py` (covers the old client page and briefing form, before D-67 and D-78)
- Edit client name and approval setting (CLI-010, CLI-011), and the New client button only for people who can create clients: `apps/clients/tests/test_client_edit.py`
- Contact email, approval rule choices, the 0-to-count limit, audit of rule changes, people who approve listed (CLI-010, CLI-012): `apps/clients/tests/test_client_contact_and_approval_rule.py`; the count of people who approve, removed people excluded: `apps/production/tests/adapters/test_django_repository.py`
