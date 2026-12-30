---
id: onb
status: partially-implemented
phase: MVP basic / P2 (see D-01)
version: 1.7
updated: 2026-12-30
---

# Proposals, contracts, briefing and onboarding

## Goal

Turn a won lead into an operating client, with versioned documents and securely authorized access.

## Actors and permissions

Admin and commercial issue proposals/contracts; the manager runs onboarding; the end client fills in the briefing and only sees their own published documents.

## Requirements

- **ONB-001** Reusable proposal templates: short diagnosis, goals, deliverables, limits, pricing, terms, next steps. *Built 2026-12-30: ONB-021.*
- **ONB-002** Proposal PDF generation, versions and recording of sending/acceptance. *Built 2026-12-30: ONB-021.*
- **ONB-003** Parameterized contract templates; they MUST be reviewed by a legal professional before use. Taxes and clauses are parameterized and validated by qualified professionals. *Built 2026-12-30: ONB-021.*
- **ONB-004** Signature via in-house or external solution (D-07). *Built 2026-12-30: ONB-021.*
- **ONB-005** Briefing with conditional questions: goals, audience, tone of voice, competitors, products, channels, files. See [CLI](clients-briefing.md). *Built 2026-12-30: ONB-020.*
- **ONB-006** Configurable onboarding checklist: documents, OAuth authorizations, initial schedule. Superseded 2026-12-15 by D-75: the MVP has onboarding and offboarding checklists with fixed default steps plus custom steps per client (ONB-011 to ONB-017). Editing the default step list for the whole agency is ONB-019 (built 2026-12-30).
- **ONB-007** The system MUST NOT ask for social network passwords in forms nor store them; access is via OAuth/secure flow. Changed 2026-12-15 by D-80: this covers the password of any tool, not only social networks; there is no "logins and passwords" page, and the checklist says "accesses granted" and "accesses removed" ([SEC-014](../technical/security-privacy.md)).
- **ONB-008** An accepted proposal creates client, onboarding, folder and tasks **after confirming signature and commercial data** ([AUT-011](automations.md)). Since 2026-12-15 the CRM column "Contrato fechado" also offers "make a client and start onboarding"; that rule is owned by [CRM](crm-prospecting.md) (D-74).
- **ONB-009** A completed briefing creates a diagnosis task ([STR](diagnosis-strategy.md)). *Built 2026-12-30 with ONB-020: the first time the briefing is sent, one task for the client, due that day, with no person on it. The diagnosis itself is DLV-207.*
- **ONB-010** Offboarding: on contract end, export the client's data and revoke integrations and portal access (journey step 11). PROPOSAL — the source mentions it only in the journey. Since 2026-12-15 the offboarding checklist (ONB-013) tracks these steps by hand (D-75). *The export and the revocations are not built.*

### Onboarding and offboarding checklists (MVP, D-75)

