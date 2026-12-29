---
id: fin
status: draft
phase: MVP (entries, cash flow, annual view) / P2 (contracts, hours, margin) / P3 (Pulse)
version: 1.16
updated: 2026-12-29
---

# Agency finance

Context A: the agency's own money. Not to be confused with [SaaS billing](saas-billing.md) (context B). A social media client's late payment is not a SaaS subscriber's delinquency.

## Goal

Give the agency owner one simple page, in SocialMind's style, to record income and expenses, see the month's cash flow and follow the year (D-68 to D-71, answers 17A to 20A by Igor Lisboa, 2026-12-15; pending Beatriz's confirmation). Hours, margin and Pulse come later.

## Actors and permissions *Checked 2026-12-28 (D-38): the code already matches. `MANAGE_FINANCE` is held by the owner role only; the guard is `CapabilityRequiredMixin` on every finance view and `require_capability` in every finance service.*

Owner only (D-38; [PRM-015](../product/01-roles-permissions.md)). A platform administrator who opened the company acts at owner level ([AUTH-030](auth-organization.md)). Every other role, client people and approval-link visitors get the forbidden state. See the [roles matrix](../product/01-roles-permissions.md).

## Requirements

### MVP: entries, cash flow and annual view (D-68 to D-71)

- **FIN-010** Finance is one page with three tabs: **Entries**, **Cash flow** and **Annual view** (D-68). The page MUST be reachable only by the owner (FIN-007). The settings page (FIN-030) is owner only too.
- **FIN-011** An entry has: description, type (income or expense), category (of that type, FIN-018), amount, due date, status (pending or paid), client (optional, any client of the organization) and notes (optional). PROPOSAL: description, type, category, amount and due date are required; amount is above zero.
- **FIN-012** Status is set by hand to pending or paid, in the form or directly in the table row. Marking an entry paid records the paid date (PROPOSAL: today by default, editable). Setting it back to pending clears the paid date.
- **FIN-013** "Overdue" ("Atrasado") is computed, never set by hand: a pending entry whose due date is before today in the agency's timezone (G-17 Claude's call). It shows as a status badge and as a status filter.
- **FIN-014** *Built 2026-12-21 (DLV-072): monthly, quarterly and yearly; the window is the 12 months from the first due date, so monthly gives 12 entries, quarterly 4 and yearly 1 (Claude's call); a day past the month's end falls on the last day.* The entry form has "Repeats?". When ticked, it asks for the day of the month and the frequency, then creates the entries of the next 12 months, linked to one recurring series (D-68). PROPOSAL: frequency options monthly, quarterly and yearly; a day after the month's last day falls on the last day. *Changed 2026-12-28 (D-156, answers A, B and C; auto mode): the frequency chooses the day rule. A. A monthly, quarterly or yearly repeat keeps its day of the month (clamped, as above). B. A weekly repeat (new frequency) takes a day of the week (Monday to Sunday); the first entry is the first such day on or after the typed due date (Claude's call). C. A monthly repeat may take the n-th business day of the month (n from 1 to 23) of the business-day country of the organization (FIN-030, [calendar CAL-043](calendar-seasonal.md)); a month with fewer business days uses its last one (Claude's call). Quarterly and yearly repeats have no business-day rule. The window stays 12 months from the first due date (entries dated before the same day 12 months later), so a business-day monthly series can have 13 entries. Built 2026-12-28: `apps/finance/recurring.py`, `apps/finance/forms.py`, `apps/finance/tests/test_repeat_days.py` (15 tests).* *Changed 2026-12-29 (D-166, Igor): the form asks for either the day of the month or the business day, and shows only the field of the chosen rule; the server drops the others.*
- **FIN-015** *Built 2026-12-21 (DLV-072): the edit form has "This entry only" or "This entry and the future pending ones" (paid entries never change); "Stop repeating" deletes the future pending entries after the chosen one.* Every entry of a series can be edited or deleted on its own; the others do not change. PROPOSAL: "Stop repeating" deletes the series' future pending entries; paid entries are never deleted.
- **FIN-016** *Built 2026-12-22 (DLV-073): `apps/finance/client_fee.py`; a fee needs an amount, a start date and a due day.* A client's monthly fee, start date and due day (fields owned by [clients-briefing](clients-briefing.md), CLI-019) MUST create a monthly income entry in the category "Receita recorrente", linked to the client, and keep the entries 12 months ahead (D-67; G-16 Claude's call). PROPOSAL: entries are created from the current month, or the start month if later, and only for due dates on or after the start date. PROPOSAL: clearing the fee creates no new entries and leaves existing ones as they are. *Fixed 2026-12-29: each fee entry keeps the month it is for (`fee_month`). Before, moving an entry to another month, or deleting one, made the next save of the client create that month's fee again.*
- **FIN-017** *Built 2026-12-22 (DLV-073): the Administrative tab asks for the month "Fee changes from"; a change to the fee or the due day needs it and it cannot be in the past.* When the fee changes, the owner chooses the month from which the future pending entries take the new amount. Paid entries never change. PROPOSAL: a pending entry already edited by hand is left as it is, and the owner is told how many were left (G-16). *Hand-edit exception built 2026-12-29 (D-175): changing the amount, the currency or the due date marks the entry, and a later fee change leaves it as it is and says how many were left. A change of notes, description or status does not mark it. Entries edited before that date are not marked.*
- **FIN-018** *Built 2026-12-22 (DLV-073): setting a client inactive with future pending fee entries (due after today) is refused until the owner chooses "keep" or "remove".* When a client is set inactive, the owner is asked whether to remove the client's future pending fee entries. Paid entries are never deleted (G-16). Non-payment never deletes data.
- **FIN-019** Categories are split by type and the owner can add, rename and archive them (D-70). *Built 2026-12-21 (DLV-070): the owner's categories page, the default list, and archive instead of delete; there is no delete action at all.* A category in use MUST be archived, never deleted; an archived category is not offered for new entries but stays on old ones and in totals. Default list (G-18 Claude's call, PROPOSAL): *2026-12-29: the entry form offers only the categories of the chosen type (`CategoryFollowsTypeTests`); the server rule is unchanged.*
  - Income: Receita recorrente, Caixa, Outras receitas.
  - Expense: Despesas operacionais, Despesas variáveis, Despesas administrativas, Impostos, Investimentos, Despesas outros.
