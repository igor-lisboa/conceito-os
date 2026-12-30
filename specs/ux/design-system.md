---
id: dsg
status: draft
phase: MVP
version: 1.21
updated: 2026-12-30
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
| Logo | Pink tile with a dark M and the wordmark MídiaOS | final since 2026-12-30 (D-216, DSG-021) |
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

*Light theme changed 2026-12-29 (D-163, Igor: the light mode was too light to use): page background `#E8EFF0` (was `#FAF9F6`), panel fill `#D6E6E8`, accent fill `#C7DEE1`, borders `#AEC6CA`, input borders `#587479`, secondary text `#3F585D`, stronger shadows. Cards stay white. The dark theme did not change. PROPOSAL values, for the designer or Beatriz to confirm; every pair in `apps/core/tests/test_theme_contrast.py` passes. The ratios below that use the old background are history.*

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
- Final vector files are pending: **D-14** (human designer; the AI MUST NOT produce final logos, see BRD-010). *Superseded 2026-12-30 by D-216: the current logo is final, and this system is not used.*

### Candidate brand essence

Words from the package: **tecnologia, estratégia, organização, clareza, produtividade, inteligência**. These are guidance for copy and tone; they are not requirements.

### Candidate visual direction

Interfaces are intuitive; cards and strategic metrics; modular components; consistent icons; organic and connected shapes; soft gradients (petroleum and pink over off-white). Dashboard figures in the package are **demo data** and MUST be labeled as demo when used in any build or presentation (see [SCR](screens.md) dashboard rules).

### Candidate rules

- **DSG-011** The candidate palette, fonts and logo system MUST NOT replace the reference tokens in code until D-33 and D-34 are decided. *Not checked by a test: it is a rule for people.*
- **DSG-012** If adopted, the new fonts MUST be self-hosted under the OFL licence (same rule as D-15). *Not checked by a test: it applies only if new fonts are adopted (D-34).*
- **DSG-013** Light and dark variants of the candidate palette MUST each pass the contrast table above before use; the dark variant uses `petrol-dark` as background. *Not checked by a test: it applies only if the candidate palette is adopted (D-33).*
- **DSG-014** Pink and teal-light MUST NOT carry meaning alone (status must also use text or an icon), per DSG-009. *Not checked by a test: each stage and status is written beside its colour (DSG-016); reviewed by eye.*

## Contrast check (estimated, verify with a tool)

| Foreground on background | Ratio | Verdict |
| --- | --- | --- |
| `text` on `background` | ≈ 15.5:1 | Passes AA/AAA for text |
| `text` on `primary` | ≈ 9:1 | Passes AA/AAA (graphite text on lilac buttons is fine) |
| `primary` on `background` | ≈ 1.7:1 | **Fails** text (4.5:1) and non-text UI (3:1) |
| `accent` / `neutral` on `background` | < 1.5:1 | **Fails**; decorative fills only |

Consequence: lilac, nude pink and gray are **fill colors**. They MUST NOT be used as text, icon, link, focus-ring or sole input-border colors on the light background.

## Requirements

- **DSG-001** Centralized tokens (color, typography, spacing, radius, shadow) in a single place; components never use loose values. *Built 2026-12-30 for colours, text sizes, weights, corners, gaps and shadows; `apps/core/tests/test_design_tokens.py` fails on a loose value. Padding and margin are still written in each component.*
- **DSG-002** Dark mode ships with the MVP (decided 2026-11-16, D-23, answer 10B). It follows the system setting through the colour tokens. The dark palette is a PROPOSAL until the designer confirms it; every text pair must meet WCAG AA 4.5:1 (checked by `apps/core/tests/test_theme_contrast.py`).
- **DSG-003** WCAG 2.2 AA contrast verified for every text/background and UI-component/background pair (target level: [NFR-010](../technical/non-functional.md)).
- **DSG-004** Accessible components: keyboard, visible focus, adequate touch targets, interaction states (hover, focus, active, disabled, error).
- **DSG-005** Every screen has empty, loading, success, recoverable-error and forbidden states. *Not checked by a test: the rule is SCR-001 in [screens](screens.md).*
- **DSG-006** Final guide to produce: SVG logo, typography, spacing, components, tokens, states, contrast. *Built 2026-12-30 as a page (DSG-022). The logo is `web/static/img/icon.svg`, final since D-216.*
- **DSG-007** Images in the PDF are visual references, not UI code. *Not checked by a test: it is a rule for people.*
- **DSG-010** The application uses grouped sidebar links with icons and active
  indicators, a quiet surface-colored header, a theme switch (in the person menu since NAV-028) and an
  account dropdown. The mobile bottom navigation has labeled icons and a selected
  background. The public introduction uses generous whitespace, lilac/pink fills,
  editorial serif accents (local Georgia fallback, no external font request) and
  an explicitly illustrative HTML product preview. Inputs use a stronger border
  token; muted text and accent actions have light and dark theme tokens. Existing
  role visibility and backend permissions remain authoritative (NAV-017, NAV-018).
