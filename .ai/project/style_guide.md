---
type: Style Guide
title: UI Style Guide
description: Design system, tokens, components, accessibility and rules every future UI change must follow.
tags: [design, ui, css, style-guide, accessibility]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-24T02:55:00Z
---

# UI Style Guide

How the app looks and how new UI must be built. All styling lives in
`app/static/css/app.css` (tokens + components) and templates under
`app/templates/`; no external fonts, icon packs, CDNs or remote images.

The look is **planar**: separation comes from tonal planes and solid offset
blocks, never blur, gradients or soft shadows.

## Design principles

1. **Mobile-first training tool** — big thumb-friendly controls (≥44px),
   bottom tab bar on phones, readable numbers everywhere.
2. **One clear primary action per screen** — yellow button = primary;
   everything else is secondary/ghost/icon.
3. **Planar, near-black, yellow** — near-black page (`#0f0f0f`) or off-white
   paper (`#f5f4ef`) with borderless tonal planes, squared 2–6px corners,
   hard offset blocks (no blur) and one safety-yellow accent (`#ffd60a`).
   Yellow is loud: primary buttons, active nav, chips, key numbers, progress
   bars and focus ring. Bold training data, calm surfaces: timers, weights,
   reps and volumes use `font-variant-numeric: tabular-nums` and strong weights.
4. **Uppercase micro-labels, tight headings** — labels, section headings,
   nav, buttons, chips, table heads and eyebrows are uppercase micro text;
   page titles are sentence case with tight letter-spacing.
5. **Show, don't hide** — exercise previews in search pickers, "Last time"
   values, PR tiles, rest timer and completion states are visible at a glance.
6. **Offline-safe assets** — system font stack, inline SVG icons
   (`_icons.html` macros), generated PNG/SVG icons shipped in `app/static/`.
7. **Accessible by default** — keyboard reachable, visible focus, AA contrast,
   labels/aria, reduced motion, no colour-only meaning.

## Design tokens

Defined in `:root` (light), `:root[data-theme="dark"]` and
`@media (prefers-color-scheme: dark) :root:not([data-theme="light"])`; a manual
theme toggle sets `data-theme` on `<html>` and persists `muscle-memory-theme` in
`localStorage`.

| Token group | Tokens |
|---|---|
| Palette | `--bg`, `--bg-elevated`, `--panel`, `--panel-2`, `--field-bg`, `--ink`, `--ink-2`, `--muted`, `--line`, `--line-strong`, `--accent`, `--accent-strong`, `--accent-text`, `--accent-soft`, `--on-accent`, `--success`, `--success-soft`, `--danger`, `--danger-soft`, `--focus`, `--overlay`, `--block` |
| Light values | bg `#f5f4ef` (paper), panel `#ffffff`, panel-2 `#ece9e0`, field `#f0ede5`, ink `#111111`, muted `#6b6b63`, line `#d9d5c9`/`#b8b3a4`, accent `#ffd60a` (strong `#ffe14a`), accent-text `#7a5c00`, on-accent `#111111`, block `#111111` |
| Dark values | bg `#0f0f0f`, panel `#191919`, panel-2 `#232323`, field `#141414`, ink `#f2f2ee`, muted `#a1a19a`, line `#2b2b2b`/`#3d3d3d`, accent `#ffd60a` (strong `#ffe14a`), accent-text `#ffd60a`, on-accent `#111111`, block `#000000` |
| Semantics | success `#1c7a3d`/`#79d67f`, danger `#b3261e`/`#ff6b6b`, focus ring `#111111`/`#ffd60a` |
| Accent usage | `--accent` for **fills** (buttons, active nav, bars, dots) with `--on-accent` text; `--accent-text` for **text and icons** on planes (yellow dark / dark amber light — yellow text on white fails contrast) |
| Spacing | `--space-1..6` = 4 / 8 / 12 / 16 / 24 / 32px |
| Radii | `--radius-sm` 2, `--radius` 4, `--radius-lg` 6, `--radius-pill` 4 (squared chips) |
| Elevation | Hard offset blocks, never blur: `--shadow-sm` `2px 2px 0 var(--block)`, `--shadow-md` `4px 4px 0 var(--block)`, `--shadow-lg` `6px 6px 0 var(--block)` |
| Type | `--font-sans` system stack; `--text-xs` .78rem, `--text-sm` .86rem, `--text-base` .96rem, `--text-lg` 1.08rem, `--text-xl` 1.3rem, `--text-2xl` 1.75rem, `--text-3xl` clamp(1.9rem, 4.6vw, 2.7rem); uppercase micro-labels, tight heading tracking, bold tabular numerals |
| Motion | `--dur-fast` 120ms, `--dur` 180ms, `--ease` cubic-bezier(.2,.7,.3,1) |