- **FIN-020** *Built 2026-12-22 (DLV-074): `apps/finance/cashflow.py`; the carry uses realized profit only and walks forward from the nearest typed month.* Each month has an opening balance, shown on the Entries and Cash flow tabs and labelled "not counted as income". It is carried over from the previous month's **realized** closing balance (paid entries only). The owner types it by hand only for the first month or to correct a month; a typed value overrides that month, and later months chain from it (D-71; G-19 Claude's call). *Changed 2026-12-28 (D-158, answer 2; auto mode): one opening balance and one carry per currency. A typed balance belongs to one month and one currency (`MonthOpeningBalance.currency`); the carry of a currency uses only the realized profit of that currency, from the nearest typed month of that currency. No conversion (D-130). Built: `apps/finance/cashflow.py`, `apps/finance/tests/test_currency_cash_flow.py`.*
- **FIN-021** *Built 2026-12-22 (DLV-074): audit event `finance.opening_balance_set` with the month, old and new amount; the actor and time come from the event.* Every typed opening balance or change to one MUST be audited: who, when, old and new amount (G-19).
- **FIN-022** *Built 2026-12-22 (DLV-074): N/D on the Entries and Cash flow tabs, with a prompt.* A month with no typed opening balance and no earlier month to carry from shows the opening and closing balances as **N/D**, with a prompt to type the opening balance. The system MUST NOT assume zero. *Changed 2026-12-28 (D-158): N/D is per currency; a currency with no typed balance and no earlier one of its own is N/D even when reais has a balance.*
- **FIN-023** Totals are shown side by side as **Realized** (paid entries only) and **Forecast** (paid plus pending, overdue included) wherever totals appear (D-69). PROPOSAL: an entry counts in the month of its due date.
- **FIN-024** *Opening balance shown on the Entries tab since 2026-12-22 (DLV-074).* The Entries tab shows the chosen month (default: the current month) as a table: description, type, category, amount, due date, status (changeable in the row), client and actions (edit, delete). It shows the month's opening balance and the Realized and Forecast totals.
- **FIN-025** *Built 2026-12-22 (DLV-074): `/finance/cash-flow/`, with the by-category table.* The Cash flow tab shows, for the chosen month, Realized and Forecast: opening balance, total income, total expenses, profit (income − expenses) and closing balance (opening + profit), plus income and expenses by category. *Changed 2026-12-28 (D-158): the Cash flow tab has one section per currency in use (reais first, then each other currency with an entry or an opening balance in the organization). Each section has its own opening, Realized and Forecast figures and category table; nothing is converted.*
- **FIN-026** *Built 2026-12-22 (DLV-075): `apps/finance/annual.py`, `/finance/annual/`; the chart draws the Realized figures, and the table beside it carries both bases. PROPOSAL recorded here: the chart shows Realized only.* The Annual view tab shows, for the chosen year, a bar chart of income and expenses per month, the yearly totals, and a 12-month table (month, income, expenses, profit, closing balance), Realized and Forecast. The table is the chart's text equivalent for screen readers. *Changed 2026-12-28 (D-158): the Annual view has one section per currency in use, each with its own chart, year totals and 12-month table.*
- **FIN-027** Amounts are typed and shown in reais in pt-BR format with a decimal comma (R$ 1.234,56). The form accepts "1234,56" and "1.234,56". Storage follows FIN-009. *Changed 2026-12-28 (UXC-24, D-130; auto mode): each entry keeps its own currency (`FinanceEntry.currency`, reais by default; the same eight currencies as the boosts, `apps/core/currency.py`). There is no conversion. The Entries page totals each currency on its own and never adds them. Since 2026-12-28 (D-158, answer 2: values per currency, without converting) the opening balance, its carry and the cash-flow categories are per currency too (FIN-020, FIN-025). Built for entries 2026-12-28: `apps/finance/tests/test_currency_entries.py` (9).*
- **FIN-028** Creating, editing, deleting an entry and changing its status MUST be audited. Deleting asks for confirmation. PROPOSAL.
- **FIN-029** Every finance screen has empty ("No entries this month", with "New entry"), loading, success, recoverable-error (a failed save keeps what was typed) and forbidden states.
- **FIN-030** *Built 2026-12-28 (D-156; auto mode): `FinanceSettings` in `apps/finance/models.py`, `/finance/settings/` (`apps/finance/preferences.py`, `FinanceSettingsView`).* *Changed 2026-12-28 (D-156; Igor's answers): the settings live on the organization (`Organization.business_day_countries`, `Organization.currencies`), edited in Organization settings under "Finance" (`/accounts/organization/#finance-settings`); the old finance settings page redirects there.* The owner sets the **business-day countries** of the organization: none, or several (ISO 3166-1 codes from the countries list). The countries name the holiday calendars that decide business days (FIN-014 rule C, [CAL-043](calendar-seasonal.md)); a holiday in any of them is not a business day. **Confirmed by Igor 2026-12-28: an empty list means Monday to Friday only, with no holidays.** Each change is audited (`organization.finance_settings_changed`, old and new value). Owner only (FIN-007). Tests: `apps/finance/tests/test_repeat_days.py` (`FinanceSettingsTests`, `BusinessDayRepeatTests`), `apps/holidays/tests/test_holidays.py`.
  *Changed 2026-12-28 at Igor's request (auto mode; pending Beatriz's confirmation): the finance settings now live on the organization settings page (`apps/accounts/company_settings.py`, `apps/accounts/models.py` `Organization.currencies` and `business_day_countries`). `FinanceSettings` is removed (migration `finance/0008`, which copies each saved country into the list). The company chooses at least one currency (several allowed); the new entry form offers only those. Business-day countries are a list: none means Monday to Friday only (the old rule that refused a business-day repeat without a country is dropped); with several, a day is a holiday when any of them has it (`apps/holidays/business_days.py`). `/finance/settings/` now redirects to the organization settings, `#finance-settings`.*

