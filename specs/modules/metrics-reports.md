---
id: met
status: partially-implemented
phase: MVP (manual entry) / P2 (imports and reports) — see D-01
version: 1.8
updated: 2026-12-30
---

# Metrics and reports

*2026-12-30 (D-211, Igor): metrics imported from the networks are future work, looked at only after real clients use the product. Until then results are typed by hand.*

## Requirements

- **MET-001** Import data **only from authorized profiles** via API or an allowed connector; manual entry MAY exist and MUST be labeled as manual.
- **MET-002** Each metric records network, account, source, collection window, timestamp and availability.
- **MET-003** Missing data shows as `N/D`; NEVER a fictitious number presented as real. Demo data MUST be clearly labeled.
- **MET-004** Assess evolution, formats, goals and tests without implying causation that wasn't demonstrated.
- **MET-005** Monthly interpretive report, analytical text reviewable by a human, PDF export and history. *Not built: Phase 2 (DLV-211).*
- **MET-006** Per-network metrics respect their differences (Instagram: reach, interactions, saves…; TikTok: views, engagement, retention… — when the API provides them).
- **MET-007** Charts, comparisons, filters (period, platform), visible sources and limitations; export.
- **MET-008** End of month: import metrics and draft the report; a human checks the numbers ([AUT-017](automations.md)). *Not built: Phase 2 (DLV-211).*
- **MET-009** The end client only sees metrics for their own accounts.
- **MET-010** Re-importing the same window MUST NOT duplicate snapshots. PROPOSAL. *Not built: Phase 2 (DLV-211).*
- **MET-011** The monthly report is **filter first** (answer 7B, Igor Lisboa, 2026-12-28): it opens with no client chosen and shows the empty state "Choose a client and a month, then press Show" until the person submits the form. The client is required: a submit without one, or with a client outside the person's scope, shows "Choose a client to see the report." and no fallback client. The month defaults to the current month once a client is chosen (Claude's call). Built 2026-12-28: `apps/reports/views.py` (`ReportView`), `web/templates/reports/report.html`; tests `apps/reports/tests/test_reports.py` (`ReportFilterFirstTests`). The shared filter bar is not used: its button is labelled "Filter", and this page's button is "Show". *Changed 2026-12-29 (D-173, Igor): in focus mode the report opens on the focus client, and a person with only one client gets that client directly. For everyone else it still opens empty, so answer 7B stands.*
- **MET-012** Freelancers MUST NOT open reports or enter results (D-179, Igor, answer 2A). The capability is `READ_REPORTS`; the menu item is hidden and the server refuses. *Built 2026-12-29: `apps/core/tests/test_role_access_matrix.py`, `apps/core/tests/use_cases/`.*

## MVP vs P2 (pending D-01)

The source MVP includes a "report with manual entry or clearly labeled demo data" while `/metrics` and `/reports` are P2. PROPOSAL: MVP = manual metric entry + simple report with sources and `N/D`; P2 = API imports, charts, interpretive report.

## Data

`platform_metrics`, `metric_snapshots`, `social_accounts`.

## Screens

`/metrics`, `/reports`.

## Acceptance criteria

- [x] A report identifies source, dates and missing metrics. *Evidence 2026-12-29: `apps/reports/tests/test_reports.py`.*
- [ ] No fictitious number without a demo label.
- [ ] PDF export reproduces source and period.

## Open decisions

- D-01 MVP scope. D-25 Metrics actually available per account type in the Meta/TikTok APIs.

## Evidence

- Filter first, client required, month default (MET-011): `apps/reports/tests/test_reports.py` (`ReportFilterFirstTests`, and the out-of-scope client test).
- Source and entry day on each value, N/D for both when missing (MET-002, MET-003; MVP acceptance report row): `apps/reports/tests/test_reports.py` (`test_each_value_shows_its_source_and_the_day_it_was_entered`). Report table has Source and Entered on columns (`web/templates/reports/report.html`, `apps/reports/views.py`). pt-BR entries added; 0 untranslated.
—
