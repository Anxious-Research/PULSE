# PULSE Redesign Package v2 — Full-Repo Architecture, UX & Visual Language

Baseline: `main` @ `45f7178d`
Status: **Phase 0 landed; Phase 1 API spine, Quiet Signal V0 tokens, and UX-1 Life IA slice implemented on `redesign/architecture-ux-v1`; remaining phases in progress**

| Document | What it defines |
|---|---|
| [01-architecture.md](./01-architecture.md) | **Full-repo** target architecture: kernel/domains/adapters, Pulse API v1, state & events, Model Gateway, Policy & Consent, Automation Runtime, Capability Platform, Turn Engine, Life domain, extension platform, channels, security, verification, full migration roadmap |
| [02-ux.md](./02-ux.md) | Functional UI/UX: vocabulary, information architecture, layout modes, screen-by-screen specs, state rules, accessibility/i18n/perf, acceptance tests U1–U12 |
| [03-visual-language.md](./03-visual-language.md) | New visual design language **"Quiet Signal"**: palette + contrast checks, typography, space/shape/elevation, iconography, motion, data-viz, component visual contracts, rollout |
| [04-chatgpt-dot-parity.md](./04-chatgpt-dot-parity.md) | Observed ChatGPT desktop + `dot` (Orbit) parity blueprint: what was inspected, which UX/architecture patterns PULSE adopts, and deliberate differences |

## What changed from v1

v1 redesigned only the Life feature's boundaries and kept the rest of the tree as-is.
Per direction, v2 is the **bold full-repo architecture** plus a **new visual design
language**:

- **Architecture** — every subsystem now has a target design and ownership, not just Life:
  a feature-agnostic `pulse_kernel/` (identity/config/secrets, profile store, event bus,
  Model Gateway, Policy & Consent, Automation Runtime, Capability Platform, Pulse API v1)
  and product `pulse_domains/` (Chat/Turn Engine, Knowledge/Brain, Life, Workspace &
  Artifacts, Channels, Catalog, System). `pulse_ext/` defines a versioned public plugin
  host API. Ten phases migrate strangler-style with characterization tests first.
- **Visual language** — new default theme **"PULSE Signal"** (light "Paper" / dark "Ink"),
  two distinct accents (Signal Indigo = interactive, Pulse Cyan = live/autonomous), a
  Pulse Ring brand/status motif, full type/space/elevation/motion/icon contracts, a
  contrast-tested palette, and a token bridge that keeps existing themes and user skins
  working. Implementation is phased V0–V3 with visual regression gates.

The UI information architecture, canonical vocabulary (Life, Brain, Artifacts, Scheduled,
Capabilities, Messaging, Workspace/Focused), consent UX and acceptance tests U1–U12 from
v1 are unchanged in 02-ux.md; they now sit on top of the v2 architecture and Quiet Signal.

## What this is (and is not)

- **Design specification + phased implementation.** The docs define the target and the
  phases. Phase 0 (characterization tests, Workspace/Focused layout, canonical labels) is
  committed; the Pulse API v1 kernel spine, generated TS contract, Quiet Signal V0 tokens
  and default theme, and the Life IA slice (Overview ribbon + attention queue, URL tabs,
  explicit opt-in, Approvals/History) are implemented and tested. Later phases remain to
  be built.
- **Bold target, disciplined delivery.** Not a big-bang rewrite: each phase is shippable,
  reversible and independently verifiable, and PULSE's hard invariants (prompt-cache
  stability, narrow core waist, session-scoped surface capability, explicit profile scope,
  secrets isolation, local-first, no user-data deletion) are constraints on every design
  choice, not casualties of the redesign.
- **Localized to evidence.** Every finding cites `file:line` in the audited tree. The full
  current-state list (F1–F12) is in `01-architecture.md` §1; the UX findings are in
  `02-ux.md` §1; the visual critique is in `03-visual-language.md` §1.

## Architecture highlights (`01-architecture.md`)

1. **Kernel/domain split** — mechanisms (storage, events, policy, models, capabilities,
   automations, API) live once and are feature-agnostic; product meaning lives in domains;
   surfaces never reach past the API. Enforced by an architecture-boundary check.
