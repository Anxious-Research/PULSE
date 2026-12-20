# PULSE Visual Design Language — "Quiet Signal" v1

Status: **V0 (tokens, default theme, contrast tests) implemented; V1–V3 in progress**
Baseline: `apps/desktop/DESIGN.md`, `src/styles.css`, `src/themes/*` @ `45f7178d`
Companions: [02-ux.md](./02-ux.md) (IA, screens, interaction), [01-architecture.md](./01-architecture.md)

This document defines a **new visual language** for PULSE: color, typography, space,
shape, elevation, iconography, motion, brand motif, data visualization, and the component
visual contract that implements it. It replaces the current "GitHub chrome + VS Code
theme variables" look as the default while keeping user themes and the existing
`--ui-*` token bridge working.

The visual idea in one line: **PULSE is a quiet instrument; attention is the only thing
that glows.** Most of the screen is calm, neutral and flat; colour and light are reserved
for state, action, and live activity.

---

## 1. Why a new visual language

Current foundation (`apps/desktop/src/themes/presets.ts`, `src/styles.css`, `DESIGN.md`):

- The default `pulse` theme is explicitly "GitHub chrome, PULSE blue accent"; the token
  layer is a VS Code-style theme bridge (`--theme-primary/midground`, `--ui-base` mixes)
  with 12 presets (GitHub, Catppuccin, Everforest, Solarized, Midnight, Cyberpunk, …).
- Visual decisions are spread across a ~2,000-line `styles.css`, theme presets, and
  per-component Tailwind mixes. There is no single owner for visual tone: status, brand
  and semantics all borrow the same accent variable (`--ui-accent`), so "live activity"
  looks the same as "selected row" or "primary button".
- Identity is under-expressed: the orb is the most distinctive element, while the rest
  reads as a code editor shell borrowed from developer tools. For a personal agent whose
  users are not only developers, the product needs its own look.

The new language keeps the strengths (flatness, tokens-over-literals, one button
component, theme engine) and gives PULSE a recognisable, coherent identity.

---

## 2. Concept: Quiet Signal

Three ideas drive every visual choice:

1. **Field** — a calm, warm-paper (light) or cool-ink (dark) field. No gradients on
   chrome, no glassmorphism, no glowing borders. Surfaces separate by tone and hairlines.
2. **Signal** — one electric accent (Signal Indigo) marks *primary action and selection*.
   A second, cooler accent (Pulse Cyan) marks *live activity and automation*. They are
   never interchangeable, so the user can read "what is active" at a glance.
3. **Instrument** — numbers, timestamps and state readouts are precise: tabular numerals,
   monospace for identifiers/times, explicit labels instead of decoration. Motion
   explains change; it never performs "busyness".

Brand motif: the **Pulse Ring** — two concentric arcs (inner steady, outer breathing when
live, still when paused). It replaces generic glow-orbs as the identity anchor. The orb
may keep its physics as a decorative home element, but state is always also shown as
text + ring geometry (never colour/motion alone).

---

## 3. Color

### 3.1 Palette (default theme: **PULSE Signal**)

Primitives are defined as OKLCH in code and published as hex fallbacks; values below are
the light and dark semantic sets. All listed text pairs were contrast-checked (WCAG 2.2
ratios in §3.4).

**Light — "Paper"**

| Role token | Value | Notes |
|---|---|---|
| `--pv-canvas` | `#F7F6F3` | warm paper app background |
| `--pv-surface` | `#FFFFFF` | content surfaces |
| `--pv-surface-subtle` | `#F0EEE9` | inset groups, table headers |
| `--pv-surface-raised` | `#FFFFFF` + elevation 1 | menus, popovers |
| `--pv-ink` | `#1B1D21` | text primary |
| `--pv-ink-2` | `#4A4F5A` | text secondary |
| `--pv-ink-3` | `#5E6573` | text tertiary / meta |
| `--pv-hairline` | `#E4E1DA` | dividers, non-essential borders |
| `--pv-border-strong` | `#7D8494` | input/control boundaries (3.47:1 on canvas) |
| `--pv-signal` | `#3B53D9` | primary action, links, selection |
| `--pv-signal-hover` | `#2F45C0` | hover/pressed |
| `--pv-signal-soft` | `#ECEEFC` | selected row fill, tonal chips |
| `--pv-pulse` | `#0B6E82` | live/automation indicator, focus ring alt contexts |
| `--pv-pulse-soft` | `#E3F3F6` | live-status tonal fill |
| `--pv-success` | `#16703F` | success |
| `--pv-warning` | `#9A5B00` | warning |
| `--pv-danger` | `#C0362C` | destructive/danger |

