---
id: brd
status: partially-implemented
phase: P2
version: 1.4
updated: 2026-12-30
---

# Profile diagnosis and visual identity redesign

## Goal

Analyze the client's digital presence and current identity and, when needed and contracted, propose a redesign aligned at once with the client's requests, the diagnosis and the brand strategy.

This module stays in its later phase. The MVP has the simple **Brand X-ray** page ([CLI-020 to CLI-024](clients-briefing.md)): four free-text cards, tone of voice and an action plan. This module builds on it later (D-78, answer 27A, Igor Lisboa, 2026-12-15; pending Beatriz's confirmation).

## Inputs

Briefing of preferences and constraints (keep/change/avoid); current logos and files; existing palette and typography; approved visual references; channels and existing posts; audience, positioning, competitors and goals; redesign budget and scope.

## Requirements

- **BRD-001** Collect an identity briefing with preferences, references and explicit limitations. *Built 2026-12-30.*
- **BRD-002** Audit the profile: bio, profile picture, highlights, covers, feed, visual coherence, hierarchy, legibility, accessibility, format fit, Instagram × TikTok consistency. *Built 2026-12-30: eleven points, each "works well", "has a problem" (with a note) or not checked. A person fills it in; nothing is read from the networks.*
- **BRD-003** Analyze competitors' visual differentiation through allowed sources, with evidence and date. *Built 2026-12-30: on the client's research page (STR-007).*
- **BRD-004** Produce a current vs. proposed diagnosis, separating strengths, observed problems, hypotheses and changes requested by the client. *Built 2026-12-30: strengths, problems, hypotheses and what the client asked are separate fields.*
- **BRD-005** Recommend **keep, partially adjust or redesign**; MUST NOT push a rebrand when unnecessary. *Built 2026-12-30: the recommendation needs a reason, and "keep" refuses visual directions.*
- **BRD-006** Build a moodboard and 2–3 visual directions with rationale; propose palettes, type pairings, graphic language, photo treatment and a template system. Respect third-party marks and rights. *Built 2026-12-30: a redesign needs 2 or 3 directions. The moodboard is a link (D-106).*
- **BRD-007** Show applied previews (profile picture, covers, feed, carousel, Reels/TikTok, Stories when relevant) for comments, comparison, change requests and explicit approval. *Built 2026-12-30: the previews are a link per direction (D-106). The client compares the directions, chooses one and approves, or asks for changes.*
- **BRD-008** After approval, produce identity guide, tokens, templates and editable/exportable files **only if design tools are integrated**; keep versions and decision traceability. *Not built: waits for D-14. Versions and decisions are kept (STR-009 has the rules, the same for both documents).*
- **BRD-009** Link the approved version to Conceito DNA and to the content generator. *Built 2026-12-30: the approved version and the chosen direction show in the DNA. There is no content generator yet.*
- **BRD-010** AI produces proposals and previews only; final vector logos, professional identity and editable files require an in-house/integrated design pipeline and **human review**. *Built 2026-12-30: no AI is used here.*

## Acceptance criteria

- [x] No change is published without approval. *Evidence 2026-12-30: `apps/strategy/tests/test_versions.py`; only an approved version reaches the DNA.*
- [x] The client sees requested vs. proposed changes, reasons, files and versions. *Evidence 2026-12-30: `portal/strategy.html`, `apps/strategy/tests/test_versions.py`; files are links (D-106).*
- [x] The system records constraints, approvers, revisions and dates. *Evidence 2026-12-30: `apps/strategy/tests/test_versions.py`.*

## Data

`IdentityVersion` ([data model](../technical/data-model.md)).

## Screens

`/clients/:id/identity/` (audit, change briefing, directions, versions, answer); the client answers at `/portal/strategy/`.

## Open decisions

- SocialMind simplification decided 2026-12-15: D-78 brand X-ray ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- D-14 Design tool/pipeline for vectors and editable files.

## Evidence

- Audit, recommendation, directions, versions and answers (BRD-001 to BRD-007, BRD-009): `apps/strategy/tests/test_versions.py`.
