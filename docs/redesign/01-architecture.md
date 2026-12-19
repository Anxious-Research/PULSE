# PULSE Target Architecture — Redesign v1

Status: **design specification, not yet implemented**
Baseline audited: `main` @ `45f7178d` (2026-12-19)
Companion documents: [README.md](./README.md) (summary + traceability), [02-ux.md](./02-ux.md) (UI/UX redesign)

This document is the architecture half of the redesign. It describes what the codebase
should become, *why* (with evidence from the current tree), and *how* to get there in
independently shippable phases without breaking PULSE's standing invariants.

No code was changed as part of this document. Every "target" path below is a proposal,
not a description of the current tree.

---

## 1. Why a redesign — current-state findings

The repo already has a strong core and a good written constitution (`AGENTS.md`). The
redesign keeps those invariants and fixes the places where the implementation has drifted
from them. Findings are grouped by architectural concern; each cites the current code.

### F1. Feature logic leaks into the core and across domains
`Life` (background autonomy) is not a bounded feature. It reaches into five unrelated
areas, and they reach back:

| Current breach | Location | Why it is a boundary violation |
|---|---|---|
| Core memory recall injects Life context | `agent/brain/session.py:413-418` (`life_workspace.awareness`) | Brain (memory) now depends on the automation feature |
| Core tool has a Life-specific approval bypass kwarg and import | `tools/computer_use/tool.py:346-351` (`before_desktop_input`, `agent.brain.life_inputs.authorized`) | A generic OS tool knows a feature's internal approval semantics |
| Scheduler imports Life directly on every tick | `cron/scheduler_tick.py:62-67` (`agent.brain.life.schedule_pass`) | The generic job engine owns a feature's lifecycle |
| Life HTTP endpoints live in the status router | `pulse_cli/web_routers/status.py:914-943` | Routing by accident of where the endpoint was added |
| Life is 14 modules inside the memory package | `agent/brain/life*.py` (2,857 lines) | Memory and automation are different domains sharing no lifecycle |

The pattern will repeat for the next feature unless boundaries are explicit and enforced.

### F2. "Autonomy" is several overlapping state machines, not one subsystem
`work.json` (one JSON document) carries at least six mechanisms at once: project file
`care` scan, generated `objectives`, `focus` check-ins, time/AI `watch`/triage, `desktop`
app goals, and two OS integrations (`calendar`, `agenda`). All are mutated through
`life_work.edit()` (a SQLite-file lock around a JSON read-modify-write) and driven from
`life_work.work_once()` (`agent/brain/life_work.py:348-422`), which calls
`desktop_step → daily_plan → prepare → scan → advance → reflect → project_if_due → triage → _claim → generate`.

Consequences observed in code:
- Budgets are inconsistent: `MAX_CALLS` was removed for desktop/focus
  (`422cfc62`), while `life_autonomy.py:27,169` still enforces `MAX_DAILY = 12` for project
  objectives only. Users cannot see which cap applies to what.
- Concurrency safety rests on a combination of `writer.lock`, per-job `lease` tokens and
  `_claim`; `start_work()` (`agent/brain/life.py:213-229`) runs `work_once()` on a
  fire-and-forget daemon thread from both HTTP requests and scheduler ticks. A crash
  mid-work leaves state to be reconciled by ad-hoc lease expiry, not by a durable queue.
- Triggers are split between explicit actions, scheduled ticks and a regex side-channel on
  chat text (`life_workspace.conversation`, `life_desktop.START/STOP`, `life_mac.configure`,
  `life_agenda.configure`). The same user intent can reach different mechanisms depending
  on phrasing, and English/Hinglish phrases are hardcoded in Python.

### F3. Contracts are untyped, hand-mirrored dictionaries
- `life.snapshot()` returns a ~20-key dict assembled from six modules (`agent/brain/life.py:75-112`).
- `change(action, node_id, value)` is a stringly-typed dispatch over ~40 action names spread
  across `life.py`, `life_work.py`, `life_autonomy.py`, `life_objectives.py` (`life.py:114-171`).
- The renderer hand-writes a matching `Life` TypeScript type with most fields optional
  (`apps/desktop/src/app/life/index.tsx`), so a backend rename/removal fails silently at runtime.
- Errors are plain strings. `life_desktop.run()` catches every exception and reports
  `"Check gateway model and Computer Use driver"` (`agent/brain/life_desktop.py:239-241`),
  hiding invalid model output behind a misleading driver message.