- **DSG-008** Add a darker "strong" variant of the primary color for links, focus rings, active states and borders, reaching ≥ 4.5:1 on `background`. Value chosen by the designer. PROPOSAL, follows from the contrast check.
- **DSG-009** Semantic status colors (success, warning, error, info) with accessible contrast, never conveying meaning by color alone. PROPOSAL.
- **DSG-015** Internal CRUD screens use a shared visual language: a page header with grouped actions, readable-width forms with a distinct action footer, compact collapsible filter panels with an explicit reset action, bordered data-table containers that become labeled cards on phones, and dedicated workflow cards for board views. Existing permissions, filter URLs and server-side behavior remain authoritative.

## Stage and tag colours (SocialMind simplification, 2026-12-15)

Decided 2026-12-15: one colour per stage, the same on the board, calendar, badges and legend, always with the text label (plan section 2, accepted with D-52; D-54, D-72; [plan](../planning/simplification-socialmind.md)). **Our colours, not SocialMind's.** Pending Beatriz's confirmation. Not built.

Changed 2026-12-15 by D-84 (answers 11A, 12A, 14A, Igor Lisboa): **one shared colour for all work columns, one colour per rule column**, Publicado moved to a dark blue so it no longer looks like Aprovado, and dark-theme values derived by Claude for the designer to approve or change (DLV-004). A failed publication is shown in Ajuste with Ajuste's colour (D-85), so there is no separate "Failed" colour on the board.

The tokens are the existing `--status-*` in `web/static/css/app.css` (today used by the calendar, CAL-013); only `--status-published` changes value. No brand colour is added. The brand pink, teal-light, lilac, nude pink and gray stay fills only (DSG-014, contrast tables above).

| Board column (kind) | Token | Light | On `#ffffff` | Dark (PROPOSAL) | On `#103f49` |
| --- | --- | --- | --- | --- | --- |
| Every work column: Cronograma, Revisão de copy, Copy aprovada, Gravação, Edição, Design, Revisão, and columns the agency adds | `--status-production` | `#3f7f8f` | 4.5:1 | `#5fb8c8` | 5.0:1 |
| Aprovação (client approval) | `--status-client` | `#d9557f` | 3.8:1 | `#f59ad8` | 5.7:1 |
| Ajuste (adjustment), including "Publishing failed" (D-85) | `--status-changes` (and `--status-failed`, same value) | `#8a1c3a` | 9.1:1 | `#ff8a8a` | 5.1:1 |
| Aprovado (approved) | `--status-approved` | `#2f7d5b` | 5.0:1 | `#6fd19f` | 6.2:1 |
| Programado (scheduled) | `--status-scheduled` | `#a86b10` | 4.4:1 | `#f0b45a` | 6.2:1 |
| Publicado (published) | `--status-published` | `#2b5bb5` (was `#1f6b4f`) | 6.4:1 | `#9db8f5` | 5.8:1 |
| Unset | `--status-draft` | `#7d9296` | 3.3:1 | `#a9bcc0` | 5.8:1 |

