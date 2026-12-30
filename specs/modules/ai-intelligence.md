---
id: ai
status: partially-implemented
phase: P2 (DNA) / P3 (other engines)
version: 1.4
updated: 2026-12-30
---

# Artificial intelligence — six engines

## General rules

- **AI-001** AI is an explainable copilot; external actions require human approval.
- **AI-002** Data is isolated per client; knowledge retrieval is per client; no leakage across clients or tenants.
- **AI-003** Provider-agnostic layer; cost per task, usage limits and logs. *Built 2026-12-30 with a simulated provider only (D-214): `apps/ai/`. Each request keeps who asked, how much it used, its cost (N/D when the provider does not say) and whether it worked. A company has a monthly limit.*
- **AI-004** **Minimum output format**: recommendation; client/goal; sources/date; confidence/limitations; rationale; adaptation; effort; who approves; test and later result.
- **AI-005** Agent architecture: an orchestrator plus specialized functions (strategy, creation, research, trends, metrics, commercial, documentation). Each agent has scoped tools, data and budget, with controls and logs.
- **AI-006** Never promise virality, nor detecting international trends before they reach Brazil.
- **AI-007** AI-generated content is labeled as AI-generated until a human edits/approves it. PROPOSAL. *Built for the CRM drafts (2026-12-30, CRM-020).*

## Engines

### Conceito DNA — brand strategic memory (P2)

- **AI-010** History of tone of voice, positioning, guidelines, approved decisions, campaigns, constraints, feedback and tests. *Built 2026-12-30 without AI (D-208): `/clients/:id/dna/` reads what already exists: tone of voice, approved strategy and identity, decisions, campaigns, and the client's requests for changes. Nothing is copied or generated; what is missing is `N/D`. Tests are of the Lab (AI-020), not built.*
- **AI-011** Recommendations are justified with the relevant records. *Each line of the DNA links to its record (2026-12-30). AI recommendations are not built.*

### Conceito Lab — experimentation (P3)

- **AI-020** Hypothesis → audience/variable → content → period → KPI → analysis criterion → evidence/results → learning.
- **AI-021** Distinguish correlation from causation; no virality guarantees.

### Conceito Radar — competitors and opportunities (P3)

- **AI-030** Authorized public sources; comparative positioning; saturated themes; opportunities and differentiation, with date, source and rationale.

### Conceito Pulse — operations and results (P3)

- **AI-040** Hours per client, revisions, delays, team load, costs and margin; commercial correlation only when the data supports it.

### Conceito Trends — global trends (P3)

- **AI-050** Authorized sources from Brazil, US, Europe, Latin America and other markets; formats, audio when licensed, narratives, themes.
- **AI-051** Evidence-based classification: `emerging | growing | established | declining`.
- **AI-052** Cross-check with each client's DNA and resources; propose adaptations; record tests.
- **AI-053** Pipeline: legal/authorized collection → deduplication → source/date/country/network → classification → DNA fit → recommendation → review → experiment → analysis.

### Conceito Updates — platform news (P3)

- **AI-060** Monitor official Instagram and TikTok sources; record publication, region, gradual rollout, impact and actions.
- **AI-061** Separate `confirmed`, `testing`, `rumor`. Critical alerts per event; daily/weekly digests ([NTF-008](notifications.md)).

## Mia — candidate umbrella (received 2026-12-01)

Beatriz's mockups present the AI front door as **mia.** ("Sua parceira de inteligência
estratégica", with a line "12 capacidades • uma única inteligência"). Status: candidate,
pending [D-36](../planning/risks-open-decisions.md). Only the **names** are known; no
behaviour, phase or data for them is in the source material yet.

| Mia capability | Mockup icon (described) | Matching spec engine (name match only) | Phase |
| --- | --- | --- | --- |
| Mia Intelligence | magnifier | — | ? |
| Mia Strategy | target | — | ? |
| Mia Creative | pen nib | — | ? |
| Mia Growth | rising line | — | ? |
| Mia Insights | bar chart | — | ? |
| Mia Radar | radar | Conceito Radar (AI-030) | P3 |
| Mia Feedback | speech bubble | — | ? |
| Mia Health | pulse line | — | ? |
| Mia Voice | microphone | — | ? |
| Mia Lab | flask | Conceito Lab (AI-020) | P3 |
| Mia Command | terminal prompt | — | ? |
| Mia Ads | megaphone | — | ? |

The engines Conceito DNA (AI-010), Pulse (AI-040), Trends (AI-050) and Updates
(AI-060) have **no confirmed Mia name yet**. Mapping them is a decision, not a guess.

Rules for the candidate:

- **AI-008** Decided 2026-12-01 (D-36, answer 5B, pending Beatriz's confirmation): the engines are renamed to Mia capabilities, and "Mia" is the AI area's label (sidebar item 6, [navigation](../ux/navigation-responsive.md)). Mapping for DNA, Pulse, Trends and Updates is open (D-36a). Until the rename is applied, the engine names above stay binding in code and docs.
- **AI-009** Mia suggestions shown anywhere (for example the dashboard's Mia Insights) are recommendations with a link to the action. They MUST NOT publish, send, contract or change client data on their own (AI-001).
- **AI-070** Each Mia capability MUST get its own requirement IDs, phase and data before it is built. Names alone do not create scope.
- Open question for Beatriz: the 2026-12-01 feedback image shows a chat response captioned "Assim não" ("not like this") under the Mia grid. The request that produced it is not in the material. Ask what should change before any AI copy is written.

## Data

`brand_dna`, `experiments`, `trend_signals`, `platform_updates`, `research_sources`, `executions`.

## Screens

`/intelligence/dna|lab|radar|pulse|trends|updates`.

## Open decisions

- D-06 AI providers and budget per task. D-13 Trend sources and licenses.
- D-36 Mia umbrella, twelve capability names and the mapping to the six engines.

## Evidence

- Conceito DNA page (AI-010): `apps/strategy/tests/test_versions.py`, `apps/core/tests/use_cases/`.
