---
id: str
status: partially-implemented
phase: P2
version: 1.4
updated: 2026-12-30
---

# Diagnosis and strategy

## Goal

Produce versioned diagnoses and strategies with traceable evidence that feed the DNA and editorial generation.

This module stays in its later phase. The MVP has the simple **Brand X-ray** page ([CLI-020 to CLI-024](clients-briefing.md)): four free-text cards, tone of voice and an action plan. This module builds on it later (D-78, answer 27A, Igor Lisboa, 2026-12-15; pending Beatriz's confirmation).

## Requirements

- **STR-001** Initial analysis of the client's channels, brand, positioning, audience, offers and competitors. *Built 2026-12-30: the analysis is the brand X-ray, the client's briefing (ONB-020) and the research page.*
- **STR-002** Every researched claim MUST carry evidence + source + date; facts are distinguished from hypotheses. *Built 2026-12-30: a fact without a source and a date is refused, by the form and by the database; a hypothesis is labelled as one.*
- **STR-003** A strategy contains goals and KPIs, value proposition, editorial pillars and per-network strategy (Instagram and TikTok handled separately). *Built 2026-12-30: Instagram, TikTok and the other networks have separate texts. Goals, value proposition, one pillar and one network are needed to send.*
- **STR-004** Version history and record of approvals (internal and client). *Built 2026-12-30: see STR-009.*
- **STR-005** An approved strategy enables generating a 30-day draft calendar ([CAL-010](calendar-seasonal.md)). *Built 2026-12-30 (CAL-010).*
- **STR-006** The diagnosis MAY use SWOT/hypotheses; users can create hypotheses and edit the plan. *Built 2026-12-30: hypotheses are kept on the research page. There is no SWOT form.*
- **STR-007** Competitors and research sources live in `competitors`/`research_sources` with an observation date. *Built 2026-12-30: `Competitor` and `ResearchClaim`, each with the day it was seen.*
- **STR-008** An approved briefing creates a diagnosis task; an AI-generated preliminary diagnosis requires human review. *Built 2026-12-30 in part: the first briefing sent creates the diagnosis task (ONB-009). The AI diagnosis is not built (D-06).*
- **STR-009** A strategy version goes `draft → sent → approved | returned`. Only a draft changes, and a client has one draft at a time. An owner or account manager sends it: that is the internal approval. The client answers in the portal, and a return needs a comment. An answer given outside the platform is recorded with who gave it and how. A new version starts from the last one. (D-206.) *Built 2026-12-30.*

## Flow

Briefing → diagnosis (checklist + sources) → strategy (draft) → internal approval → client approval → enables calendar.

## Data

`StrategyVersion`, `Competitor`, `ResearchClaim` ([data model](../technical/data-model.md)). There is no `strategies` or `brand_dna` table: the DNA is read from the records ([AI-010](ai-intelligence.md)).

## Screens

`/clients/:id/dna/`, `/clients/:id/research/`, `/clients/:id/strategy/`; the client reads and answers at `/portal/strategy/`.

## Acceptance criteria

- [x] A new version never overwrites the previous one. *Evidence 2026-12-30: `apps/strategy/tests/test_versions.py`.*
- [x] A claim without source/date cannot be marked as fact. *Evidence 2026-12-30: `apps/strategy/tests/test_versions.py`.*
- [x] The client only sees versions the team sent to them, never a draft. *Reworded 2026-12-30 (D-206): the client has to read a version to approve it, so it shows from when it is sent. Evidence: `apps/strategy/tests/test_versions.py`.*

## Open decisions

- SocialMind simplification decided 2026-12-15: D-78 brand X-ray ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.

## Evidence

- Versions, answers, access and research (STR-002 to STR-004, STR-007, STR-009): `apps/strategy/tests/test_versions.py`; plan from the strategy (STR-005): `apps/strategy/tests/test_month_plan.py`; every role on every page: `apps/core/tests/use_cases/`.