No `backdrop-filter`, `blur()`, `radial-gradient` or `linear-gradient` anywhere;
use flat planes, `--accent-soft` tints and hard offset blocks.

## Components

| Component | Classes / hooks | Rules |
|---|---|---|
| Shell header | `.topbar`, `.topbar-inner`, `.brand`, `.nav a(.active)`, `.icon-btn`, `#theme-toggle`, `.who`, `.logout-form`, `.mobile-hide` | Sticky, opaque `--bg` (no blur, no border); brand mark is a yellow tile with dark glyph + offset; nav is uppercase micro, active = yellow fill with `--on-accent` text + sm offset; theme toggle on `data-theme`; header icon buttons are 44×44px. On phones (≤620px) the username, theme toggle and logout are hidden (header keeps brand + Programs + Settings icons); theme and logout live in Settings (`.account-panel`); `.mobile-hide` hides page-head links that duplicate the tab bar; `.foot` is hidden ≤760px. |
| Mobile nav | `.tabbar` (≤760px), `body[data-tabbar="hidden"]` | Fixed bottom, opaque `--bg-elevated`, 5 items (Home, Exercises, Plans, History, Progress), safe-area padding; active = yellow fill; body has bottom padding on phones and `min-height: 100dvh`. Focus mode (`data-tabbar="hidden"` on `<body>`, set by active workouts) hides the tab bar and drops the body padding; `.tabbar` stays in the DOM on other pages. |
| Buttons | `.button` (primary), `.secondary`, `.ghost`, `.danger`, `.success`, `.tiny`, `.mini`, `.icon-btn` | Borderless, uppercase micro, min-height 44px (tiny 34, mini 32 on desktop; 44px on phones ≤620px); primary = yellow fill + dark text + md offset, presses into sm offset; secondary = `--panel-2` plane; ghost = no offset, accent-soft hover; inline SVG icons via `icon()` macro; never raw `<button>` without a variant. |
| Form controls | Global `input`, `select`, `textarea`, `input[type=checkbox]`; `.field-label`, `.mini-field`, `.search-field`, `.check`, `.field-tag` | **Every** control uses tokens: borderless filled `--field-bg`, 4px radius, ≥44px (mini 38–40px on desktop, 44px on phones ≤620px), hover `--panel-2`, focus 2px `--focus` outline, disabled opacity, `aria-invalid="true"` inset 2px danger ring, placeholder muted; labels uppercase micro. Selects get a CSS data-URI chevron; checkboxes are custom 22px squared yellow with dark check + offset; number inputs use bold tabular numerals and hide spinners; search inputs sit in `.search-field` with a leading icon. No browser-default unstyled controls anywhere. |
| Cards | `.card`, `.card-wrap`, `.card-media`, `.card-body`, `.card:hover`, `.exercise-card` | Borderless panel plane, 6px radius, md offset → lg offset + `--panel-2` hover; no lift/zoom; preview button sits under the card (not nested inside the link). |
| Chips/badges | `.chips`, `.badge`, `.badge.accent` | Squared (4px), uppercase micro, `--panel-2` plane; accent variant = accent-soft fill + `--accent-text`. |
| Panels | `.panel`, `.stack`, `.section-head` | Main content planes: borderless, 6px radius, 1rem padding, md offset; `h2` is uppercase accent-text micro with `icon()` + text. |
| Stats | `.stats`, `.stat-icon`, `.pr-stats` | Tile grid, squared accent-soft icon chip, 1.7rem weight-800 tabular number, uppercase micro muted label; tiles use md offset. On phones (≤620px) `.stats` stays 2 columns with tighter padding, smaller numbers and hidden `.stat-icon`. |
| Plans/history cards | `.plan-list`, `.plan-card`, `.plan-card-main`, `.plan-icon`, `.plan-title` | Borderless panel + md offset; icon chip accent-soft square; hover `--panel-2` + lg offset. |
| Exercise set rows | `.set-editor`, `.set-row`, `.set-number`, `.mini-field`, `.set-head`, `.done-check`, `.workout-set-row`, `.plan-set-row`, `.set-more` | **Flat** (no offset blocks) dense rows: tonal rows, hairline `--line` separators; set-number is a 26px square `--panel-2` chip, done = success fill with `--on-accent` and `--success-soft` row; superset/drop type accents use a 3px accent left bar. Plan editor: compact flex wrap fields. Workout: 7-col grid on desktop. Secondary set controls (type select, duplicate/move/delete, copy set, plan per-side checkbox) live in a per-set `<details class="set-more">` "Options" disclosure whose summary shows the `.set-type-badge` / `.per-side-badge` when non-normal/per-side; on phones (≤620px) set rows stack their own layout: workout = equal field grid (`num weight reps rpe` / `num done save save`), plan editor = three fields per line + right-aligned Save, `.field-dash` hides (labels say min/max), previous values appear as input placeholders (`.per-set-previous` hidden), and all set-row controls and summaries are 44px tall. |
| Exercise preview | `.picker-item`, `.picker-main`, `.picker-thumb`, `.picker-info`, `.cue-snippet`, `.exercise-preview` (`<details>`), `.preview-content`, `.preview-media`, `.picker-add` | Search results (plan editor, active workout) show thumbnail, name, chips, one-line cue, collapsible preview with media gallery (≤120px thumbs), full cues, mistakes and "Open exercise page"; Add button posts `exercise_id`. On phones the picker is compact: 56×40 thumb, chips and cue snippet hidden, Add button inline. |
| Quick preview dialog | `#preview-dialog`, `.preview-dialog`, `[data-preview-title]`, `[data-preview-body]`, `[data-preview-close]`, `[data-preview-exercise]` | Catalogue result buttons open the `<dialog>` and fetch `/api/exercises/<id>` to render media, chips, cues and mistakes; borderless dialog with lg offset, flat `--overlay` backdrop (no blur); close via button, backdrop or Escape; no-JS falls back to the card link. |
| Banner / callouts | `.banner`, `.eyebrow`, `.link` | Active workout and status callouts use a flat accent-soft plane + md offset; `.eyebrow` = uppercase accent-text label with icon; offline banner = accent-soft strip. |
| Rest timer | `#rest-timer`, `.rest-timer`, `.rest-progress`, `#rest-progress-bar`, `#rest-remaining`, `#rest-add`, `#rest-skip` | Sticky bottom panel with lg offset and flat yellow progress bar; JS persists end/total in `localStorage` (`muscle-memory-rest`); on phones (≤760px) it sits above the tab bar with `env(safe-area-inset-bottom)`, and below the safe area in focus mode. |
| Empty states | `.empty-state`, `.empty-state.inline` | Icon + title + one-line explanation + action button. |
| Preview/dialog/overlays | `.preview-dialog`, `::backdrop`, `.details-panel`, `.mini-details`, `.replace-box` | Flat `--overlay` backdrop (no blur), sticky dialog header, borderless dialog with lg offset; dialog heights use `dvh` and action bars include `env(safe-area-inset-bottom)`. |
| Charts | `.chart[data-chart]`, `.chart-svg`, `.chart-grid`, `.chart-line`, `.chart-area`, `.chart-dot`, `.chart-axis-label` | Dependency-free SVG rendered by `charts.js` from inline JSON; yellow line/dot (`--accent`), flat accent-soft area, muted grid/axis labels (single accent); empty state text. |
| Calendar | `.calendar`, `.calendar-head`, `.calendar-day` (links), `.has-workout`, `.has-planned`, `.today`, `.selected`, `.day-dot`, `.day-plan-dot`, `.day-details` | 7-col month grid (Monday first); borderless panel day tiles, radius 2, min-height 44px (2px gap on phones so cells are ≥44px wide); workout = accent-soft + accent-text; planned = inset 2px accent; today = inset 2px `--focus`; selected outline; day details panel with workout/planned rows + Start/View/Skipped. |
| Progress widgets | `.goal-bar`, `.bar-list`, `.bar-row`, `.bar-track`, `.bar-value`, `.record-list`, `.record-row`, `.chart-controls`, period select | Flat yellow weekly goal and muscle bars on `--panel-2` tracks, record rows, period selector and insight columns; chart selector uses shared select/button styling. |
| Onboarding | `.page-head` + `.panel.stack` form, `welcome.html` | First-run quick setup using shared field grid, metric note and Start/Skip buttons (Skip uses `formnovalidate`). |
| Settings | `.settings-grid`, `.switches`, `.measure-form`, `.pr-banner`, `.offline-banner`, `.error-banner`, `.account-panel` | Auto-fit field grids; custom checkboxes for switches; PR banner = success-soft plane; error banner = danger-soft plane + inset danger ring; `.account-panel` shows the signed-in user with a Log out POST form and keeps `localStorage` theme in sync with the Settings theme select. |
| Copy/group actions | `.group-actions`, `.exercise-menu`, `.copy-box`, `.set-more`, `.ex-notes`, `.mini-details` | Exercise header actions (Superset/Leave/Group move/Duplicate/Remove) live in `<details class="exercise-menu">` ("Actions") so headers stay compact; `.set-more` ("Options") holds per-set tools and `.copy-box` with target `<select>` + Copy button; notes/rest editor uses shared textarea/input styling and `.ex-notes` flex field. |
| History filters | `.filters.panel`, `.filters-more`, `.filters-extra` | Shared filter bars (catalogue, history) keep search + Filter visible and collapse selects/checks/date fields into `<details class="filters-more">` (open when filters are active); catalogue summary shows an active-filter count badge; clear link when active; empty-filter state. |
| Measurement edit rows | `.measurements-table`, `.measure-detail-row` | Summary row + full-width disclosure containing all-field edit form (`measure-form`); chart metric select in chart header. |
| Picker suggestions | `h3` + `.picker-list` sections | Favorites and Recent sections above/in search pickers using the shared `picker_preview` macro. |
| Program grid | `.program-days`, `.program-day`, `.day-edit`, `.scheduled`, `.done`, `.skipped`, weekday checkboxes | Auto-fill cards per week; borderless `--bg-elevated` tiles; scheduled = inset 2px accent ring; header, badge and View routine/Start visible, routine select + label + Save day + reschedule/skip inside `<details class="day-edit">`; skipped muted. |
| Media | `.media`, `.media-card`, `.media-card.diagram`, `.thumb` | Photo/diagram cards with 3:2 contain images on white media frames; panel card + md offset; diagram caption uses accent-text. |
| Tables | `.sets`, `.sets.compact`, `.table-wrap` | **Flat** rows: muted uppercase micro header, bold tabular numerals, hairline `--line` row rules, 40% label column (auto for compact); scrollable tables (measurements, finished-workout sets) sit in `.table-wrap`, and the finished-workout table only renders the columns relevant to the exercise `tracking`. |