**Dark — "Ink"**

| Role token | Value | Notes |
|---|---|---|
| `--pv-canvas` | `#0A0B0F` | near-black cool ink |
| `--pv-surface` | `#11131A` | content surfaces |
| `--pv-surface-subtle` | `#161923` | inset groups, table headers |
| `--pv-surface-raised` | `#1C202C` + elevation | menus, popovers |
| `--pv-ink` | `#F3F5FA` | text primary |
| `--pv-ink-2` | `#B7BECD` | text secondary |
| `--pv-ink-3` | `#8A93A6` | text tertiary / meta |
| `--pv-hairline` | `#232836` | dividers |
| `--pv-border-strong` | `#5F687C` | control boundaries (3.32:1 on surface) |
| `--pv-signal` | `#8FA5FF` | primary action, links, selection |
| `--pv-signal-hover` | `#A9BAFF` | hover/pressed |
| `--pv-signal-soft` | `#1A2140` | selected row fill |
| `--pv-pulse` | `#43CDE3` | live/automation indicator |
| `--pv-pulse-soft` | `#0F2A31` | live-status tonal fill |
| `--pv-success` | `#43C383` | success |
| `--pv-warning` | `#F0B04A` | warning |
| `--pv-danger` | `#FF6B6B` | danger/destructive |

Usage rules:
- Signal Indigo = **interactive** (primary buttons, links, selection, focus).
- Pulse Cyan = **live/autonomous** (running Life, streaming activity, approval waiting
  indicator, pulse ring). Never use Pulse for buttons or links.
- Semantic colors (success/warning/danger) only for their meaning; all status chips pair
  colour with an icon and text.
- Destructive buttons: solid `--pv-danger` with white text only in confirmation dialogs;
  inline destructive actions use danger text + danger-tinted hover, not solid red.
- Tints (`signal-soft`, `pulse-soft`) are only for selected rows, tonal chips and status
  fills — never large hero backgrounds.

### 3.2 Contrast verification (WCAG 2.2)

| Pair (text on background) | Light | Dark | Requirement |
|---|---|---|---|
| ink / canvas | 15.62 | 18.03 | ≥ 4.5 |
| ink-2 / canvas | 7.60 | 10.55 | ≥ 4.5 |
| ink-3 / canvas | 5.42 | 6.37 | ≥ 4.5 |
| ink-3 / surface-subtle | 5.05 | 5.68 | ≥ 4.5 |
| signal / surface | 6.13 | 7.95 | ≥ 4.5 (links, text buttons) |
| pulse / surface | 5.89 | 9.79 | ≥ 4.5 |
| success / surface | 6.13 | 8.28 | ≥ 4.5 |
| warning / surface | 5.43 | 9.73 | ≥ 4.5 |
| danger / surface | 5.52 | 6.69 | ≥ 4.5 |
| white / signal (primary button) | 6.13 | — | ≥ 4.5 |
| canvas / signal (dark primary button) | — | 8.42 | ≥ 4.5 |
| border-strong / canvas | 3.47 | — | ≥ 3 (UI boundary) |
| border-strong / surface | — | 3.32 | ≥ 3 (UI boundary) |
| focus ring (signal) / adjacent surfaces | 5.29–6.13 | 7.51–8.42 | ≥ 3 |

Any new semantic pair added to the theme must carry a test in the palette spec test; the
ratios above become unit tests, not documentation claims.

### 3.3 Status → colour map

| State | Mark | Tonal fill | Text |
|---|---|---|---|
| Running / live | Pulse ring breathing + `pulse` dot | pulse-soft | ink |
| Needs attention / waiting approval | Signal dot (static) + count | signal-soft | ink |
| Paused / idle | hollow hairline ring | transparent | ink-2 |
| Blocked / failed | danger triangle + danger dot | danger @ 10% | ink + danger text for reason |
| Off / disabled | `ink-3` outline dot | surface-subtle | ink-3 |
| Emergency stopped | solid danger ring + square stop icon | danger @ 12% | ink |