| Agenda tag | Token | Light | Dark (PROPOSAL) | On `#103f49` |
| --- | --- | --- | --- | --- |
| Planejamento (`planning`) | `--status-planned` | `#103f49` | `#d6eef2` | 9.5:1 |
| Arte (`art`) | `--status-review` | `#6b5aa8` | `#b9a8f0` | 5.4:1 |
| Captação (`capture`) | `--status-production` | `#3f7f8f` | `#5fb8c8` | 5.0:1 |
| Edição (`editing`) | `--status-draft` | `#7d9296` | `#a9bcc0` | 5.8:1 |
| Aprovação (`approval`) | `--status-client` | `#d9557f` | `#f59ad8` | 5.7:1 |
| Programação (`scheduling`) | `--status-scheduled` | `#a86b10` | `#f0b45a` | 6.2:1 |

Ratios computed 2026-12-15 with the WCAG 2.x formula against the card surface of each theme (`#ffffff` light, `#103f49` dark). All pass 3:1 for non-text UI. Done, open and overdue tasks use the same values as approved, planned and changes. In the dark theme, Aprovação (magenta) and Ajuste (coral red) are kept apart by hue; Aprovado (green) and Publicado (blue) likewise. The text label is always shown, so colour is never the only cue (DSG-014).

Approved by Beatriz on 2026-12-16 (D-90, answers 1A, 2A, 3A): the light Publicado blue `#2b5bb5` and the dark values above are in `web/static/css/app.css`. The work columns Planned, In production and Internal review share one colour.

- **DSG-016** Each board column MUST have one colour token, used the same on the board, calendar chips ([CAL-015](../modules/calendar-seasonal.md)), dashboard counters, badges and legend, and MUST always show its text label next to the colour (DSG-014). The colour follows the column's kind, so a renamed column keeps its colour, and all work columns share one colour (D-84). Mapping: the table above; the designer approves the dark values and the Publicado blue. *Built on every surface 2026-12-29: a strip on top of each board column, calendar chips and legend, the dashboard counters of one stage, and a dot in the stage badges. One source: `apps/production/stage_look.py`; test `BoardAndCalendarColoursTests`.*
- **DSG-017** Each of the six agenda tags MUST have one colour token, shown with the tag's name ([CAL-023](../modules/calendar-seasonal.md)). Mapping: the table above; the designer approves the dark values.
- **DSG-018** Stage and tag colours MUST be tokens with light and dark values, and each MUST reach 3:1 against the card surface in both themes before release (DSG-003). Brand pink, teal-light, lilac, nude pink and gray MUST NOT be used as a stage or tag colour.
- **DSG-019** The main action of a page is pink (`--color-strong`, `#ff91b5`) with petrol text (`--color-on-strong`, `#0e2f36`, 6.74:1), in both themes. Pink stays a fill, never text or a sole border (DSG-001). (D-181, Igor 2026-12-29.) *Built 2026-12-29: `apps/core/tests/test_theme_contrast.py`.*
- **DSG-020** Shared parts: one filter panel (`filter_bar.html`), one period control with arrows (`period_nav.html`), one searchable picker (`picker.js`), one field layout (`field.html`) and choice chips. A new page MUST use them instead of its own version. Forms and their page titles share one left edge. (D-187.) *Built 2026-12-29.*
- **DSG-021** The brand in the product is the pink tile with a dark M and the wordmark MídiaOS, with no tagline (D-195, Igor). Public pages use the interface font only, no text under 12 px, and a petrol band at the top in both themes. Every page of access (sign-in, code, password, activation, link states, 403, 404 and no organization) uses one card, `web/templates/components/access_page.html`. PROPOSAL for the layout. *Built 2026-12-29. Evidence: `apps/core/tests/test_access_pages.py`.*
- **DSG-022** The design guide is a page of the product, `/design/`, for the platform administrator only. It reads the tokens from the stylesheet in use and shows the shared components in their states, so it cannot differ from the product. Text sizes are in `rem`, so the browser's own text size counts. (DLV-215, D-209.) *Built 2026-12-30: `apps/core/design_guide.py`, `apps/core/design_tokens.py`.*
- **DSG-023** A table MUST follow the room it has, not the width of the screen. With 760 px or less it turns into rows with the name on top and each value under its label, side by side; on a phone, one value per line. Above that, a column is never narrower than its longest word. *Built 2026-12-30 (D-219, Igor):* `web/static/css/app.css`; every page of every role checked at 375, 1024 and 1280 px with `scripts/audit/ux_audit.py`.
- **DSG-024** On a phone, tabs and view switches MUST wrap, so none hides past the edge without a sign. In a page header, the buttons take a line of their own before the title is squeezed. The bar of a form that is not a card stays inside the width of its cards. (D-219, from the review of 2026-12-30; checked on photos of a phone and of a 1024 px notebook.)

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

