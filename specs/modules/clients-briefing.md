---
id: cli
status: partially-implemented
phase: MVP
version: 1.5
updated: 2026-12-10
---

# Clients, brands and briefing

## Goal

A structured record and history for each client (brand), isolated per organization and per client.

## Requirements

- **CLI-001** Create a client with brand, plan, channels, status and owners.
- **CLI-002** Client page with tabs: Summary, Briefing, Identity, Strategy, Content, Metrics, Files (plus Approvals on mobile).
- **CLI-003** Briefing organized in sections, with save draft, attachments, versions, missing-data indicators and correction requests.
- **CLI-004** Invite authorized users (team, freelancer, end client) with scope and expiry ([AUTH-011](auth-organization.md)).
- **CLI-005** Archive a client with explicit confirmation; never delete silently.
- **CLI-006** Creating a client creates an isolated space and an initial checklist (UC-01).
- **CLI-007** File library per brand with search and permissions; private upload and short-lived URLs.
- **CLI-008** Change history of the client record (audit).
- **CLI-009** List with search and filters; filters kept in the URL.
- **CLI-010** Per-client setting **"client approval required"** (default: on), used by the content state machine ([EVT](../technical/states-events.md)). PROPOSAL, D-21. Since 2026-12-09 it is edited on the client's edit page (`/clients/:id/edit/`) and can be turned off as well as on, by the people who can create clients. The approval rule (PRO-022, D-48) is also set there: any one person (default), every person with access, or a set number. The rule fields show only while the checkbox is on, and the number field shows only in the set-number mode. In the set-number mode the number runs from 1 up to the number of people with access to the client right now; 0, a negative number or one above that is refused, and a new client with nobody yet must add people first. The number is no longer a way to switch approval off: the checkbox does that. Changed 2026-12-10 (Igor Lisboa; this replaces the 0 rule, which was D-48 item 5). Implemented 2026-12-09, changed 2026-12-10; pending Beatriz's confirmation of the rule.
- **CLI-011** A client's name is unique within its organization. Name, contact email and approval changes are audited with before and after values (CLI-008). Implemented 2026-12-09.
- **CLI-012** Each client has a contact email (optional, stored in lower case: the brand's own address). The people who approve its content are the end-client people with access to it (members with the client role and a client access row; removed people do not count). They are listed on the client page, and added through the team invitation. Implemented 2026-12-09; pending Beatriz's confirmation (D-48).

## Data

`clients`, `social_accounts`, `assets`, `brand_dna`, `memberships`.

## Screens

`/clients`, `/clients/:id/summary`, `/clients/:id/briefing`, `/library`.

## Exceptions

Duplicate client name; briefing with missing required sections (show gaps, allow draft); upload failure (keep the rest of the form).

## Acceptance criteria

- [ ] Briefing creates a structured record with files and history.
- [ ] A user only lists clients they are assigned to.
- [ ] A private file cannot be opened without a valid signed URL.
- [ ] Archiving asks for confirmation and keeps all data.

## Open decisions

- D-21 Client approval required: per client, per content type, or both.

## Evidence

- Client scope and visibility: `apps/clients/tests/test_scope.py
- Services and audit: `apps/clients/tests/test_services.py
- Screens: `apps/clients/tests/test_views.py`
- Edit client name and approval setting (CLI-010, CLI-011), and the New client button only for people who can create clients: `apps/clients/tests/test_client_edit.py`
- Contact email, approval rule choices, the 0-to-count limit, audit of rule changes, people who approve listed (CLI-010, CLI-012): `apps/clients/tests/test_client_contact_and_approval_rule.py`; the count of people who approve, removed people excluded: `apps/production/tests/adapters/test_django_repository.py`
