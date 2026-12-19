# PULSE Redesign Package v1 — Architecture + UI/UX

Baseline: `main` @ `45f7178d`
Status: **design complete for review; implementation not started**

| Document | What it defines |
|---|---|
| [01-architecture.md](./01-architecture.md) | Target architecture: boundaries, `pulse_life` domain, Policy & Consent, Model Gateway, persistence, contracts, verification gates, phased migration |
| [02-ux.md](./02-ux.md) | Complete UI/UX: vocabulary, information architecture, layout modes, screen-by-screen specs, design-system contract, accessibility/i18n/perf, acceptance tests |

## What this is

The owner asked for a complete, professional redesign of both the architecture and the
interface — architecture first, then UI/UX — with the standard that no audit should find
a gap. These documents are that redesign: every decision is grounded in a concrete
current-state finding (file:line), preserves PULSE's stated invariants, and has a named
verification method.

## What this is not

- **Not implemented code.** No source file was modified, nothing was pushed. This package
  defines the target and the phases; each phase still has to be built and verified.
- **Not a greenfield rewrite.** PULSE's core (turn loop, prompt caching, tool registry,
  plugin surface, gateway adapters, Brain vault) is deliberately preserved. The redesign
  fixes the boundaries, state, consent, routing, presentation and verification where the
  current tree has drifted.

## Headline decisions

### Architecture (`01-architecture.md`)

1. **Bounded Life domain (`pulse_life/`)** — moves the 14 `agent/brain/life*.py` modules
   out of the memory package into one domain with contracts, pure model, SQLite store,
   engine and adapters.
2. **Core stays feature-neutral** — `session.py`, `computer_use`, `scheduler_tick` and
   the web status router stop importing Life; they talk to generic ports
   (`SessionContextSource`, `ApprovalPolicy`, `TickRegistry`).
3. **One Policy & Consent service (`pulse_policy/`)** — grants, single-use atomic
   approvals, budgets/usage ledger, audit; emergency stop checked first; no
   `before_desktop_input` kwarg in a core tool.
4. **One Model Gateway (`agent/model_gateway.py`)** — explicit `active` vs `pinned`
   routes, validation at save time (no persisted `provider: "auto"`), typed errors,
   per-call usage metering.
5. **Durable state and work** — versioned SQLite store with migration and backup instead
   of `work.json` + `writer.lock`; durable work queue with leases instead of
   fire-and-forget `threading.Thread`; durable event outbox feeding the UI.
6. **Explicit triggers, explicit consent** — chat quick-phrases propose actions; they do
   not silently grant projects, desktop access or OS integrations. Calendar/Notes become
   opt-in capability adapters, off by default.
7. **Contracts over dicts** — versioned domain DTOs, generated/mirrored TypeScript types,
   typed error codes; boundary lint + layered test plan + definition-of-done gate.
8. **Phased, reversible migration** — Phase 0 characterization tests and truth-fixing
   first, then bounded extraction, then policy/model gateway, then timeline, then UX,
   then legacy removal.

### UI/UX (`02-ux.md`)

1. **Nothing important is hidden** — every destination is always in the sidebar; the
   `tier` filter and preference-shadowing `PolicyTable` are deleted.
2. **Workspace / Focused layout modes** replace Simple/Advanced and control chrome
   density only; default is Workspace, which restores the old options (`Artifacts`,
   `Scheduled`, terminal, files, review, status bar) and honours saved preferences.
3. **Canonical vocabulary** — Life, Brain, Artifacts, Scheduled, Capabilities, Messaging,
   Chat, Settings; `Activity`, `StarMap`, `Local Ollama model`, `Focus model` removed from
   UI, docs and tests. All copy localized (no hardcoded labels).
4. **Life restructured** into Overview (status ribbon, "Needs your attention", "Doing
   now", recent activity), Projects, Automations, Approvals, History, with drafts surfaced
   through the attention queue; Brain facts move to Brain.
5. **Consent and cost are visible** — approval cards in Chat and Life with target,
   expiry, single-use semantics; usage meter ("8 of 20 model calls today") and editable
   limits.
6. **Actionable errors** — typed error codes mapped to cause + next step + diagnostic id;
   no catch-all misleading messages.
7. **Accessibility, i18n, performance and test contracts** — WCAG 2.2 AA checklist,
   i18n literal lint, budgets, and 12 acceptance requirements (U1–U12) each with a named
   proof.

## Audit traceability

| Original audit finding | Fixed by |
|---|---|
| Requested UI restore never shipped; default Simple hides Artifacts/Scheduled/pages/status bar | UX §4.3, §4.1 (U1, U2) |
| Hardcoded Life/Brain labels break i18n | UX §3, §8.2 (U3) |
| Existing Life e2e stale (`Activity`, `Local Ollama model`, `Focus model`) | UX §9 (U4), Arch Phase 0 |
| "Daily cap removed" only partially true; invisible budgets | Arch §3.5, UX §5.2, §5.12 (U5) |
| `provider: "auto"` dead route; duplicated model resolution | Arch §3.6, UX §5.12, §7 (U6) |
| Misleading desktop error; untyped dict contracts | Arch §3.9, UX §5.6, §6.2 (U8) |
| Single-use approval logic untested and wired into core tool | Arch §3.5, §4; UX §5.5 (U6) |
| Life logic leaks across core/scheduler/router | Arch §3.1, §3.4, §3.10 |
| Overlapping autonomy mechanisms, fire-and-forget threads, JSON locks | Arch §3.4.2, §3.7 |
| `docs/pulse-life.md` contradicts shipped behavior | Arch Phase 0, UX §9 (U12) |
| Zero tests in the 5 audited commits; no runtime verification | Arch §4 and per-phase exit criteria (U10, etc.) |

## Test-environment note

This checkout has no runnable test environment (`pytest`/`node_modules` absent), so the
package contains no test-run output. Phase 0's first deliverable is making the documented
environment reproducible and adding characterization tests for the behavior shipped by
the five audited commits, before any refactor begins.

## Suggested next step

Review both documents, then start **Phase 0** (restore navigation visibility and truthful
docs, fix stale e2e, add characterization tests) as the first small, independently
verifiable change.