### F4. Model routing is duplicated inside the feature
`agent/brain/life_gateway.py` is a second, smaller model runtime: it re-reads config,
calls `resolve_runtime_provider`, then `resolve_provider_client`, and appends a JSON schema
instruction to the first message. Known defects:
- `select()` stores `provider: "auto"` when no chat provider is configured
  (`life_gateway.py:17`); `complete()` then raises `"Choose a provider"` on every run
  (`life_gateway.py:47-48`). The UI's "Use gateway default" button writes that state.
- Secret/profile resolution runs inside a background daemon thread seeded by
  `copy_context()` from the HTTP handler or cron tick; correctness depends on the caller
  having bound profile scope, and nothing in the new module tests that.
- Chat routing and Life routing will drift with every provider change; cost/usage is not
  metered.

### F5. Ad-hoc persistence
Life stores user data and runtime control in five different places under
`$PULSE_HOME/life/`: `enabled` (presence = on), `durable`, `work.json`, `reviews.json`,
`writer.lock`, plus `finding-*.txt` artifacts. There is no schema version, no migration
path, no separation between durable user intent (grants, focus, ratings) and derived
runtime state (leases, pending approvals, retry timestamps). `reviews.json` is rewritten
through the same lock as `work.json` (`life.py` `_review_log` / `review_if_due`).

### F6. Surface policy hides capability (details in 02-ux.md)
`apps/desktop/src/store/interface-mode.ts:42` defaults to `simple`; `simple`'s
`PolicyTable` shadows user preferences for terminal, files, review, status bar and tool
views, and sidebar rows carry `tier: 'advanced'` (`apps/desktop/src/app/chat/sidebar/index.tsx:240-254`).
Features are therefore unreachable by default. Product policy is encoded inside unrelated
surface atoms (`toolViewMode`, `sidebarRowMeta`, …) instead of being an explicit
navigation/layout decision.

### F7. Verification debt
The five audited commits (`30d8d213` → `45f7178d`) changed 16 files, **+981/−96 lines,
0 new tests**. The only test file touched is `tests/test_brain_life.py` (a test was
replaced with a weaker one). No test references `life_mac`, `life_agenda`, `life_desktop`,
`life_inputs` or `life_gateway`. The Playwright spec still looks for UI labels that no
longer exist (`apps/desktop/e2e/life.spec.ts:11,64,99,130` use `Activity`; line 144 uses
`Focus model`). None of the new behavior was run end-to-end.

### F8. Documentation drifted in the same commits
`docs/pulse-life.md` still documents a local Ollama model (`qwen3.5:0.8b` etc.), an
`Activity` UI, and a 12-attempt daily budget for the worker. The code now routes to a
gateway model, the row is labelled `Life`, and the desktop/focus caps are gone. A doc that
contradicts the binary is worse than no doc: it fails any audit and misleads users.

---

## 2. Non-negotiable constraints (kept from the existing constitution)

The redesign must not break these. They are inputs to every decision below.

1. **Prompt cache is sacred.** No mid-conversation system-prompt/toolset mutation; only
   prompt-stable additions belong in the stable prefix, everything else is per-turn context.
2. **Narrow core waist.** New capability is a domain service + CLI/skill/tool at the edge,
   never a new field on a core tool or a new branch in the turn loop.
3. **Profile scope is explicit.** Anything running outside a turn (tick, worker thread,
   RPC, callback, child process) binds the owning profile context explicitly; no
   module-level `$PULSE_HOME`-derived constants.
4. **Surface capability is a property of the session**, not an env var or a process.
5. **Secrets live only in the secret store** (`.env` / keychain); state stores and logs
   never contain credentials.
6. **User data is never deleted by refactors.** Migrations are additive, backed up and
   verified before any old file is removed.
7. **One source of truth per concern; caches are rebuildable.**
8. **Verify, don't claim.** Every phase closes with commands and real output.

---

## 3. Target architecture

PULSE stays a **modular monolith** with local-first execution. No microservices, no
message broker, no process split beyond what exists today (gateway/cron worker, web
server, TUI gateway listener, desktop Electron shell). The change is in *boundaries and
contracts*, not in deployment topology.

