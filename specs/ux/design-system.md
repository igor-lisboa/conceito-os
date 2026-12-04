---
id: dsg
status: draft
phase: MVP
version: 1.6
updated: 2026-12-04
---

# Conceito OS visual identity and design system

Derived from Conceito Co with a more technological character. Approved direction: sophisticated minimalism, generous whitespace, lilac and soft pink, graphite, rounded cards, clear hierarchy, discreet geometric symbols.

## Reference tokens

| Token | Value | Note |
| --- | --- | --- |
| `color.background` | `#F8F7FA` | off-white |
| `color.primary` | `#C9B8E9` | lilac |
| `color.accent` | `#E7D6DD` | nude pink |
| `color.neutral` | `#D9D9E0` | gray |
| `color.text` | `#1E1E24` | graphite |
| Heading font | Playfair Display | check license and performance |
| UI font | Montserrat | check license and legibility |
| Logo | `Conceito OS` + symbol derived from C/light | final vector pending |
| Theme | Light first; prepare dark mode | |

> Colors are suggestions from the visual specification, **not** a certified color sample of the artwork.

## Candidate identity: "MídiaOS" direction (received 2026-12-01)

Beatriz sent a second identity package with 10 images (logo system, palette, typography, visual direction, product navigation, dashboard and the "mia." AI screens). **Status: decided 2026-12-01 (D-33 answer 2B, D-34 answer 3A), pending Beatriz's confirmation. Partly applied in code on 2026-12-02:** light and dark colour tokens in `web/static/css/app.css` (dark uses the petrol palette, per D-41 12d), the product name and wordmark, and the body font (Inter). **Not yet applied:** Plus Jakarta Sans for headings, self-hosted font files (D-15, DSG-012), and the logo vector (D-14).

### Candidate tokens

| Token | Value | Name in package | Intended use |
| --- | --- | --- | --- |
| `color.brand.petroleum` | `#103F49` | Azul Petróleo | Primary fill, sidebar, primary buttons |
| `color.brand.petrol-dark` | `#0E2F36` | Petrol Escuro | Dark surfaces, sidebar, dark-mode background |
| `color.brand.pink` | `#FF91B5` | Rosa Suave | Accent fill, highlights, icons on dark surfaces |
| `color.brand.teal-light` | `#DCE9E9` | Teal Claro | Card and panel fill |
| `color.background` | `#FAF9F6` | Off-white | Page background |
| Heading and UI font | Plus Jakarta Sans | Tipografia primária | Titles, highlights, brand communication |
| Body font | Inter | Tipografia de apoio | Interface and long text |

### Candidate contrast (WCAG 2.x, computed 2026-12-01)

| Foreground on background | Ratio | Verdict |
| --- | --- | --- |
| `petroleum` on `background` | 10.90:1 | Passes AA/AAA for text |
| `petrol-dark` on `background` | 13.49:1 | Passes AA/AAA for text |
| `petroleum` on `teal-light` | 9.23:1 | Passes AA/AAA for text |
| `off-white` on `petrol-dark` | 13.49:1 | Passes; use for text on dark surfaces |
| `pink` on `petrol-dark` | 6.74:1 | Passes AA for text and icons on dark surfaces |
| `petrol-dark` on `pink` | 6.74:1 | Passes; use for text on pink buttons |
| `pink` on `background` | 2.00:1 | **Fails** text (4.5:1) and non-text UI (3:1); fill and decoration only |
| `pink` on `teal-light` | 1.69:1 | **Fails**; decoration only |
| `teal-light` on `background` | < 1.2:1 | **Fails** as text; fill only |

Consequence (same rule as the approved direction): pink and teal-light MUST NOT be used as text, icon, link, focus ring or sole input border on the light background. Pink text is allowed only on the dark surface, and only where the pair above passes.

### Candidate logo system

- **Principal logo** (preferred use): symbol (two overlapping wave-like strokes in teal and petroleum with a pink dot) + wordmark `MídiaOS`.
- **Secondary logo** (typographic): `MídiaOS` wordmark only, for small or wide spaces.
- **Icon / monogram**: the symbol alone on a dark rounded square (app icon, favicon, interface).
- Final vector files are pending: **D-14** (human designer; the AI MUST NOT produce final logos, see BRD-010).

### Candidate brand essence

Words from the package: **tecnologia, estratégia, organização, clareza, produtividade, inteligência**. These are guidance for copy and tone; they are not requirements.

### Candidate visual direction

Interfaces are intuitive; cards and strategic metrics; modular components; consistent icons; organic and connected shapes; soft gradients (petroleum and pink over off-white). Dashboard figures in the package are **demo data** and MUST be labeled as demo when used in any build or presentation (see [SCR](screens.md) dashboard rules).

### Candidate rules