2. **Pulse API v1** — one typed, versioned API (namespaces `sessions.*`, `life.*`,
   `policy.*`, `models.*`, `capabilities.*`, `automations.*`, …), generated TypeScript
   client, one error model with closed codes + trace ids, event stream with resume tokens.
3. **`pulse.db` per profile** — one migrating SQLite store replaces ad-hoc JSON locks
   (`work.json`/`writer.lock`) and scattered stores; Brain's Markdown vault stays the
   memory source of truth; artifacts stay files with DB manifests.
4. **Model Gateway** — `active` vs `pinned` routes validated at save time (`auto` can no
   longer be persisted), invoke/stream with structured-output validation, cancellation,
   typed errors, per-call usage metering and budget reservation; chat keeps byte-stable
   prompts and its own orchestration.
5. **Policy & Consent** — grants, atomic single-use approvals consumed before dispatch,
   budgets, immutable audit, emergency stop first; Computer Use and approval internals
   lose their Life-specific hooks and ask the policy port.
6. **Automation Runtime** — one durable queue/worker with leases, retries and run logs for
   cron, Life mechanisms (project scan, focus, watch, drafts, desktop goals) and system
   maintenance; no fire-and-forget threads; chat text only *suggests* actions.
7. **Capability Platform** — one manifest + registry + resolver + executor for tools,
   skills, MCP, connectors and plugins; session-scoped availability; bundles replace
   string-list toolsets; existing tool names/schemas frozen by golden tests.
8. **Turn Engine formalization** — explicit typed stages, `ContextSource` port (stable
   prefix vs per-turn), explicit approval suspend/resume, correlation ids on every event.
9. **Extension platform (`pulse_ext`)** — versioned host API with declared, user-visible
   and enforced permissions, deterministic lifecycle, optional out-of-process isolation
   roadmap; channels consume the same API.
10. **Observability** — correlated structured events/logs, Activity timeline projection,
    usage/cost ledger, policy audit; path for verification and performance budgets.

## UX highlights (`02-ux.md`)

1. **Nothing hidden** — every destination always in the sidebar in every mode; `tier`
   filtering and preference-shadowing `PolicyTable` deleted.
2. **Workspace / Focused layout modes** replace Simple/Advanced and affect chrome density
   only; default Workspace restores the old options and honours saved preferences.
3. **Canonical vocabulary** — Life, Brain, Artifacts, Scheduled, Capabilities, Messaging,
   Chat, Settings; stale names (`Activity`, `StarMap`, `Local Ollama model`, `Focus model`)
   banned from UI, docs and tests; all copy localized.
4. **Life restructured** — Overview (status ribbon, Needs your attention, Doing now,
   recent activity), Projects, Automations, Approvals, History; Brain facts move to Brain.
5. **Consent and cost visible** — approval cards in Chat and Life (target, expiry,
   single-use), usage meter and explicit editable limits.
6. **Actionable errors + complete state handling** on every surface; WCAG 2.2 AA checklist,
   i18n lint, perf budgets and 12 acceptance requirements U1–U12 with named proofs.

## Visual highlights (`03-visual-language.md`)

1. **Quiet Signal** — calm neutral field; Signal Indigo for interaction/selection; Pulse
   Cyan for live/autonomous activity; semantic colors only for meaning. Every status pairs
   colour with icon + text.
2. **Palette with measured contrast** — light "Paper" and dark "Ink" semantic tokens with
   WCAG ratios computed for every text/background pair (tests to enforce them).
3. **Pulse Ring** — concentric arc brand/status motif replacing generic glow-orbs; live
   state breathes, paused/stopped states are static and distinct; reduced-motion safe.
4. **Complete visual contract** — typography roles, 4px space scale, radii, three
   elevation levels, Lucide iconography, motion tokens, colour-blind-aware data viz and
   the Brain canvas, and a visual spec for every component (button, input, tabs, sidebar
   row, card, status ribbon, approval card, table, toast, dialog, command palette, …).