```
┌────────────────────────────── Surfaces (untrusted presentation) ──────────────────────────────┐
│ Desktop renderer (Electron)   TUI      Web dashboard     CLI      Messaging channels     ACP  │
│  · feature-owned stores       · JSON-RPC over WS (tui_gateway)  · HTTP /api/*    · adapters   │
│  · generated TS contracts     · session + profile keyed clients                               │
└───────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                            │ one typed contract per domain (versioned)
┌───────────────────────────────────────────▼───────────────────────────────────────────────────┐
│ Surface gateways (transport only: auth, profile scope binding, validation, serialization)    │
│ tui_gateway/    pulse_cli/web_routers/    pulse_cli/ (CLI)    gateway/ (platforms)   acp/     │
└───────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                            │ application services (use cases)
┌───────────────────────────────────────────▼───────────────────────────────────────────────────┐
│ Application / domain layer (bounded contexts)                                                 │
│                                                                                               │
│  Sessions & Chat      Knowledge (Brain)     **Life / Activity**      Workspace & Artifacts    │
│  (existing agent      (agent/brain:         (new pulse_life/)        (files, outputs, diffs)  │
│   turn loop, state)    vault/recall/etc.)                                                        │
│                                                                                               │
│  Capabilities & Catalog (skills, plugins, MCP, tools registry)                                │
│  Channels & Connectors (gateway platforms, messaging accounts)                                │
│  Profiles, Config & Secrets                                                                   │
│                                                                                               │
│  Shared services:  ModelGateway · Policy & Consent (pulse_policy) · Scheduler/Ticks · Events  │
└───────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                            │ ports (Protocol/ABC)
┌───────────────────────────────────────────▼───────────────────────────────────────────────────┐
│ Adapters / infrastructure                                                                     │
│ SQLite stores (per profile, WAL, migrations) · filesystem · model providers · OS automation   │
│ (macOS AppleScript adapters) · computer-use backends · channel transports · Electron IPC       │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Dependency rules (enforced, not aspirational)

- Surfaces may depend only on transport contracts. They never import domain internals.
- A domain may use another domain only through its published `contracts`/`service` API. It
  never reaches into another domain's store or private helpers.
- The core (`agent/turn_*`, `agent/conversation_loop.py`, `agent/system_prompt.py`,
  `agent/turn_context.py`, `agent/turn_finalizer.py`) depends only on core ports
  (`ModelInvoker`, `ApprovalPolicy`, `SessionContextSource`, `EventSink`, `Clock`).
  It must not import `pulse_life`, `pulse_policy` internals, `pulse_cli.web_routers`, or
  `apps.*`.
- `cron/` is a generic durable scheduler. It never imports a feature. Features register
  tick handlers through the runtime registry (see §3.6).
- `tools/computer_use/` never imports a feature. Authorization goes through the generic
  policy port (see §3.5).
- Enforced by a new static check, `scripts/check_architecture_boundaries.py` (AST import
  scan with a short explicit allowlist), run in the existing lint/CI lane alongside
  `scripts/check_profile_scope_patterns.py`.

### 3.2 Bounded contexts (ownership map)

| Context | Owns | Current home | Target home |
|---|---|---|---|
| **Sessions & Chat** | turn loop, prompt, compression, transcripts | `run_agent.py`, `agent/`, `pulse_state*.py` | unchanged; core boundary formalized |
| **Knowledge (Brain)** | vault, recall, encoding, consolidation, facts, prospects | `agent/brain/` (memory files) | unchanged; all `life_*.py` leave the package |
| **Life / Activity** | user intent for ongoing work: projects, focus, watch, app goals, drafts, reviews, optional OS integrations | `agent/brain/life*.py`, `life/` state dir, Life slices of `sidebar`/`web_routers` | **`pulse_life/`** + `$PULSE_HOME/life/life.db` |
| **Policy & Consent** | grants, approvals, budgets, audit | implicit in each feature | **`pulse_policy/`** (shared service) |
| **Model Gateway** | effective model route, invocation, usage metering, error typing | chat path + duplicated `life_gateway.py` | **`agent/model_gateway.py`** (service; keeps existing providers/resolvers underneath) |
| **Scheduler / Triggers** | durable cron jobs, tick fan-out, work queue | `cron/` | `cron/` + generic `TickRegistry` and `WorkQueue` provided by `pulse_runtime` (new small package) or `pulse_cli` bootstrap |
| **Channels & Connectors** | platform adapters, messaging accounts | `gateway/`, messaging routers | unchanged |
| **Capabilities & Catalog** | tools registry/toolsets, skills, plugins, MCP | `tools/`, `toolsets.py`, `skills/`, `plugins/` | unchanged |
| **Workspace & Artifacts** | generated files, diffs, previews, project files | `pulse_cli/web_routers/files.py`, desktop artifacts UI | unchanged, contracts documented |
| **Profiles, Config & Secrets** | profile context resolution, config, secret scopes | `pulse_constants.py`, `pulse_cli/config*`, `gateway` scope code | unchanged; every service accepts an explicit `ProfileContext` |

The redesign deliberately does **not** rename or reshuffle the stable, well-factored
parts of the tree (gateway platforms, tools registry, plugin surface, agent turn phases).
Touching them would add risk without addressing any finding.

### 3.3 Profile context is a parameter, not an environment lookup

New domain code (`pulse_life`, `pulse_policy`, `model_gateway`) receives a frozen
`ProfileContext(home, profile_name, config, secret_scope, clock)`:

- Constructed once at the transport boundary (`tui_gateway` RPC decorator, web router
  scope helper, cron scope, gateway turn scope, CLI command).
- Passed explicitly to services and repositories; thread/executor hand-offs pass the
  same context object.
- No calls to `get_pulse_home()` inside domain logic or repositories. Existing helpers may
  still be used by adapters that build a context from an already-bound scope.
- Test pattern: one test constructs two contexts (A and B) in the same process and
  interleaves operations; assertions prove zero cross-profile leakage.

### 3.4 The `pulse_life` package (bounded Life context)

```
pulse_life/
  __init__.py            # public API only
  contracts.py           # DTOs, command/event schemas, error enums (single source of truth)
  service.py             # use cases: enable/pause/resume, set_focus, grant_project, review_action, rate_draft, ...
  engine.py              # one tick step per profile; deterministic, idempotent, clock injected
  model.py               # pure domain entities + state machines (no IO)
  store.py               # SQLite repository; schema version + migrations; transactions
  budget.py              # per-capability and global usage ledger; reservations and limits
  triggers.py            # explicit, table-driven command intents (no free-text regex control plane)
  policy.py              # Life's PolicyExtension: how Life scopes grants for its own actions
  adapters/
    projects.py          # bounded folder scan + file recipes (existing life_autonomy/life_objectives logic)
    desktop_goals.py     # observe/decide/act loop over Computer Use (existing life_desktop logic)
    calendar.py          # macOS Calendar/Reminders — opt-in capability, disabled by default
    notes.py             # Apple Notes daily plan — opt-in capability, disabled by default
    model.py             # calls ModelGateway with Life's route
    events.py            # outbox → tui_gateway event publisher
  tests/                 # unit tests live in tests/pulse_life/ to mirror the tree