### Rules kept from the source spec

- **FIN-003** Record income and expenses, filter overdue items, and see the entries of one client. *Changed 2026-12-15 by D-68: the Entries tab filters by type, category, status (overdue included) and client. Reconciliation with a bank statement moved to P2 by D-68.*
- **FIN-005** A **social media client's** late payment raises an alert/contract control; it MUST NOT automatically block the portal without an explicit contract rule and an agency decision. *Changed 2026-12-15 by D-68: in the MVP the alert is the client's entry shown as overdue (FIN-013); contract control stays P2. The rule that nothing is blocked stays.*
- **FIN-007** Internal financial data (margins, costs, prices) NEVER visible to end clients or freelancers. *Changed 2026-12-15 by D-68 and D-38: finance pages, entries, totals and exports MUST be visible only to the owner; the backend answers every other role as forbidden ([PRM-015](../product/01-roles-permissions.md)). Finance amounts MUST NOT appear on the dashboard, in notifications or in the client portal.*
- **FIN-009** Currency BRL; amounts stored as integer cents (or exact decimal), never floating point. PROPOSAL.

### Later phases

- **FIN-001** Service contracts, installments, receipts, costs, freelancers and hours per client. *Moved to P2 by D-68.*
- **FIN-002** Estimated margin per client; alerts for low profitability and for extra revisions beyond scope. *Moved to P2 by D-68.*
- **FIN-004** Taxes and contract rules are parameterized and validated by qualified professionals. *Stays P2 (D-68): the MVP computes no taxes; "Impostos" is only a category.*
- **FIN-006** A contract nearing expiry creates a renewal task; external messages only after approval. *Stays P2 (D-68): the MVP has no contract entity.*
- **FIN-008** Pulse links hours/costs to commercial results only when the data supports it. *Moved to P3 by D-68 (Pulse is P3 in the [roadmap](../planning/roadmap.md)).*