5. **Compatibility & rollout** — semantics (`--pv-*`) bridge existing themes and VS Code
   imports; new default "PULSE Signal", old desktop default kept as "Classic PULSE (Blue)"
   (the backend's gold "Classic PULSE" skin is unchanged); phases V0 tokens → V1
   shell/components → V2 product surfaces → V3 cleanup with screenshot approval, contrast
   tests and a raw-colour lint.

## Migration order (architecture doc §6)

Phase 0 safety net & truth → 1 API spine → 2 store & events → 3 capability platform →
4 Model Gateway → 5 Policy & Consent → 6 Automation Runtime & Life → 7 Turn Engine →
8 extension platform & channels → 9 surfaces (UX + visual language) → 10 legacy removal.
Each phase has explicit exit criteria; Phase 0 fixes the stale doc/e2e/UI truth issues and
adds characterization tests for the five audited commits *before* any structural move.

## Implementation status (this branch)

| Slice | State | Evidence |
|---|---|---|
| Phase 0 — characterization tests, Workspace/Focused, canonical nav labels, truthful docs | committed (`eed367b2`) | Life pytest 119 passed at commit; targeted Vitest suites + `tsc --noEmit` green |
| Phase 1 — `pulse_kernel` spine (errors, ProfileContext, EventBus, PolicyEngine, MethodRegistry, FastAPI transport), `pulse_api` dashboard mount, generated TS client | implemented | `scripts/run_tests.sh tests/test_pulse_kernel.py tests/test_pulse_kernel_policy.py` → 23 passed; contract parity via `scripts/gen_api_contracts.py --check` |
| Quiet Signal V0 — `--pv-*` tokens, `pulse-signal` default preset (Paper/Ink), role mapping for existing themes, contrast tests | implemented | `npx vitest run src/lib/contrast.test.ts src/themes` → 162 passed |
| UX-1 Life IA — URL tabs (overview/projects/automations/approvals/history), status ribbon, attention queue, emergency stop, explicit first-run opt-in, localized copy (en/fr/de/es) | implemented | `tests/test_brain_life_first_run.py` (4) + `test_brain_life.py` (19) passed; i18n catalog + keys tests 22 passed |
| UX-2…UX-4, V1–V3, Architecture Phases 2–10 | planned | see phase tables in 01/02/03 |

## Audit traceability

Full tables are in `01-architecture.md` §7 and `02-ux.md` §11. Summary:

| Audit finding | Addressed by |
|---|---|
| Requested UI restore never shipped; Simple hides Artifacts/Scheduled/terminal/files/review/status bar | 02-ux §4.1–4.3 (U1, U2) |
| Hardcoded Life/Brain labels break i18n | 02-ux §3, §8.2 (U3) |
| Stale e2e selectors (`Activity`, `Local Ollama model`, `Focus model`) | 02-ux §9 (U4); Arch Phase 0 |
| Removed cap only partial; `MAX_DAILY=12` remains; invisible budgets | Arch §4.5.4–4.5.5, §4.7; 02-ux §5.2, §5.12 (U5) |
| `provider: "auto"` dead route; duplicated model runtime | Arch §4.5.4, §4.7 (U6) |
| Misleading desktop error; dict contracts | Arch §4.4, §4.10; 02-ux §5.6, §6.2 (U8) |
| Single-use approval untested and wired into a core tool | Arch §4.5.5, §5; 02-ux §5.5 (U6) |
| Life logic leaks across core/scheduler/router | Arch §3, §4.2, §4.6–4.7 |
| Overlapping autonomy mechanisms, JSON locks, fire-and-forget threads | Arch §4.5.6, §4.7 |
| 14 `life*.py` modules in the memory package | Arch §4.2, §4.7 |
| `docs/pulse-life.md` contradicts shipped behavior | Arch Phase 0; 02-ux §9 (U12) |
| Zero tests in the 5 audited commits; no runtime verification | Arch §5, §6 Phase 0 |
| Visual identity borrowed from code editors; accent overloaded for brand/status/selection | 03-visual-language §1–§3, §10, §12 |

## Test-environment note

This checkout currently has no runnable Python/JS test environment (`pytest` and
`node_modules` absent), so this package contains no test-run output. Phase 0's first task is
a reproducible environment recipe and recorded evidence that it works, followed by
characterization tests for the behavior shipped by the five audited commits.

## Suggested next step

Review the three documents, then start **Phase 0** — reproducible test environment,
characterization tests, navigation/visibility restoration (Workspace default), truthful
docs, and fixed e2e selectors — as the first small, independently verifiable change before
the API/store/capability migrations begin.