## Page patterns

- **Home**: `.hero` flat panel (copy + orbit art/pills, stack on mobile;
  secondary hero links, install hint hidden with `.mobile-hide` on phones),
  active-workout `.banner`, `.stats` (2-col compact on phones), "Your plans",
  "Start here" grid.
- **Catalogue**: `.page-head`, `.panel.filters` flex bar with collapsed
  `.filters-more` (`.filters-extra` grid; single column ≤560px), `.result-meta`,
  `.grid.exercise-grid` with `.card-wrap` (card + preview button; 2-column
  compact cards ≤620px), `.empty-state`.
- **Exercise detail**: `.page-head.exercise-header` with chips + add-to-plan
  buttons, `.media` gallery (diagram last), `.detail-grid` (cues/mistakes),
  `.panel` sections (sets, ladders, history + `.pr-stats`, add-to-plan, meta).
- **Plan editor**: `.page-head`, `.actions` (Start + `<details
  class="plan-menu">` for duplicate/delete), `<details class="details-panel">`
  for rename/notes, exercise `.panel.plan-exercise` cards (data hook
  `data-plan-exercise`), `.exercise-menu`, `.set-editor` with `.set-more`,
  `.add-set` disclosure, `.add-exercise-panel` with `.picker-list`.
- **Active workout**: focus mode (`data-tabbar="hidden"`), sticky
  `.workout-header` (elapsed `.timer`, Finish/Discard), refresh-safe
  `#rest-timer`, exercise cards (`data-workout-exercise`, `data-rest`),
  `.exercise-menu`, "Last time" `.previous` pill, `.set-list` with `.set-more`,
  `.add-set` disclosure, `.replace-box`, add exercise picker, collapsed
  `<details class="panel details-panel calculator-panel">`; finished workouts
  show `.stats` summary and read-only table (no editable inputs).