- **DSG-011** The candidate palette, fonts and logo system MUST NOT replace the reference tokens in code until D-33 and D-34 are decided.
- **DSG-012** If adopted, the new fonts MUST be self-hosted under the OFL licence (same rule as D-15).
- **DSG-013** Light and dark variants of the candidate palette MUST each pass the contrast table above before use; the dark variant uses `petrol-dark` as background.
- **DSG-014** Pink and teal-light MUST NOT carry meaning alone (status must also use text or an icon), per DSG-009.

## Contrast check (estimated, verify with a tool)

| Foreground on background | Ratio | Verdict |
| --- | --- | --- |
| `text` on `background` | ≈ 15.5:1 | Passes AA/AAA for text |
| `text` on `primary` | ≈ 9:1 | Passes AA/AAA (graphite text on lilac buttons is fine) |
| `primary` on `background` | ≈ 1.7:1 | **Fails** text (4.5:1) and non-text UI (3:1) |
| `accent` / `neutral` on `background` | < 1.5:1 | **Fails**; decorative fills only |

Consequence: lilac, nude pink and gray are **fill colors**. They MUST NOT be used as text, icon, link, focus-ring or sole input-border colors on the light background.

## Requirements

- **DSG-001** Centralized tokens (color, typography, spacing, radius, shadow) in a single place; components never use loose values.
- **DSG-002** Dark mode ships with the MVP (decided 2026-11-16, D-23, answer 10B). It follows the system setting through the colour tokens. The dark palette is a PROPOSAL until the designer confirms it; every text pair must meet WCAG AA 4.5:1 (checked by `apps/core/tests/test_theme_contrast.py`).
- **DSG-003** WCAG 2.2 AA contrast verified for every text/background and UI-component/background pair (target level: [NFR-010](../technical/non-functional.md)).
- **DSG-004** Accessible components: keyboard, visible focus, adequate touch targets, interaction states (hover, focus, active, disabled, error).
- **DSG-005** Every screen has empty, loading, success, recoverable-error and forbidden states.
- **DSG-006** Final guide to produce: SVG logo, typography, spacing, components, tokens, states, contrast.
- **DSG-007** Images in the PDF are visual references, not UI code.
- **DSG-010** The application uses grouped sidebar links with icons and active
  indicators, a quiet surface-colored header, a single icon theme switch and an
  account dropdown. The mobile bottom navigation has labeled icons and a selected
  background. The public introduction uses generous whitespace, lilac/pink fills,
  editorial serif accents (local Georgia fallback, no external font request) and
  an explicitly illustrative HTML product preview. Inputs use a stronger border
  token; muted text and accent actions have light and dark theme tokens. Existing
  role visibility and backend permissions remain authoritative (NAV-017, NAV-018).
- **DSG-008** Add a darker "strong" variant of the primary color for links, focus rings, active states and borders, reaching ≥ 4.5:1 on `background`. Value chosen by the designer. PROPOSAL, follows from the contrast check.
- **DSG-009** Semantic status colors (success, warning, error, info) with accessible contrast, never conveying meaning by color alone. PROPOSAL.
- **DSG-015** Internal CRUD screens use a shared visual language: a page header with grouped actions, readable-width forms with a distinct action footer, compact collapsible filter panels with an explicit reset action, bordered data-table containers that become labeled cards on phones, and dedicated workflow cards for board views. Existing permissions, filter URLs and server-side behavior remain authoritative.

## Visual reference

Evidence for DSG-010: the shared templates in `web/templates/components/` and
`base.html`, `web/static/css/app.css`, `web/static/js/app.js`, and
`apps/core/tests/test_public_site.py`. Contrast tests also cover muted text,
active navigation backgrounds, primary action text and input borders in both
themes. Local Chromium checks covered six viewport widths (360–1440 px), theme
persistence, account/logout, mobile menu/Escape and zero horizontal page overflow;
axe-core WCAG A/AA checks covered the public pages, dashboard, reports and account
at mobile/desktop widths in light/dark themes. This is not a screen-reader audit.

Evidence for DSG-015: the shared CRUD primitives in `web/static/css/app.css` and
the client, task, CRM, production, report, audit and team templates under
`web/templates/`. Django tests cover the unchanged filter and permission behavior;
the table card labels and form/filter layout are CSS-responsive at 760 px.

`Conceito_OS_Especificacao_Completa_Visual.pdf` (approved moodboard and wireframes) — not in this repository yet; suggested location: a folder under docs/ (not created yet).

## Open decisions

- D-15 Font licensing and loading (both fonts are published under the SIL Open Font License on Google Fonts; confirm and decide self-hosting).
- D-14 Final logo vector.
- D-23 Dark mode timing.
- D-32 Product name (Conceito OS or MídiaOS).
- D-33 Which visual identity is binding (approved lilac direction, MídiaOS candidate, or a separate agency brand).
- D-34 Font pair (Playfair Display + Montserrat, or Plus Jakarta Sans + Inter).