## Main flow

1. The owner opens Finance; the Entries tab shows the current month.
2. The first time, the owner types the opening balance of the first month (FIN-020).
3. The owner adds entries by hand; a repeating entry creates the next 12 months (FIN-014). Client fees appear on their own from the client record (FIN-016).
4. The owner marks entries paid as money comes in or goes out; overdue ones stand out (FIN-013).
5. Cash flow shows the month; Annual view shows the year, both Realized and Forecast.

## States and events

An entry is pending or paid; overdue is computed (FIN-013), not a state. Owned here; see [states-events](../technical/states-events.md).

## Data

MVP: `FinanceCategory`, `FinanceEntry`, `RecurringSeries` (kind `manual` or `client_fee`, with the client for a fee; day rule `day_of_month`, `business_day` or `weekday`), `MonthOpeningBalance` (per currency), `FinanceSettings` (business-day country), all with `organization_id`. The holiday calendar `Holiday` is country-agnostic and not per organization (CAL-041). See [data model](../technical/data-model.md).

P2: `contracts`, `agency_invoices` (see D-11), `costs`, `time_entries`.

## Screens

`/finance/` with the three tabs (PROPOSAL routes: `/finance/`, `/finance/cash-flow/`, `/finance/annual/`), the entry form, category management (PROPOSAL `/finance/categories/`) and finance settings (`/finance/settings/`, FIN-030). See [screens](../ux/screens.md).

## Exceptions and errors

- A save fails: the form keeps what was typed and shows the error.
- A month has no opening balance to carry: N/D and a prompt (FIN-022).
- Fee change or client set inactive: the owner confirms first; paid entries never change (FIN-017, FIN-018).

## Acceptance criteria

- [x] An account manager, creative, freelancer or client person gets the forbidden state on every finance route and form (FIN-007). *Built 2026-12-21 (DLV-071 and DLV-070): tested on the entries, the forms and the categories.*
- [x] A pending entry past its due date shows as overdue; a paid one never does (FIN-013). *Built 2026-12-21 (DLV-071); the date is the company's.*
- [x] "Repeats?" creates the next 12 months, each editable on its own (FIN-014, FIN-015). *Built 2026-12-21 (DLV-072); tested for short months and leap years.*
- [x] Saving a client's fee creates 12 months of "Receita recorrente"; a fee change never touches paid entries (FIN-016, FIN-017). *Built 2026-12-22 (DLV-073): `apps/finance/tests/test_client_fee.py` (16 tests).*
- [x] The opening balance carries over the previous realized closing balance; a typed value overrides it and is audited; no value means N/D (FIN-020 to FIN-022). *Built 2026-12-22 (DLV-074): `apps/finance/tests/test_cash_flow.py` (15 tests, hand-calculated carries, overrides, negative balance, audit, N/D).*
- [x] Realized and Forecast totals match the paid and paid-plus-pending entries (FIN-023). *Built 2026-12-21 (DLV-071) for the month of the entries; the opening balance is not built yet (DLV-074).*
- [x] A category in use cannot be deleted, only archived (FIN-019). *Built 2026-12-21 (DLV-070): no delete rule exists; archive keeps the row.*
- [x] Amounts show as R$ 1.234,56 (FIN-027). *Built 2026-12-21 (DLV-071): typed in pt-BR, stored as a decimal, never a float.*