- **Progress**: page-head (Settings hidden on phones), compact `.stats`,
  goal/insight/chart panels, calendar, month workout list in `<details
  class="month-list">`, muscle/PR grid.
- **Plans / History**: `.plan-list` cards; starter plans in `<details
  class="starter-plans">` (open when no plans); history `.filters-more`;
  active workout banner; empty states.
- **Delete confirmation**: `base.html` renders one shared
  `<dialog id="confirm-dialog" class="confirm-dialog">` (title, message, ghost
  Cancel with autofocus, danger Confirm; Esc/backdrop cancel). Every delete
  form and `formaction` delete button carries `data-confirm="…"` (+ optional
  `data-confirm-title`); `app.js` intercepts the submit, opens the dialog and
  re-submits via `requestSubmit(submitter)` only after Confirm. No-JS forms
  submit without the dialog (progressive enhancement; server-side CSRF and
  POST-only remain).
- **Login / setup**: plain base shell without app nav or tab bar; one
  `.panel.stack.auth-panel` (max 420px) with `.page-head`, optional
  `.banner.error-banner`, labelled username/password fields and one primary
  button.
- **Family accounts (`/users`, admin)**: `.page-head`, "Add a member"
  `.panel.stack` (`.settings-grid` fields + admin checkbox), then a
  `.panel.stack` with `.user-list` / `.user-row` rows: `.user-summary` (name +
  badge), `<details class="copy-box">` password reset form and a delete form
  with a required confirmation checkbox. The header shows the logged-in
  username (`.who`) and a small ghost "Log out" form.