### 3.4 Theme engine compatibility

- New primitives live in a semantic layer (`--pv-*`). Components consume **only** `--pv-*`
  (never theme variables, never raw colours, never Tailwind palette classes).
- `--pv-*` is mapped from the active theme: the new default `pulse-signal` theme (light +
  dark) emits these directly. Existing themes (GitHub, Catppuccin, Midnight, user skins,
  VS Code-imported themes) feed the `--pv-*` bridge through role mappings
  (`theme.background→canvas`, `theme.foreground→ink`, `theme.primary→signal`, etc.) so
  every existing theme keeps working. Pulse Cyan maps to a derived accent (mix of theme
  accent + info hue) unless the theme defines `live`.
- The existing `--ui-*` / `--dt-*` variables are kept during migration as aliases to the
  `--pv-*` layer; new component code uses `--pv-*` only. When the migration completes the
  alias layer is removed.
- Existing presets remain selectable; "PULSE Signal" is the new default and the old
  desktop default is kept as **"Classic PULSE (Blue)"** (named to avoid colliding with the
  backend's gold "Classic PULSE" skin).

---

## 4. Typography

| Role | Family | Size / line-height | Weight / tracking |
|---|---|---|---|
| Display / empty-state title | PULSE UI sans (`--pv-font-sans`) | 24 / 30 | 600, −0.01em |
| Page title | sans | 20 / 26 | 600, −0.01em |
| Section title | sans | 15 / 22 | 600 |
| Body / chat | sans | 14 / 22 | 400 |
| UI label / button | sans | 13 / 18 | 500 |
| Meta / caption | sans | 12 / 16 | 500 |
| Eyebrow / table header | sans | 11 / 14 | 600, +0.06em, uppercase |
| Code / IDs / timers | mono (`--pv-font-mono`) | 12.5 / 18 | 400; tabular numerals |
| Metrics / counts | mono or sans with `font-variant-numeric: tabular-nums` | as body | 500 |

- Font stacks: UI sans = bundled/system first (`-apple-system, "Segoe UI Variable", "Inter",
  system-ui, sans-serif`); mono = existing bundled JetBrains Mono. The existing display
  face "Collapse" is reserved for the wordmark/boot only. No new network font dependency.
- Chat reading width is capped at ~72ch (existing chat typography contract); workspace
  pages use the grid (§6).
- Long identifiers wrap with `overflow-wrap: anywhere` in detail views; truncate with
  tooltip in rows.
- Never render body copy in uppercase; eyebrows only.

---

## 5. Space, shape, density

- **Space scale (4px base):** `0, 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64` →
  tokens `--pv-space-1…12`. Page gutter 24 (compact 16); section gap 24; card padding 16;
  row padding-x 12; control gap 8.
- **Radii:** `--pv-radius-xs 3px` (chips, tags), `sm 6px` (buttons, inputs), `md 10px`
  (cards, popovers, menu panels), `lg 14px` (dialogs, sheets), `full` (status dots,
  avatars). No mixed radii within one component.
- **Control heights:** sm 28, md 32 (default), lg 36. Icon buttons 28/32. Minimum pointer
  target 32×32 in desktop density, 44×44 where the platform is touch.
- **Density:** Workspace = `--pv-density: 1` (default sizes above); Focused uses the same
  sizes (density is not scaled), it only collapses secondary panes. A future compact
  setting may tighten row heights via `--pv-row-h` (32 vs 36) without changing type size.
- **Layout grid:** 12 columns on workspace pages (gutter 24, max content 1280); chat page
  is a single 760px column; sidebar 264 expanded / 56 collapsed; inspector drawer 360.
- **Borders:** hairline 1px `--pv-hairline` for in-flow separation; `--pv-border-strong`
  only on interactive fields. No double borders; no card-in-card.

---

## 6. Elevation, light, texture

Flat-first: in-flow content has **no shadow**. Depth is reserved for things that float
above the page.

| Token | Use | Light | Dark |
|---|---|---|---|
| `--pv-elev-0` | in-flow surfaces | none | none |
| `--pv-elev-1` | raised surface (inspector sheet edge, sticky header when scrolled) | `0 1px 2px rgb(20 20 30 / .06)` | `0 1px 2px rgb(0 0 0 / .40)` |
| `--pv-elev-2` | menus, popovers, tooltips, command palette | `0 8px 24px -8px rgb(20 20 30 / .18), 0 1px 0 rgb(255 255 255 / .6) inset` | `0 12px 32px -8px rgb(0 0 0 / .65), 0 0 0 1px rgb(255 255 255 / .04) inset` |
| `--pv-elev-3` | dialogs, sheets, approval focus cards | `0 24px 64px -16px rgb(20 20 30 / .28)` | `0 28px 72px -16px rgb(0 0 0 / .75)` |
| `--pv-scrim` | backdrop behind dialogs | `rgb(27 29 33 / .32)` | `rgb(0 0 0 / .60)` |

- No glass blur except the existing platform-specific window backdrop; no gradient
  strokes, no neon glows. The only glow in the system is the Pulse ring's `box-shadow`
  in its live state (`0 0 0 4px color-mix(in oklab, var(--pv-pulse) 18%, transparent)`).
- Texture: none by default. The Brain graph canvas stays the one expressive surface
  (§9).

---

## 7. Iconography

- **Product icons:** one family — Lucide (existing dependency), stroke 1.75, sizes 16
  (inline), 20 (nav), 24 (empty states), `currentColor`. Codicons remain only where the
  component is literally a VS Code surface (file-type icons); never mix them for product
  concepts.
- **Navigation set (fixed 1:1 mapping):** Chat `message-square`; Life `activity`;
  Artifacts `package`; Scheduled `calendar-clock`; Brain `sparkles` (or `brain` if
  available in the pinned set — choose one at implementation and record it); Capabilities
  `blocks`; Messaging `messages-square`; Settings `settings-2`; Command `command`.
- **Status glyphs:** running `pulse` ring; waiting `circle-dot`; paused `pause`;
  blocked `alert-triangle`; stopped `square`; success `check`; external `arrow-up-right`.
- Icon-only buttons always have an accessible name and tooltip. Decorative icons are
  `aria-hidden`.

---

## 8. Motion

| Token | Duration | Easing | Use |
|---|---|---|---|
| `--pv-motion-instant` | 0ms | — | reduced-motion fallback |
| `--pv-motion-fast` | 120ms | `cubic-bezier(0.2, 0, 0, 1)` | hover, press, toggle, focus ring |
| `--pv-motion-base` | 180ms | `cubic-bezier(0.2, 0, 0, 1)` | tabs, popover enter, route crossfade |
| `--pv-motion-slow` | 280ms | `cubic-bezier(0.2, 0, 0, 1)` | dialogs, drawers, approval cards |
| `--pv-motion-exit` | 140ms | `cubic-bezier(0.4, 0, 1, 1)` | dismissals |
| `--pv-motion-ambient` | 3.2s loop | ease-in-out | Pulse ring breathing (live only) |

Rules:
- Motion explains cause: popovers scale from 0.98→1 + fade anchored to trigger; dialogs
  fade scrim + rise 8px; drawers slide from their edge; toasts rise 8px; nothing bounces.
- **No looping motion** except the Pulse ring and the optional decorative orb; both stop
  under `prefers-reduced-motion` and when Life is paused. Progress bars are determinate
  whenever a count is known; indeterminate bars use the 180ms linear slide.
- Approval cards do not animate into grant state until the backend confirms; pending
  shows a 12px inline spinner in the button.
- Page/tab switches: 120ms content opacity fade, no horizontal slides.
- Focus ring transitions are instant (0ms) to avoid lag for keyboard users.

---

## 9. Data visualization & the Brain canvas

- **Categorical palette (memory categories, charts), colour-blind aware and theme-mapped:**
  self `#7A5AF8`, user `#3B82F6`, concept `#0EA5A5`, project `#E08A00`, belief `#C4458F`,
  prospect `#B08A00`, daily `#6B7280` (dark mode uses +18% lightness). Category is always
  paired with a label/legend; nodes are shaped or labelled too.
- **Brain graph:** dark-canvas default regardless of theme (toggleable "follow theme").
  Background: radial ink field `#0A0B0F→#11131A`; nodes are circles sized by link degree
  (radius 4–14) and lit by salience/access (opacity .45–1); edges 1px hairline with
  opacity by link strength; active recall animates three pulse particles along bezier
  edges in Pulse Cyan (disabled under reduced motion, replaced by a static brighten).
  Selected node gets a 2px Signal ring; hover dims non-neighbours to 35%.
  Accessibility: canvas is not the only access — keyboard list view is always available;
  selection mirrors to the inspector; `aria-live` announces selection.
- **Metrics/meters:** 4px track, rounded ends; usage under 70% = signal, 70–89% = warning,
  ≥90% = danger + text label. Always show "8 of 20 used".
- **Timeline:** 1px vertical rail `--pv-hairline`, 8px event dots (semantic colour),
  time in mono ink-3, day separators as eyebrows.

---

## 10. Component visual contracts

Visual only; behaviour and accessibility contracts are in 02-ux.md. Every component is
built from primitives and consumes `--pv-*` only.

| Component | Visual specification |
|---|---|
| **Button** | Height 32 (sm 28, lg 36), radius 6, padding-x 12, label 13/500. Primary: `signal` fill, white text (dark mode: `signal` fill, `canvas` text), hover `signal-hover`. Secondary: `surface-subtle` fill, 1px `hairline`, ink text, hover raise to `surface-raised`. Ghost: transparent, ink-2, hover `surface-subtle`. Destructive: danger text + danger @10% hover (in dialogs: solid danger + white). Disabled: 40% opacity, no hover. Loading: inline 14px spinner, label stays. Focus: 2px signal ring, 2px offset. |
| **Input / Select / Textarea** | Height 32, radius 6, `surface` fill, 1px `border-strong` at 60% alpha resting, `signal` on focus with 2px ring; placeholder ink-3; error: danger border 1px + 12px danger message with icon. Textarea min 64, grows with content in chat composer. |
| **Checkbox / Radio / Switch** | 16px box, radius 4 (switch pill 28×16, thumb 12). Checked = signal fill + white check. Switch on = signal track. Focus ring 2px. |
| **Tabs** | Height 36, label 13/500 ink-2, active ink + 2px signal underline inset at bottom, hover `surface-subtle`; count badge `surface-subtle` pill. Full-width hairline below. |
| **Sidebar row** | Height 32, radius 6, padding-x 8, icon 16 ink-3, label 13/500 ink-2; hover `surface-subtle`; active `signal-soft` + ink + 2px signal bar at the leading edge (or selected background; pick one and keep consistent with existing layout). Status dot trailing 8px. |
| **Card / Panel** | Flat `surface` on `canvas`, 1px `hairline`, radius 10; padding 16. Inset groups use `surface-subtle`, no border. No nested cards; use spacing + eyebrow instead. |
| **Status ribbon** | Full-width `surface` panel, radius 10, 1px hairline; left 12px state ring (Pulse animating when running), state label 13/600, detail 12 ink-3; right-side action slot. |
| **Approval card** | `surface-raised`, elev-3, radius 14, 1px hairline; 3px left risk bar (signal for input approval, danger for destructive); 15/600 title, 13 body; target/value in a `surface-subtle` mono block radius 6; footer with countdown mono ink-3 + Deny (secondary) + Allow once (primary). Expired state collapses to 40% with "Expired". |
| **Status chip / Badge** | Height 20 (chip) / 18 (badge), radius full, padding-x 8, 11/600; tonal fill per §3.3; optional 6px leading dot. Never uppercase except optional eyebrow context. |
| **List row / Table** | Row height 40 (dense 32), hairline bottom, hover `surface-subtle`; header eyebrow ink-3 on `surface-subtle`, sticky; numbers/times right-aligned mono; selected row `signal-soft` + 2px leading signal bar. |
| **Empty state** | Centered, max-width 360; 24px icon in a 48px `surface-subtle` circle, 15/600 title, 13 ink-2 body, one primary button. Illustration optional, line-art only. |
| **Banner / Inline callout** | Radius 6, padding 10 12, tonal fill (10% semantic) + 1px semantic border @25%, 16px icon, 13 text, action link/button right. |
| **Toast** | `surface-raised`, elev-2, radius 10, padding 12, icon + 13 text + action, auto-dismiss 5s except errors (persist until dismissed). Bottom-right desktop, top-center narrow. |
| **Dialog / Sheet** | Scrim `--pv-scrim`; dialog `surface-raised`, elev-3, radius 14, max-width 480 (confirm) / 560 (forms), padding 20/24; title 17/600; footer actions right, primary right-most. Sheet: right side, width 420, elev-3, hairline left. |
| **Command palette** | Centered top 15vh, width 640, `surface-raised`, elev-3, radius 12; input row 48 with search icon; result rows 40, grouped eyebrows, active row `signal-soft` + 2px leading signal; footer hint row with mono kbd chips. |
| **Kbd** | Height 20, min-width 20, radius 4, `surface-subtle`, 1px hairline, mono 11 ink-2. |
| **Tooltip** | `ink` fill (inverted), `canvas` text, radius 6, 12px, max-width 280, 120ms delay 400ms. |
| **Menu / Popover** | `surface-raised`, elev-2, radius 10, padding 4; items 32 height radius 6, hover `surface-subtle`, destructive items danger text. |
| **Progress / Meter** | Track 4px `surface-subtle` radius full; fill semantic (see §9); label row 12 ink-2 above; optional right-aligned mono value. |
| **Inspector drawer** | Right-side 360, `surface`, hairline left, no shadow (docked) or elev-3 when overlapping; header 44 sticky with title 15/600 + close ghost icon button. |
| **Pulse ring (brand/status)** | 20/28/40px: outer arc 2px `pulse` 270°, inner dot 6px; live = outer arc rotates/breath 3.2s and glow 4px pulse @18%; paused = static hollow arc ink-3; stopped = square glyph danger. |

No component may introduce its own colours, shadows, radii or font sizes; missing needs
are solved by adding a token to §3–8, not a literal at the call site (existing DESIGN.md
rule, now the visual contract).

---

## 11. Voice & visual tone (brief)

- Copy is calm, exact and non-anthropomorphic: PULSE "ran", "saved", "needs approval" —
  not "thinks" or "feels". Status is factual; the orb is decorative.
- Numbers and times are explicit ("2 min ago" under 60 min, else time + date; countdowns
  in mono).
- No emoji in product chrome; icons carry meaning.
- Errors never blame the user.

---

## 12. Implementation & rollout

Token architecture:
```
primitives (OKLCH) → semantic palette (light/dark) → --pv-* roles → component tokens
```
Files (target):
- `apps/desktop/src/styles/tokens/pv.css` (primitives + semantic roles, light/dark)
- `apps/desktop/src/themes/presets.ts` add `pulse-signal`; bridge existing themes to
  `--pv-*` in `src/styles.css` (aliases during migration)
- Component classes consume `--pv-*`; remove raw Tailwind palette usage in touched files
- `apps/desktop/src/lib/contrast.test.ts` — palette contrast unit tests (§3.2)
- Playwright visual snapshots for key surfaces in both modes (gate on changed pixels)

Phases:
1. **V0 — Tokens & default theme:** add semantic layer, map existing themes, set new
   default (`PULSE Signal`), keep old desktop default as `Classic PULSE (Blue)`; no layout
   change yet.
   Snapshot the current app, then switch tokens; visual diffs reviewed.
2. **V1 — Shell & components:** restyle Button, inputs, sidebar, command palette,
   menus, dialogs, cards, chips, tabs, tables, toasts per §10 via the single primitive
   components; delete one-off overrides in touched files.
3. **V2 — Product surfaces:** Chat, Life, Brain, Artifacts, Scheduled, Capabilities,
   Settings, Onboarding; apply Pulse ring/status language and approval cards.
4. **V3 — Cleanup:** remove legacy alias layer and stray hardcoded colours; add visual
   regression gate; documentation (`DESIGN.md`) rewritten to reference the token layer.

Acceptance checks (audit contract):
- Contrast tests pass for every listed pair in both modes.
- No raw hex/Tailwind palette literals in touched component files (ESLint rule on `--pv-*`
  usage in `src/components/ui` and new surfaces).
- All interactive controls show the §3 focus ring in keyboard traversal (Playwright).
- `prefers-reduced-motion`: no looping/transform motion; Pulse ring static (test).
- Existing themes/skins render without broken tokens (screenshot matrix for the default
  plus two legacy presets in light/dark).
- Visual snapshots reviewed for every redesigned surface; approved baseline committed.
- Docs (`DESIGN.md`, this file) are the source for token names and match the code.