```

Rules:

- `contracts.py` is the only module transports and other domains import. Handlers never
  return raw dicts assembled ad hoc.
- `model.py` and `budget.py` are pure: no filesystem, clock, env or network. Tables and
  transitions are unit-tested directly.
- `store.py` is the only module that touches `life.db`. File artifacts (`finding-*.txt`,
  generated project outputs) remain on disk as artifacts; their manifest/metadata live in
  the DB.
- `engine.py` orchestrates; it never performs inference inside a DB transaction. Pattern:
  `claim task in transaction → release → call model adapter → commit outcome in new transaction`.
- `life_*.py` files are **deleted from `agent/brain/`** in the same change that moves their
  logic and tests. No compatibility re-export shims (per repo rule); only the external
  HTTP route keeps an alias for older installed desktop builds.

#### 3.4.1 Domain entities

| Entity | Key fields (conceptual) | Notes |
|---|---|---|
| `ActivitySettings` | `enabled`, `paused_reason`, `route`, `capabilities` | `enabled` is a DB row, not a marker file |
| `ProjectGrant` | `id`, `root`, `scope_hash`, `kinds`, `created_at`, `revoked_at`, `verification` | Revocation is a state change with history, never a row deletion |
| `Objective` | `id`, `goal`, `kind`, `state`, `attempts`, `evidence`, `verification`, `result_ref`, `project_id` | State vocabulary frozen from current code and pinned by migration tests |
| `Focus` | `id`, `text`, `direction`, `priority`, `model_route`, `next_run_at`, `automatic`, `created_at` | |
| `Watch` | `id`, `mode` (`timed`/`continuous`), `expires_at`, `last_scan_at` | |
| `Draft` | `id`, `kind`, `brief_hash`, `state`, `output`, `method`, `attempts`, `rating`, `expires_at` | Rating feeds Brain through the existing guarded outcome API |
| `DesktopGoal` | `id`, `app`, `goal`, `phase`, `next_run_at`, `pending_action_id` | macOS + Computer Use only |
| `ApprovalRequest` | `id`, `feature`, `action_class`, `args_hash`, `description`, `risk`, `expires_at`, `state` | Owned by `pulse_policy`; Life displays it |
| `CapabilityLink` | `name` (`calendar`, `notes`), `enabled`, `consent_version` | Off by default; separate consent |
| `UsageEntry` | `at`, `feature`, `kind` (`model_call`, `file_write`, `input`), `units`, `cost_estimate`, `route` | Powers budgets and the UI meter |
| `Event` | `seq`, `at`, `type`, `payload` | Durable outbox for timeline + UI invalidation |

All user-visible state is represented here. Anything derivable (pending counts, last
review summary, phase display) is computed, not stored twice.

#### 3.4.2 Tick algorithm (one per profile)

`pulse_life.engine.step(ctx, now)`:

1. Load settings; if disabled or paused (user pause or emergency stop), return
   `Disabled` without touching the model or files.
2. Evaluate due triggers from the DB (`next_run_at <= now`) — no wall-clock scans of JSON.
3. For each due item, build a typed `ActionIntent`; ask `pulse_policy` for authorization
   (`local_read`, `local_write`, `os_input`, `network_*`).
4. Authorized read-only/local deterministic steps run immediately (still idempotent by
   `(entity_id, state_version)` key).
5. Model-dependent work reserves budget, then is enqueued as a `WorkItem` on the durable
   queue. `step()` never blocks on inference.
6. Worker leases one `WorkItem` (lease + attempt stored in DB, `BEGIN IMMEDIATE`),
   executes outside any transaction, then commits the outcome, usage entry and event in
   one transaction. A crashed worker's lease expires and the item returns to `queued`
   (bounded retries, then `blocked` with a typed reason).
7. Every state transition appends an `Event`; the outbox dispatcher publishes to
   `tui_gateway` subscribers and the web event stream.

This preserves the existing hard-won property ("never hold the cron lock during
inference") while replacing fire-and-forget threads (`life.start_work`) with a wakeable
worker. HTTP handlers call `runtime.work_queue.wake(ctx)`, never spawn threads.

#### 3.4.3 Commands instead of regex triggers

`life_workspace.conversation()` currently interprets owner chat text with regexes and
Hinglish keyword lists. Target:

- The chat surface (or the agent, via one service call) explicitly submits
  `POST /api/life/intent {text}` **or** a typed command from the slash/command registry,
  e.g. `/life focus <text>`, `/life pause`, `/life project add`.
- `pulse_life.triggers` is a table of `(pattern, command_id, extractor)` used only for
  clearly scoped quick-phrases, with a fixed response (`{ok, kind, message, requires_ui}`).
  Anything that changes permissions is never inferred from phrasing: it opens an approval
  card in the UI instead.
- Starting a project, granting desktop access, or enabling calendar/notes requires the
  explicit UI/command flow, not a sentence typed in chat.

The existing behavior (a sentence in chat can set up background work) can be kept as a
**suggestion** mechanism: the intent recognizer proposes an action card ("Set up
background work for Project X?") and the user confirms. No silent grant.

### 3.5 Policy & Consent (`pulse_policy`)

One service owns every non-read-only or external side effect performed on the user's
behalf, whether initiated by the agent, a schedule, or a feature.

```
ActionIntent(feature, action_class, scope, args_hash, summary, ttl, single_use)
  action_class ∈ {local_read, local_write, network_read, network_write, external_send,
                  os_accessibility, os_input, destructive}