## Phone and iOS rules

- **Viewport** — `body` uses `min-height: 100vh` then `100dvh`; dialogs use
  `dvh`-based max heights.
- **Safe areas** — `viewport-fit=cover` is set; the tab bar, standalone topbar,
  rest timer and dialog action bars include `env(safe-area-inset-bottom)` /
  `env(safe-area-inset-top)`.
- **Declutter with disclosures** — secondary/exercise/set/filter/program-day
  actions use native `<details>` (no JS); primary actions stay visible.
- **Touch** — `@media (hover: none)` neutralises hover backgrounds/shadows so
  styles do not stick after a tap; phone targets stay ≥44px.
- **Compact phone chrome** — header shows brand + Programs + Settings icons
  (theme/logout live in Settings); footer hidden; active workouts hide the tab
  bar via `body[data-tabbar="hidden"]`; duplicate page links use
  `.mobile-hide`.

## Accessibility checklist

- Text and controls meet WCAG AA contrast in both themes.
- **Yellow is a fill, not light text**: on light planes use `--accent-text`
  (dark amber) for accent text/icons; yellow fills always pair with
  `--on-accent` dark text. On dark, `--accent-text` equals `--accent`.
- Every interactive element has `:focus-visible` (2px `--focus` outline;
  yellow in dark, black in light).