Evidence for DSG-001, DSG-004, DSG-006 and DSG-022: `apps/core/tests/test_design_tokens.py`, `apps/core/tests/test_theme_contrast.py`. 25 pages photographed before and after the tokens on a laptop and an emulated phone (2026-12-30): no page changed height by more than 5 px.

## Shared components (UI patterns, 2026-12-28)

Built as Django includes in `web/templates/components/`. Use them instead of new markup, so every list and form looks and behaves the same on desktop, tablet and phone.

- **Filter bar** (`components/filter_bar.html`, NAV-014): one collapsible card above a list. Collapsed by default and open when a filter is set; `always_open` for filter-first pages. Fields in a responsive grid (one column on phones), the actions on the last row, "Clear filters" shown only when a filter is set. Hidden fields stay in the form, so the URL keeps them. Used on: audit log, approvals, content list.
- **Field** (`components/field.html`): label, control, help text and errors, one shape for every form and filter.
- **Button** (`components/button.html`): `primary` or `secondary`, normal or small, as a link (`href`) or a submit button. On phones, the filter actions are full width.
- **Empty state** (`components/empty_state.html`): an icon, one heading and an optional next step.

Loading rule (proposal, open in D-159): a list loads at once when a sensible default exists; a list that would show the whole organization or sensitive records waits for a filter (filter-first, the audit log today).

## Open decisions

- D-15 Font licensing and loading (both fonts are published under the SIL Open Font License on Google Fonts; confirm and decide self-hosting).
- D-14 Final logo vector: closed 2026-12-30 by D-216.
- D-23 Dark mode timing.
- D-32 Product name (Conceito OS or MídiaOS).
- D-33 Which visual identity is binding (approved lilac direction, MídiaOS candidate, or a separate agency brand).
- D-34 Font pair (Playfair Display + Montserrat, or Plus Jakarta Sans + Inter).
- SocialMind simplification decided 2026-12-15: D-52 layout patterns (stage colours), D-54 board columns, D-72 agenda tags ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation. Colours decided by D-84 (2026-12-15); the designer approves the dark values and the Publicado blue (DLV-004).

## Long lists: paging (Igor, 2026-12-28)

A list that can grow past one screen is paged, so a big client sees all of its information. Lists on a record page each have their own page parameter (`content_page`, `people_page`, `library_page`, `links_page`, `access_page`) and ten rows a page; section lists use twenty (`apps/core/pagination.py`: `PAGE_SIZE`, `LIST_PAGE_SIZE`, `paged()`). The shared component is `web/templates/components/pagination.html`. Totals and counters always come from the whole list, never the page. Paged: the client list, client record sub-lists, content list, team, proposals, deleted tasks, finance entries, boosts, the approvals columns and list, the content board and the CRM board (each column pages on its own parameter, `<stage>_page` or `col_<id>_page`, so a move or a page change in one column leaves the others), the client review page (`page`, ten posts a page), and today's posts and tasks on the home dashboard (`posts_page`, `tasks_page`, twenty a page). Claude's calls, to confirm: the calendar view of the review page groups the posts of the page shown, so a day that continues on the next page repeats its heading; the home list of the coming days and the month-folded columns of the content board stay whole. The audit log keeps its five events a page (UXC-10, AUTH-020), a rule Igor has not changed.