```

- `Policy.authorize(ctx, intent) -> Decision(grant_id, expires_at) | NeedsApproval(request_id) | Denied(code, hint)`
- `Policy.consume(ctx, grant_id, args_hash) -> ok | Denied` — **atomic single-use**
  consumption in the store transaction *before* dispatch. Crash after consume = action
  not replayed (fail-closed), matching current `life_inputs.consume` intent.
- `Policy.revoke(ctx, grant_id)` / `Policy.stop_all(ctx)` (global emergency stop plus the
  existing `agent.estop` as the first check in `authorize`).
- `Policy.audit(...)` appends immutable `PolicyEvent`s with actor, intent hash, decision,
  reason and timestamp (no secrets/args bodies).

Integration points:

- **Computer Use tool**: `tools/computer_use/tool.py` drops the
  `before_desktop_input` kwarg and the `agent.brain.life_inputs` import. Dispatch asks
  `policy.authorize(...)` for the action class; an approved single-use `os_input` grant
  authorizes exactly one dispatch and is consumed atomically. Feature-specific scoping
  (e.g., "navigation inside the currently observed app") is a `PolicyExtension`
  registered by `pulse_life` at bootstrap; the tool knows only the protocol.
- **Tools approval**: `tools/approval.py` and the existing unattended-context gate become
  consumers of `pulse_policy` (the `deny` unattended mode stays as a hard deny on top).
- **Life**: every project write, desktop input, model call, calendar/notes call goes
  through `authorize`; the engine never bypasses policy to call an adapter.
- **UI**: approvals are first-class objects from the policy service; the desktop
  "single-use review" card, CLI prompt and TUI prompt render the same `ApprovalRequest`.

Budgets are part of the same ledger: `UsageEntry` records every model call with feature,
route, token counts and cost estimate when available. Limits are configured per feature
(and optionally global) in `config.yaml`, defaulted explicitly in code, shown in the UI,
and enforced before reservation. Removing or adding a cap is a visible configuration
change — never an invisible constant change.

### 3.6 Model Gateway (`agent/model_gateway.py`)

One service resolves and invokes models for every non-chat and chat caller that opts in;
chat keeps its existing provider loop and caching behavior, calling the same resolver
functions underneath.

- **Route** is explicit: `Route(mode="active")` follows the profile's active chat model,
  or `Route(mode="pinned", provider=…, model=…)`.
- **Validation at write time**: saving a pinned route calls `resolve_runtime_provider`
  with the profile context and rejects unresolved combinations. `provider="auto"` is
  never persisted. The UI's "Use same model as chat" writes `mode="active"`.
- **Invocation**: `invoke(ctx, route, request, budget)` returns a typed result or a typed
  error (`provider_not_configured`, `model_unavailable`, `invalid_model_output`,
  `route_changed`, `cancelled`, `expired`). It validates structured JSON itself and
  returns `invalid_model_output` — no feature re-parses error text.
- **Metering**: writes a `UsageEntry` for every call.
- **Scope**: resolves credentials inside the caller's `ProfileContext`; no module-level
  cached keys; tests cover A→B→A profile resolution.

`pulse_life/adapters/model.py` is a thin adapter over this service. `life_gateway.py` is
deleted.

### 3.7 Persistence rules

- Structured state: SQLite (WAL, `foreign_keys=ON`, per-profile file, `0600` in a `0700`
  dir), with `schema_migrations` table and forward-only numbered migrations. One writer
  connection per process, serialized via a lock; readers via thread-local connections.
- No ad-hoc `writer.lock` SQLite hacks, no read-modify-write of whole JSON documents for
  live state. JSON remains for export/backup and human-readable config only.
- Human-readable knowledge (Brain vault, Obsidian-compatible Markdown) stays as-is —
  it is explicitly the authoritative store for memory and is not moved into SQLite.
- Life v0 → v1 migration: read `enabled`, `work.json`, `reviews.json`; validate shapes;
  write rows in one transaction; keep a timestamped backup copy of the old files; verify
  entity counts and IDs; expose `pulse life migrate --dry-run` and `--report`; old files
  are moved (not deleted) to `life/legacy-v0/` after a successful verification run.
- Generated artifacts (`finding-*.txt`, generated project files) stay files; the DB stores
  their hashes/paths for verification and the UI.

### 3.8 External OS capabilities are opt-in capability packs

Calendar/Reminders (`life_mac.py`) and Apple Notes (`life_agenda.py`) are not part of
the Life core. Target shape:

- Each is a capability adapter under `pulse_life/adapters/`, described by a manifest:
  name, purpose, OS support (`darwin`), data read, data written, trigger types, model
  use, and the consent text.
- **Disabled unless explicitly enabled** in Settings → Life → Integrations, with a
  dedicated consent toggle. Given the owner already said calendar/reminders are not
  wanted, they ship off and unadvertised; removal is acceptable in Phase 4 if no user
  relies on them (decide with the owner; do not silently keep them active).
- AppleScript is executed via a subprocess adapter using argv-passed, escaped strings
  (never string-built scripts interpolating user text), with explicit timeouts, no
  network, and injectable clock/runner for tests.
- Tests: script-builder unit tests (escaping, event names with quotes/newlines),
  integration with a fake runner, macOS-marked live smoke test using `platforms("macos")`.

### 3.9 Contracts and surface APIs

- One namespace per domain, e.g. `life.snapshot`, `life.command`, `life.events.subscribe`,
  `policy.approvals.list`, `policy.approval.decide`, `model.route.set`. Legacy HTTP
  `/api/brain/life*` stays as an alias to the new router (`pulse_cli/web_routers/life.py`)
  for currently installed desktop builds; it is removed when the minimum supported
  desktop version carries the new client.
- `contracts.py` defines Python dataclasses/TypedDicts + JSON schema; a single generator
  (checked into `scripts/`) emits TypeScript types into `apps/desktop/src/api/contracts/`
  (or `apps/shared`). A parity test serializes fixture DTOs and validates against the TS
  schema; no test reads source text.
- Error responses use `{code, message, hint?, retryable}`; UI maps `code` to localized
  copy with an action. Generic catch-alls are forbidden; unexpected errors log a
  correlation id that is shown to the user for diagnostics.
- Event names are dot-namespaced, versioned only additively; payloads carry ids, not
  secrets.

### 3.10 Core integration points (the only touch points)

| Core surface | Before | After |
|---|---|---|
| `agent/brain/session.py` recall | imports `life_workspace.awareness` when platform is desktop | core asks registered `SessionContextSource`s for per-turn context (Life registers one); still per-turn only, cache-safe; no direct feature import |
| `tools/computer_use/tool.py` | Life-specific kwarg + import + `local_elements_only` capture mode | generic `ApprovalPolicy` port; capture mode stays a generic backend capability (`ax` elements only) with tests; no feature import |
| `cron/scheduler_tick.py` | imports `agent.brain.life.schedule_pass` | calls `runtime.ticks.run_due(ctx)`; Life registers its handler at bootstrap (same pattern as existing gateway hooks) |
| `pulse_cli/web_routers/status.py` | Life endpoints inline | moved to `pulse_cli/web_routers/life.py`; status router stays status-only |
| `agent/brain/life*.py` | 14 modules in memory package | moved to `pulse_life/`, deleted from `agent/brain/`; tests moved to `tests/pulse_life/` |

### 3.11 What we deliberately do not change

- The agent turn loop, prompt assembly, compression, tool registry/discovery, plugin ABCs
  and skill format. They are the product's moat and the invariants are already encoded.
- Gateway platform adapters, MCP client, provider resolver internals (we wrap them).
- The Brain Markdown vault and its Obsidian compatibility.
- Existing route paths that user data or installed builds depend on (they get aliases).

---

## 4. Verification & quality gates

| Layer | Required proof |
|---|---|
| Pure domain (`pulse_life.model`, `budget`, `triggers`, `pulse_policy` decisions) | Table-driven unit tests; state-machine transition matrices; no IO |
| Store | Migration tests v0→v1 (including malformed/duplicate/partial states), transaction rollback, atomic single-use consume under concurrency (two threads, one winner) |
| Contracts | Schema round-trip, unknown-field handling, TS/Python parity fixtures, error-code exhaustiveness |
| Model Gateway | Route validation tests (`auto` rejected at save, active route follows chat, pinned route resolves), typed error mapping, usage entry written |
| Policy | Approve/deny/expire/revoke/consume-once; emergency stop denies everything; unattended `deny` context overrides grants |
| Profile scope | A→B→A interleaved operations in one process with two `ProfileContext`s; background worker carries the same context |
| Adapters | Fake-runner tests (AppleScript escaping, argv), computer-use tool tests asserting a single-use grant authorizes exactly one dispatch and nothing else |
| Integration | Real imports against a temp `PULSE_HOME`; scheduler tick registry end-to-end; HTTP/RPC contract through the real app object |
| Desktop | Vitest for layout-mode resolver, store contracts, i18n key coverage, a11y roles; Playwright journeys using accessible names (see 02-ux.md) |
| Static | `scripts/check_architecture_boundaries.py`, existing profile-scope lint, i18n literal lint for nav/IA files |

Process gates ("definition of done") for every implementation PR:

1. Behavior change has 1–2 invariant tests (not change-detectors), proven to fail before.
2. Commands run and output included in the PR/commit message; nothing claimed unrun.
3. Docs updated in the same change (`docs/pulse-life.md`, `DESIGN.md`, `AGENTS.md`
   routing if a file moved).
4. e2e selectors use roles/accessible names; any label rename updates the spec in the
   same change.
5. No new feature-specific hooks in core; boundary check passes.
6. User data migration is additive, backed up, dry-runnable and verified.

---

## 5. Migration roadmap

Each phase is shippable, reversible and independently verifiable. Do not start the next
phase with red tests from the previous one.

### Phase 0 — Make truth easy (small, immediate)
- Restore navigation/layout visibility (UX doc §5) and update the stale e2e selectors,
  fixing the currently broken Playwright spec.
- Correct `docs/pulse-life.md` and `docs/project-execution.md` to match shipped behavior
  (gateway model, actual caps, Life naming).
- Add tests that pin current behavior of the 5 audited commits *before* refactoring
  (gateway `select`/`complete` around `auto`, desktop single-use `authorized/consume`,
  desktop loop decision parsing, calendar/notes script builders, tick trigger).
- Provide a working test environment recipe/check for this checkout (`scripts/run_tests.sh`
  with the PM-built `.venv`; document the exact commands used).
- Exit criteria: full relevant test files green; no stale UI label in e2e; docs match code.

### Phase 1 — Bounded Life context (behavior-preserving extraction)
- Create `pulse_life/` with `contracts.py`, `model.py`, `store.py` (schema v1), `engine.py`.
- Move the existing automation logic into adapters/engine, delete `agent/brain/life*.py`,
  move tests under `tests/pulse_life/`.
- Add tick registry and worker queue; replace fire-and-forget `start_work` threads.
- Move Life endpoints to `pulse_cli/web_routers/life.py` with `/api/brain/life` alias.
- Replace `session.py` / `computer_use` imports with the generic ports of §3.10.
- Migration command for v0 JSON → v1 DB.
- Exit criteria: behavior parity tests pass; boundary lint passes; migration verified on
  a copy of a real v0 state and a synthetic matrix; old files preserved under `legacy-v0/`.

### Phase 2 — Model Gateway + Policy & Consent
- Introduce `agent/model_gateway.py`; route Life through it; remove `life_gateway.py`;
  reject `auto` at save time; meter usage.
- Introduce `pulse_policy/`; migrate desktop single-use approvals and tools approval to
  it; delete `life_inputs.py`; remove `before_desktop_input` from the tool.
- Add budgets/usage ledger with UI-visible settings and defaults.
- Exit criteria: policy decision matrix tests, concurrency test for single-use consume,
  computer-use integration test, usage ledger assertions, UI shows meter and approvals.

### Phase 3 — Durable event timeline
- Durable `events` table + outbox publisher; snapshot APIs become thin projections.
- Desktop Life surfaces consume events for invalidation (replacing polling-only refresh).
- Exit criteria: event replay/rebuild tests; UI updates from event stream; drop-in
  compatibility with snapshot refresh as fallback.

### Phase 4 — Experience implementation (see 02-ux.md)
- Vocabulary, IA, layout modes, Activity screens, Chat approval cards, Brain/Artifacts/
  Scheduled/Capabilities/Settings/Onboarding, a11y/i18n/perf passes.
- Exit criteria: UX acceptance checklist + Playwright journeys + a11y checks green.

### Phase 5 — Legacy removal & hardening
- Remove `/api/brain/life` alias once minimum desktop version is past the migration.
- Decide calendar/notes capability fate with the owner (default off; remove if unwanted).
- Remove `tier`/policy shadowing code paths, dead stores and stale docs.
- Exit criteria: boundary lint, docs check, no dead code for removed features.

---

## 6. Finding → decision → verification (traceability)

| Finding | Architecture decision | Proof required |
|---|---|---|
| F1 cross-domain imports | §3.1 dependency rules, ports in §3.10, boundary lint | boundary lint in CI + port tests |
| F2 overlapping autonomy/budgets/threads | one `pulse_life.engine` state machine + durable queue + budget ledger | engine idempotency tests, worker lease tests, budget tests |
| F3 untyped dicts/string actions | domain contracts + generated TS + typed error codes | contract parity tests, error-code enum test |
| F4 duplicated model routing | `ModelGateway` with explicit route modes; no persisted `auto` | route validation tests, A→B→A scope test |
| F5 ad-hoc persistence | SQLite v1 store, migrations, backup/verify, legacy archive | migration matrix tests + dry-run report |
| F6 hidden navigation/options | UX doc §5: all destinations always visible; layout modes never remove features | Playwright nav visibility tests in every layout mode |
| F7 missing tests/stale e2e | layer proof table + DoD gate + Phase 0 safety net | each phase exit command/output |
| F8 docs drift | docs ownership + same-change doc updates | review checklist; corrected docs in Phase 0 |

---

## 7. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Behavior drift during Phase 1 extraction | Phase 0 characterization tests first; adapters keep pure logic unchanged where possible; no user-data deletion |
| Profile leakage in workers/RPC | `ProfileContext` passed explicitly; A→B→A tests; existing scope lint extended |
| Prompt-cache regression from context sources | Life context remains per-turn only; test asserts system prompt bytes stable across turns |
| Migration data loss | Read-only legacy files, backup copy, dry-run + verification counts, move not delete |
| Paid-model usage increase after cap removal | Budget ledger + visible, explicit limits; reservation fails closed with a clear reason |
| Scope creep | phases are fixed deliverables; anything not in §3 is explicitly out of scope |