- Touch targets ≥44px: header `.icon-btn` and calendar days are 44px everywhere; on phones (≤620px) `.tiny`/`.mini`/`.icon-btn` buttons, `.preview-btn`, `summary` toggles and compact set-row/chart/copy-box fields are raised to 44px. Text links inside cards keep their surrounding whitespace (no extra padding).
- Inputs have labels or `aria-label`; icons are `aria-hidden` decorative
  except icon-only buttons, which need `aria-label` + `title`.
- Rest timer / elapsed time updates are text (tabular numerals); avoid
  flashing; respect `prefers-reduced-motion` (global rule).
- Checkbox state is not colour-only (check glyph); completed sets also change
  background and set-number.
- Semantics: one `<h1>` per page, `<header>/<nav>/<main>/<footer>`, forms use
  POST for mutations.

## Copy conventions

- Sentence case for content titles; buttons/nav/labels are uppercase via CSS
  (`text-transform: uppercase`), never in the template copy: "Start workout",
  "Finish workout", "Add set", "Create plan", "Resume workout".
- Units: `kg` (blank weight = bodyweight), `reps`, `RPE` 1–10, rest in seconds.
- "Plan" in the UI = routine; "History" = finished workouts.
- Dates `YYYY-MM-DD`; durations `Xm Ys`; volumes rounded to 1 decimal.
- Empty states always explain what is missing and offer the next action.

## Rules for future UI work

1. **Read this guide first** and reuse tokens/components — no one-off colours,
   font sizes, radii or shadows; add a token only if the design system needs
   one, and update this guide in the same change. Keep it planar: no blur, no
   gradients, no soft shadows; use tonal planes, `--accent-soft` tints and the
   hard `--shadow-*` offset blocks. Use `--accent` for fills and
   `--accent-text` for text/icons on planes.
2. **Every new input/select/textarea/checkbox uses the shared control styling**
   (`.field-label`/`.mini-field`/`.search-field`/`.check`); never rely on
   browser defaults.
3. **Use the shared JS helpers**: plain fetch + JSON for logging writes (online-only, alert on network failure), `charts.js` for charts (no chart libraries), `display_weight`/`display_volume` Jinja filters for kg display (metric-only app; weights kg, circumferences cm), `icon()` macros for icons. Keep set/logging hooks (`data-set-id`, `form="set-form-…"`, `name="weight"/"reps"/"duration_seconds"/"distance_m"/"set_type"`).
4. **Exercise search surfaces must show a preview** (thumbnail, chips, cue
   snippet, expandable preview/dialog with media + cues/mistakes and the
   relevant action) — reuse `_exercise_preview.html` (pickers) or the
   `data-preview-exercise` + `#preview-dialog` pattern (catalogue).
5. **Use inline SVG icons from `_icons.html`**; no external icon fonts or
   images and no third-party hosts.
6. **Keep existing test/JS hooks**: nav `href`s, `data-plan-exercise`,
   `data-workout-exercise`, `data-set-id`, `data-rest`, `data-preview-exercise`,
   `#preview-dialog`, `#theme-toggle`, `name="weight"` / `name="reps"` /
   `name="completed"` / `name="exercise_id"`, `#rest-timer`, and the no-JS form
   fallbacks.
7. **Verify visually**: run `uv run pytest`, seed a temp DB if needed, and
   check desktop (≈1200px) and mobile (390px) screenshots in light and dark
   before finishing; ensure no horizontal overflow on mobile.
8. **Document**: update this style guide, [`architecture.md`](/project/architecture.md)
   (if templates/JS/routes change), [`features.md`](/project/features.md) when
   behaviour changes, and add a [log](/log.md) entry.