Decided 2026-12-15: D-75, answer 24B, Igor Lisboa; details are G-23 (Claude's call). Pending Beatriz's confirmation.

- **ONB-011** One Onboarding page has a client selector and an Onboarding/Offboarding toggle. The selector lists only clients the person can see (SEC-017), and the page shows an empty state until a client is chosen.
- **ONB-012** Steps sit in four areas, each with its own done counter: Administrative ("Administrativo"), Financial ("Financeiro"), Client service ("Atendimento") and Operational ("Operacional").
- **ONB-013** Every checklist starts with the fixed default steps below. Decided 2026-12-15 (D-81, answers 1A and 2A): these lists are the standard, and they may change later. Each client may add its own steps (ONB-014).

  | Area | Default onboarding steps |
  | --- | --- |
  | Administrative | contract signed; briefing received; client registered |
  | Financial | invoice (NF) data collected; fee entered in finance; first payment set up |
  | Client service | kickoff meeting; WhatsApp group created; social network access requested; Meta Business Suite access requested |
  | Operational | first content plan created; visual identity mapped; accesses granted |

  | Area (the review did not show offboarding; this list is the standard by D-81) | Default offboarding steps |
  | --- | --- |
  | Administrative | termination signed; end date set |
  | Financial | financial items settled; last invoice issued |
  | Client service | closing meeting held; final feedback collected |
  | Operational | social network access returned or removed; files delivered to the client; accesses removed |

- **ONB-014** A custom step MAY be added inline to one client's checklist, in any area. It does not change other clients' checklists. A custom step MAY be deleted. A default step is not deleted but MAY be hidden on one client's checklist; hiding and showing again are audited, a hidden step leaves the progress count, and "Show hidden steps" lists them so they can be restored (D-82, answer 3B).
- **ONB-015** A step is ticked or unticked with one click and has a note field. The checklist keeps who ticked each step and when, and every tick, untick and note change is audited.
- **ONB-016** The checklist shows its progress as a percentage, a bar and "X of Y steps".
- **ONB-017** Onboarding starts automatically when a client is created ([CLI-006](clients-briefing.md)). Offboarding starts when the owner chooses "Start offboarding" for a client. Only the owner and the client's account managers tick steps, add steps and write notes; the backend refuses everyone else (G-23).
- **ONB-018** A proposal's amount has its own currency, chosen from the company's currencies (Organization settings); the first one is preselected. The list shows each amount with its currency, and nothing is converted (D-130). Proposals from before keep reais. *Built 2026-12-29 (D-195, Igor): `Proposal.currency`, migration `crm/0006_proposal_currency`. Evidence: `apps/crm/tests/test_proposal_currency.py`.*
- **ONB-019** The owner edits the agency's standard steps, for onboarding and for offboarding: add, rename, reorder inside an area, remove, and restore the standard steps of ONB-013 that were removed. Only checklists that start afterwards use the new list; one that already started MUST NOT change. Without changes the lists of ONB-013 apply. Every change is audited without its text. (DLV-202, D-199.) *Built 2026-12-30: `apps/onboarding/standard_steps.py`, page `/onboarding/standard/`, migration `onboarding/0002_standard_steps`. Evidence: `apps/onboarding/tests/test_standard_steps.py`.*
- **ONB-020** The client fills in the briefing in the portal, by the seven topics of ONB-005 (DLV-203, D-200). *Built 2026-12-30: `apps/onboarding/briefing.py`, `briefing_questions.py`, `apps/portal/briefing.py`, migration `onboarding/0003_briefing`. Evidence: `apps/onboarding/tests/test_client_briefing.py`.*
  - A question may depend on an earlier answer. The backend decides which questions are asked; an answer to a question that is not asked is not kept.
  - The client can save a draft at any time. Sending needs every asked required question; a refused send keeps the text and marks what is missing.
  - Each send is a new version that never changes. The team reads the versions and MUST NOT see the draft.
  - A new version notifies the owners and the client's account managers ([NTF](notifications.md)). The audit trail holds the version number, never the answers.
  - Files are links only (D-106), and the page says never to write a password (ONB-007).
  - The Brand X-ray stays the team's own page and is never shown to the client ([CLI-023](clients-briefing.md)); nothing is copied into it by itself.
- **ONB-021** The texts of a proposal and of its contract (DLV-204, D-201; D-07, D-106, D-109). *Built 2026-12-30: `apps/crm/documents.py`, `document_views.py`, migration `crm/0007_document_templates`. Evidence: `apps/crm/tests/test_documents.py`.*
  - A text starts from a template of the agency, or from the last version. A template of a proposal has the seven sections of ONB-001; a contract is one text.
  - A template may hold placeholders (`{client}`, `{legal_name}`, `{cnpj}`, `{address}`, `{contact}`, `{agency}`, `{title}`, `{amount}`, `{date}`). A value we do not have stays open, and a text with an open placeholder MUST NOT be recorded as sent.
  - A contract template MUST NOT be used before the owner records who reviewed it and when. Changing its text asks for a new review.
  - The platform sends nothing. A person records the date it was sent; from then on that version MUST NOT change, and a change is a new version.
  - The answer is recorded once per version: accepted or refused, the person's name and the date. For a contract, "accepted" is "signed", with an optional link to the signed PDF.
  - The PDF is the browser's "save as PDF" of the print page.
  - The client reads a sent version in the portal, under Files, only when the person who recorded it chose so.
  - Proposals: people with CRM access. Contracts and their templates: the owner only (D-38).
  - Anonymizing a lead that did not become a client also cleans its documents (DAT-011); the copy of a lead's data includes them (SEC-009).

## Main flow

Proposal → acceptance → reviewed/signed contract → client created → checklist → briefing → channel authorizations → diagnosis.

## MVP vs P2 (pending D-01)

PROPOSAL: MVP = proposal from a simple template + PDF + acceptance record + onboarding checklist; P2 = contract templates, e-signature integration, conditional briefing logic.

Decided 2026-12-15 (D-75): the onboarding and offboarding checklists (ONB-011 to ONB-017) are in the MVP. An agency-wide editable step list is ONB-019, built 2026-12-30.

## Data

`proposals`, `contracts`, `clients`, `tasks`, `assets`.

Added 2026-12-15 (D-75; owned by the [data model](../technical/data-model.md)): `Checklist(client, kind[onboarding|offboarding], started_at, started_by)` and `ChecklistStep(checklist, area[administrative|financial|client_service|operational], title, is_default, position, done_at, done_by, note)`.

## Screens

`/proposals`, `/contracts`, `/onboarding`, `/clients/:id/briefing`. Since 2026-12-15 `/onboarding` is the MVP checklist page (ONB-011) and the briefing is the Brand X-ray ([CLI-020](clients-briefing.md)); routes and states are in [screens](../ux/screens.md).

## Exceptions

Acceptance with incomplete commercial data; OAuth authorization denied or expired; incomplete briefing (show gaps). Since 2026-12-15: no client chosen on the checklist page (empty state); a failed tick or note save is shown and the typed note is kept; a person who may not change the checklist gets forbidden when trying to tick, add or note a step.

## Acceptance criteria

- [x] A proposal produces a versioned PDF and records acceptance with date/actor. *Evidence 2026-12-30: ONB-021, `test_documents.py`; the PDF is printed by the browser (D-109).*
- [ ] No field or flow collects a social network password.
- [ ] ~~Onboarding only advances once mandatory checklist items are done.~~ Dropped 2026-12-15 by D-75: the MVP checklists have no mandatory or blocking steps (G-36 Claude's call); progress is shown as % (ONB-016).
- [x] A new client gets an onboarding checklist with the default steps in four areas (ONB-013, ONB-017).
- [x] Hiding a default step on one client is audited, leaves the progress count and can be undone; other clients are unchanged (ONB-014).
- [x] Ticking a step records who and when, and the progress percentage updates (ONB-015, ONB-016).
- [x] A custom step added to one client does not appear for another client (ONB-014).
- [x] No checklist step or note field asks for a password (ONB-007).
- [x] The client sends the briefing; the team reads each version and never the draft (ONB-020). *Evidence 2026-12-30: `test_client_briefing.py`.*
- [x] A change of the standard steps reaches new checklists and leaves the started ones as they are (ONB-019). *Evidence 2026-12-30: `test_standard_steps.py`.*

## Open decisions

- SocialMind simplification decided 2026-12-15: D-75 onboarding and offboarding checklists, D-80 no passwords; G-23 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation. Default steps decided by D-81; hiding a default step per client by D-82.
- D-01 MVP scope. D-07 Signature tool and legal templates.

## Evidence

Built 2026-12-21 (DLV-062). Code: `apps/onboarding/` (models, services with the rules, views, urls, migration `0001_initial`); `apps/clients/services.py` (`create_client` starts the onboarding, ONB-017). Tests: `apps/onboarding/tests/test_onboarding.py` (35 tests: default steps in four areas, offboarding steps, counters and rounding, hide and show audited and undoable, custom steps per client, tick with who and when, note audited without its text, 403 for a creative, 404 outside the client scope, no password field). Full suite: 1241 tests OK on SQLite and on PostgreSQL.
