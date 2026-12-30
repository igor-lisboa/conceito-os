---
id: bst
status: partially-implemented
phase: MVP
version: 1.5
updated: 2026-12-30
---

# Paid boosts

## Goal

A simple manual ledger of the paid boosts ("Impulsionamentos") the agency runs for its clients, with the new results and the cost per result worked out from what the team types. Decided by D-79 (answer 28A by Igor Lisboa, 2026-12-15; reopens and supersedes D-39); gaps filled by G-25 (Claude's call). Pending Beatriz's confirmation.

## Actors and permissions

The owner, and account managers for the clients they can see, view and edit the ledger (G-25). Creatives, freelancers, client people and approval-link visitors have no access. See the [roles matrix](../product/01-roles-permissions.md). The client wall applies ([SEC-017](../technical/security-privacy.md)).

## Requirements

- **BST-001** *Built 2026-12-22 (DLV-076): `/boosts/` in `apps/boosts`.* The system MUST offer one ledger page of paid boosts, typed by hand. Nothing is read from, sent to or bought on an ad platform (D-79).
- **BST-002** A boost has: date, client, theme, content link, audience, metric, budget, duration in days, before, after, total spent, status, phase and result (D-79). Date, client and metric are required; the rest may be filled in later (PROPOSAL). The client is required even though SocialMind allows "Sem cliente", because access depends on the client (G-37).
- **BST-003** Budget and total spent are amounts, typed and shown in pt-BR format (R$ 1.234,56) and stored as in [FIN-009](agency-finance.md). *Changed 2026-12-23 by D-130 (UXC-57): each amount keeps its own currency (`budget_currency`, `spent_currency`, reais by default). There is no conversion. The eight currencies are a PROPOSAL in `apps/core/currency.py`, for Igor to confirm. Built for boosts 2026-12-23; the finance module is not yet (TD-53).* Before, after and duration are whole numbers, zero or more.
- **BST-004** *Built 2026-12-22 (DLV-076): `apps/boosts/metrics.py`.* New results MUST be computed as after − before. When before or after is empty, new results show **N/D**.
- **BST-005** *Built 2026-12-22 (DLV-076).* Cost per result MUST be computed as total spent ÷ new results. It shows **N/D** when new results is N/D or not above zero, or when total spent is empty (G-25). It is never stored as typed.
- **BST-006** The ledger MUST filter by month and by client (D-79). PROPOSAL: the month filter uses the boost's date, and defaults to the current month.
- **BST-007** *Built 2026-12-22 (DLV-076): totals row with the left-out counts per column.* *Changed 2026-12-23 by D-130: budget and total spent are sums per currency, one line each, never added across currencies; the cost per result is per spent currency.* A totals row MUST sum, for the rows shown by the filters: budget, total spent and new results. Rows with N/D are left out of the sum they lack, and the row says how many were left out. PROPOSAL: the total cost per result is total spent ÷ total new results, using only rows where both are known; N/D when that is not above zero. *Changed 2026-12-30: when no boost of the page has results, the total is N/D, never 0; the column no longer says R$, because each boost has its currency.*
- **BST-008** Metric, status, phase and result use fixed option lists (D-83, Beatriz's lists from the SocialMind screenshots, 2026-12-15). Labels are in English in the code and translated to pt-BR (the pt-BR words are the source):
  - Metric (required): Followers (Seguidores), Messages (Mensagens), Clicks (Cliques).
  - Status (required; a new boost starts in Analysis): Analysis (Análise), Active (Ativo), Finished (Finalizado).
  - Phase (optional, empty shows "—"): Validation (Validação), Analysis (Análise), Movement (Movimento).
  - Result (optional, empty shows "—"): Scale (Escala), Post swap (Troca de post).
- **BST-009** *Built 2026-12-22 (DLV-076): `MANAGE_BOOSTS` (owner and account manager) in `apps/accounts/permissions.py`; visibility by `visible_clients`.* Only the owner and the client's account managers MAY view, create, edit or delete a boost; the backend MUST enforce it, and another client's boost is answered as not found (G-25, SEC-017).
- **BST-010** *Built 2026-12-22 (DLV-076): audit events `boosts.created`, `boosts.updated` (changed field names only), `boosts.deleted`; soft delete (DAT-007); confirmation on delete.* Creating, editing and deleting a boost MUST be audited. Deleting asks for confirmation. PROPOSAL.
- **BST-011** The content link is stored as a link only, never as a file. It opens in a new tab.
- **BST-012** *Built 2026-12-22 (DLV-076): empty, success, recoverable error and forbidden states; the loading state is the normal page load, as elsewhere.* The ledger has empty ("No boosts this month", with "New boost"), loading, success, recoverable-error (a failed save keeps what was typed) and forbidden states.

## Main flow

1. The team member opens Boosts; the current month is shown.
2. "New boost" opens the form; the person fills the fields they know and saves.
3. When the boost ends, they type the after value and the total spent; new results and cost per result appear.
4. The filters narrow the table; the totals row follows the filters.

## States and events

The status list is a label typed by the team, not a state machine. Nothing in [states-events](../technical/states-events.md) changes.

## Data

`Boost` (organization, client, date, theme, content_link, audience, metric, budget, duration_days, before, after, spent, status, phase, result). New results and cost per result are computed, not stored. See [data model](../technical/data-model.md).

## Screens

The Boosts page in the sidebar (G-01). PROPOSAL route: `/boosts/`. See [screens](../ux/screens.md).

## Exceptions and errors

- A save fails: the form keeps what was typed and shows the error.
- After is lower than before: new results are negative and cost per result shows N/D (BST-005).
- A client is set inactive: its boosts stay and remain visible.

## Acceptance criteria

- [x] New results = after − before; cost per result = spent ÷ new results; N/D when new results is empty or not above zero (BST-004, BST-005). *Built 2026-12-22 (DLV-076): `apps/boosts/tests/test_boosts.py`.*
- [x] The totals row matches the filtered rows and says how many rows lacked a value (BST-007). *Built 2026-12-22 (DLV-076): `MetricTests`.*
- [x] An account manager only sees boosts of clients they can see; another client's boost is not found (BST-009). *Built 2026-12-22 (DLV-076): `VisibilityTests`, `ViewTests`.*
- [x] A creative, freelancer or client person gets the forbidden state (BST-009). *Built 2026-12-22 (DLV-076): `CreateAndValidateTests`, `ViewTests`.*
- [ ] Every screen state is covered (BST-012). *Partly: empty, success, error and forbidden are tested; the loading state is not checked in a browser.*

## Out of scope

- Connecting to ad platforms, buying boosts or reading their metrics.
- The feed simulator (stays out, D-39).

## Open decisions

- SocialMind simplification decided 2026-12-15: D-79, with Claude's call G-25 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- ~~Beatriz to supply the status, phase and result lists (BST-008).~~ Decided 2026-12-15 by D-83; client kept required by G-37.

## Evidence

- Paid boosts ledger (DLV-076): `apps/boosts/tests/test_boosts.py` (24 tests). Code: `apps/boosts/models.py` (`Boost`, the fixed lists), `apps/boosts/metrics.py` (N/D, cost per result, totals), `apps/boosts/services.py` (visibility, create, edit, delete, audit), `apps/boosts/forms.py`, `apps/boosts/views.py`, `apps/boosts/urls.py`, migration `boosts/0001_boosts`, templates `web/templates/boosts/`.
- Permission: `MANAGE_BOOSTS` for the owner and the account manager (`apps/accounts/permissions.py`); sidebar item shown to those only (`apps/core/navigation.py`, NAV-021).
- Not checked in a browser at phone width. Not built: nothing in BST-001 to BST-012 is missing.