## Out of scope

- MVP: contracts, hours, margin, taxes, bank reconciliation, Pulse (later phases above).
- Sending invoices or charging clients; any message to a client.

## Open decisions

- SocialMind simplification decided 2026-12-15: D-68 to D-71, with Claude's calls G-16 to G-19 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.

## Evidence

- Categories, default list, owner-only access, archive, type and name rules (FIN-007, FIN-019; FIN-011 type check for entries): `apps/finance/tests/test_categories.py` (20 tests). Code: `apps/finance/models.py`, `apps/finance/services.py` (`category_for_entry` is the check the entries will use), `apps/finance/views.py`, `apps/finance/urls.py`, `web/templates/finance/categories.html`, capability `MANAGE_FINANCE` in `apps/accounts/permissions.py` (owner only).
- Entries (DLV-071): FIN-011 to FIN-013, FIN-023, FIN-024 (without the opening balance), FIN-027, FIN-028, FIN-029 states on the Entries page: `apps/finance/tests/test_entries.py` (34 tests), `apps/finance/money.py` (money rules), `apps/finance/entries.py` (rules, totals, overdue), `apps/finance/forms.py`, `apps/finance/views.py`, `web/templates/finance/entries.html`, `entry_form.html`, migration `finance/0002_finance_entries`.
- Recurring (DLV-072): FIN-014, FIN-015: `apps/finance/tests/test_recurring.py` (19 tests), `apps/finance/recurring.py`, `RecurringSeries` in `apps/finance/models.py`, migration `finance/0003_recurring_entries`.
- Client fee (DLV-073, FIN-016 to FIN-018): `apps/finance/tests/test_client_fee.py` (16 tests), `apps/finance/client_fee.py`, migration `finance/0004_client_fee_series`; the rules run from `apps/clients/services.py` `update_client_admin`. Owner only (MANAGE_FINANCE). The hand-edit exception of FIN-017: `HandEditedFeeTests` in the same file (7 tests), migration `finance/0009_fee_month_and_hand_edits`.
- Cash flow (DLV-074, FIN-020 to FIN-025): `apps/finance/tests/test_cash_flow.py` (15 tests), `apps/finance/cashflow.py`, `apps/finance/money.py` (`parse_balance`, signed), `MonthOpeningBalance` in `apps/finance/models.py`, migration `finance/0005_opening_balances`, the Cash flow page `web/templates/finance/cash_flow.html`, shared tabs `_tabs.html`. Forecast closing = the realized-based opening + forecast profit (PROPOSAL, recorded here). The opening balance has no `typed_by` column: the actor is in the audit event (see [data model](../technical/data-model.md)).
- Annual view (DLV-075, FIN-026): `apps/finance/tests/test_annual.py` (7 tests), `apps/finance/annual.py`, `/finance/annual/` in `apps/finance/views.py` (`AnnualView`), chart CSS in `web/static/css/app.css` (`.bar-chart`).
- Per currency and repeat days (2026-12-28, D-156 and D-158): `apps/finance/tests/test_currency_cash_flow.py` (10 tests), `apps/finance/tests/test_repeat_days.py` (15 tests), `apps/finance/cashflow.py`, `apps/finance/annual.py`, `apps/finance/recurring.py`, `apps/finance/preferences.py`, migration `finance/0007_finance_per_currency_repeat_days`, holiday rules in `apps/holidays/` (CAL-041 to CAL-044, tests in `apps/holidays/tests/test_holidays.py`, 13 tests).
- Not built yet: nothing in the MVP finance list. Hours, margin and Pulse stay later (D-68).
- Business-day country settings (FIN-030), DLV-084 coverage pass 2026-12-28: `apps/finance/tests/test_repeat_days.py` (`FinanceSettingsTests`, ID cited in the test docstring).
