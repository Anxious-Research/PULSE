# PULSE Target Architecture — Redesign v2 (Full-Repo)

Status: **design specification; Phase 0 landed, Phase 1 API spine implemented (see README)**
Baseline audited: `main` @ `45f7178d` (2026-12-19)
Companions: [README.md](./README.md) · [02-ux.md](./02-ux.md) (IA, screens, interaction) · [03-visual-language.md](./03-visual-language.md) (new visual language)

This is the **bold, full-repo** architecture target. It supersedes the narrower v1 draft
scope (which redesigned only the Life feature and left the rest of the tree alone). Here
**every subsystem gets a target design** — agent core, tools/capabilities, plugins,
skills, memory, automation, models, gateway/channels, state, API, surfaces and
observability — while PULSE's hard invariants (prompt caching, narrow core waist, profile
scope, local-first) are kept as design constraints, not bent to fit a diagram.

"Full-repo redesign" here means **complete target architecture + an incremental,
independently verifiable migration**. It is not a big-bang rewrite; every phase is
strangler-style, with characterization tests and reversible steps. No claim of
implementation is made: only the design is complete.

---

## 1. Current state — what needs redesign across the whole repo (evidence)

Baseline scale (source, excluding tests): `agent/` + `run_agent.py` ≈ 117k Python lines,
`tools/` ≈ 102k, `gateway/` ≈ 62k, `tui_gateway/` ≈ 34k, `cron/` ≈ 17k, `pulse_cli/` =
632 files, `plugins/` = 241 files, `apps/desktop/src` = 2,706 TS/TSX files (341 store
files, 50 app dirs, ~29 MB). The repo is not small; the redesign's leverage is in
boundaries and contracts, not in adding more files.

### F1. Architecture rules live in prose, not in enforced boundaries
`AGENTS.md` and its area files describe good invariants, but nothing structural stops a
feature from importing another domain's internals. Concrete breaches already present:

| Breach | Location |
|---|---|
| Memory recall imports the automation feature | `agent/brain/session.py:413-418` (`life_workspace.awareness`) |
| Core Computer Use tool imports Life approval internals and carries a feature-specific kwarg | `tools/computer_use/tool.py:346-351` (`before_desktop_input`, `life_inputs.authorized`) |
| Generic scheduler imports a feature on every tick | `cron/scheduler_tick.py:62-67` (`agent.brain.life.schedule_pass`) |
| Life HTTP endpoints live inside the status router | `pulse_cli/web_routers/status.py:914-943` |
| A feature domain (14 modules, 2,857 lines) lives inside the memory package | `agent/brain/life*.py` |

Without enforced dependency rules the next feature repeats the pattern.

### F2. Capability surface is fragmented across five registries and string lists
Tools register via `tools/registry.py` imports; toolsets are Python string lists in
`toolsets.py` (`_PULSE_CORE_TOOLS`, `TOOLSETS`); skills are prompt assets with frontmatter;
plugins have their own loader/contracts (`plugins/`, `plugin-catalog/`); MCP servers come
through the catalog (`optional-mcps/`); channel platforms have separate adapters
(`gateway/platforms/`). There is no single **capability manifest** describing
identity, version, parameters, required permissions, availability (process vs session),
execution target, or health. Consequences:

- Availability logic is split across `check_fn` hints, env keys, toolset resolution, and
  per-session platform checks — prone to the "works only when PULSE_DESKTOP=1" class of
  bug that `AGENTS.md` warns about.
- Permissions are implicit: a tool can write files, run shell, drive the screen or send
  messages without declaring it in one machine-checkable place.
- Nothing can enumerate "what can PULSE do right now, with which permissions, where" —
  needed for UI, audit, plugin safety and policy.

### F3. No single typed application API; transports grew feature by feature
Surfaces reach the core through different, hand-maintained paths: CLI mixins and slash
dispatch; FastAPI routers under `pulse_cli/web_routers/` (e.g. the Life endpoints above);
JSON-RPC methods in `tui_gateway/methods_*.py`; scheduler/worker internals; channel
adapters calling agent/gateway functions; the ACP adapter. Contracts are hand-written on
both sides (the desktop's `Life` TypeScript type mirrors `life.snapshot()` dicts with
optional fields). There is no versioned schema, no generated client, no single
error model.

### F4. State is spread over unrelated storage mechanisms
- Session/transcript SQLite store behind the `pulse_state.py` facade (+21 siblings).
- Per-feature JSON documents with ad-hoc locking: `$PULSE_HOME/life/work.json`,
  `reviews.json`, marker files `enabled`/`durable`, `writer.lock` (SQLite used as a mutex
  around JSON read-modify-write in `life_work.edit`).
- Plugin storage (`plugins/plugin_storage.py`), plugin state, cron job JSON, config
  (`config.yaml`), secrets (`.env`/keychain), user themes, skill/plugin catalogs, Brain
  Markdown vault, caches.
No shared schema/migration discipline, no transactional link between a feature state
change and the event that tells the UI about it, and derived state is often stored next
to durable user intent.

### F5. Inference paths are fragmented
Model calls happen through the chat turn loop, auxiliary client, compression, background
memory review, embeddings, provider plugins and a feature-specific duplicate runtime in
`agent/brain/life_gateway.py`. Routing, credential resolution, streaming, cancellation,
retries, structured-output validation, usage/cost accounting and budget enforcement are
implemented (or omitted) separately per path. Known failure: Life persists
`provider: "auto"` when no chat provider is configured (`life_gateway.py:17`) and then
raises `"Choose a provider"` on every run (`:47-48`).

### F6. Automation/scheduling is three mechanisms pretending to be one
Cron jobs (`cron/`), Life's five overlapping mechanisms driven from
`life_work.work_once()` (`agent/brain/life_work.py:348-422`), and fire-and-forget daemon
threads (`agent/brain/life.py:213-229` called from HTTP requests and scheduler ticks).
Budgets are inconsistent (`MAX_CALLS` removed for desktop/focus while
`life_autonomy.py:27,169` keeps `MAX_DAILY = 12` for project objectives). Triggering is
split between explicit actions, ticks and regex parsing of chat text
(`life_workspace.conversation`, `life_desktop.START/STOP`, `life_mac.configure`,
`life_agenda.configure`). There is no durable work queue, no unified run/audit history,
and no generic automation definition a user could inspect.

### F7. Extension platform lacks a modern host contract
Plugins are Python code loaded in-process with varying registration styles; a plugin can
touch core internals because there is no versioned host API boundary with declared
permissions. Skills and MCP are separate worlds from plugins. Install/update/catalog
exists (`plugin-catalog/`, `optional-skills/`, `optional-mcps/`), but the contract surface
is not designed as one platform: no capability permissions, no lifecycle contract, no
optional isolation, no signed/allow-listed versioned API surface.

### F8. The turn engine is implicit in control flow
`run_agent.py` + `agent/turn_*.py` + `agent/conversation_loop.py` work and are carefully
engineered around caching and alternation, but the phases exist as cooperating functions
and module-level state rather than explicit stages with typed inputs/outputs and ports.
Testing cache safety, approval placement, context sources and event ordering relies on
large integration setups and historical knowledge encoded in comments/`AGENTS.md`.

### F9. Life/Activity is not a domain (details from the audit)
- Untyped dict snapshot (~20 keys) and stringly-typed `change(action, id, value)` across
  ~40 actions (`agent/brain/life.py:75-171`).
- Errors collapse to generic strings (`life_desktop.py:239-241`).
- Calendar/Notes/Desktop OS integrations are regex-triggered and woven into the core
  loop, not opt-in capabilities.
- Five audited commits (`30d8d213` → `45f7178d`): 16 files, +981/−96, **0 new tests**; no
  test references `life_mac`, `life_agenda`, `life_desktop`, `life_inputs`, `life_gateway`.
- `docs/pulse-life.md` contradicts shipped behavior (Ollama models, "Activity", a 12/day
  worker budget that no longer applies to desktop/focus).

### F10. Surfaces own policy and hand-mirror contracts
- `DEFAULT_INTERFACE_MODE = 'simple'` (`apps/desktop/src/store/interface-mode.ts:42`)
  plus a `SIMPLE_POLICY` table shadows user preferences for terminal/files/review/status
  bar; sidebar rows are tagged `tier: 'advanced'` (`sidebar/index.tsx:240-254`), hiding
  Artifacts and Scheduled by default.
- Hardcoded English `Life`/`Brain` labels bypass i18n (`sidebar/index.tsx:1693-1746`).
- Stale Playwright selectors (`apps/desktop/e2e/life.spec.ts:11,16,144` still search
  `Activity`, `Local Ollama model`, `Focus model`).
- 341 store files with feature-owned nanostores is a workable model, but contracts to
  the backend are hand-maintained types; there is no generated API client, so drift is
  invisible until runtime.

### F11. Observability and audit are incomplete
Logs exist (`agent.log`, `errors.log`, `gateway.log`), but there is no cross-cutting
correlation schema (profile, session, turn, tool call, approval, automation run, model
call), no durable activity event stream the surfaces can trust, no unified usage/cost
ledger, and no append-only audit of permission decisions. This made the last audit rely
on static reading rather than evidence the system itself could have produced.

### F12. Verification and documentation discipline is not enforced
~39k tests exist, yet features can merge with zero new tests and docs that contradict
the code. This checkout has no runnable pytest/node environment, and there is no gate
requiring a working verification recipe in the PR. "Runtime testing nahi hui" was
disclosed but still shipped.

---

## 2. Design stance

**Bold target, disciplined path.** Every area below is redesigned on paper; delivery is
a sequence of small, shippable extractions. Three rules govern the whole programme:

1. **Kernel owns mechanisms; domains own meaning; surfaces own presentation.**
   Mechanisms that every feature needs (profiles, storage, events, policy, models,
   capabilities, automation runtime, API) live once in a kernel. Product features
   (chat, knowledge, Life, workspace, channels, catalog) are domains composed from them.
   Surfaces never reach past the API.
2. **Every edge is typed and every side effect is authorized + evented.** Anything
   crossing a boundary has a schema; any action that writes, spends, sends or drives the
   OS passes policy and produces an event.
3. **No invariant is traded for elegance.** Prompt caching, narrow tool schema,
   per-profile isolation, local-first and the existing public tool names stay intact.
   The redesign makes them structural and testable.

---

## 3. Non-negotiable invariants (kept from the existing constitution)

1. **Per-conversation prompt cache is sacred.** No mid-conversation mutation of stable
   prefix/toolsets/memory; only per-turn context changes. Stable prefix is built once per
   session and byte-compared in tests.
2. **Narrow core waist.** New capability is a manifest-registered edge capability (tool,
   service-gated, skill, plugin, MCP) — not a new field in the core schema unless it is
   fundamental.
3. **Surface capability is a property of the session**, never a process env var.
4. **Profile scope is explicit** on every thread, tick, RPC, worker and child process.
5. **Secrets stay in the secret store**; never in state stores, events, logs or model
   context (credentials are injected at the egress adapter).
6. **User data is never deleted by the system or a refactor**; migrations are additive,
   backed up, dry-runnable and verified.
7. **One source of truth per concern; caches are rebuildable** (Brain Markdown vault and
   SQLite indexes follow this already).
8. **Verify, don't claim.** Every phase closes with commands and real output.

Added by this redesign:

9. **Kernel mechanisms are feature-agnostic.** `cron`, `computer_use`, `session recall`
   and the API layer never import a product domain.
10. **Declare before you act.** Every capability declares its permissions and execution
    target in a manifest; the UI can show it, policy can enforce it, audits can verify it.
11. **Events after commit.** State changes and their events commit in one transaction
    (outbox); surfaces reconcile from events, never by guessing.
12. **Docs and tests are part of the product.** A change without its verification recipe
    and doc update is incomplete.

---

## 4. Target architecture

### 4.1 System shape

```
┌──────────────────────────────── Surfaces (presentation only) ────────────────────────────────┐
│ Desktop (Electron + React)    TUI (Ink)     Web dashboard      CLI        Channels      ACP    │
│  · generated API client        · same client bundles           · thin commands / attach        │
│  · design tokens (Quiet Signal) · event-driven stores          · no domain logic in surfaces   │
└───────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                │  Pulse API v1  (JSON-RPC over WS + HTTP/SSE, one schema)
┌───────────────────────────────────────────────▼───────────────────────────────────────────────┐
│ Pulse Runtime — transport edge (auth, profile binding, rate limits, validation, streams)     │
│ tui_gateway/  (WS/JSON-RPC)     pulse_cli/web_routers/ (HTTP)    pulse_cli/ (CLI attach)      │
│ gateway/ platform adapters      acp_adapter/                     cron/ entry (ticker)         │
└───────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                │  application services (typed methods)
┌───────────────────────────────────────────────▼───────────────────────────────────────────────┐
│ PULSE KERNEL (pulse_kernel/) — feature-agnostic mechanisms                                    │
│                                                                                               │
│  Identity & Config        Profile Store            Event Bus & Activity     Pulse API         │
│  (profiles, settings,     (pulse.db, migrations,   (outbox, subscriptions,  (schemas, errors,  │
│   secrets vault)           repositories)            timeline, usage)          method registry)│
│                                                                                               │
│  Model Gateway            Policy & Consent         Capability Platform      Automation Runtime│
│  (routes, invoke/stream,  (grants, approvals,      (manifests, resolver,    (definitions,     │
│   usage, budgets)          budgets, audit, estop)   execution, bundles)       triggers, queue, │
│                                                                               runs, built-ins) │
└───────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                │  domain services use kernel ports only
┌───────────────────────────────────────────────▼───────────────────────────────────────────────┐
│ DOMAINS (pulse_domains/) — product meaning                                                    │
│                                                                                               │
│  Chat / Sessions          Knowledge (Brain)       Life / Activity           Workspace &       │
│  (Turn Engine,            (vault, recall,         (projects, focus, watch,   Artifacts        │
│   transcripts, search)     encoding, review,       drafts, app goals,        (files, diffs,    │
│                            facts, prospects)       opt-in OS integrations)    previews)       │
│                                                                                               │
│  Channels                 Catalog                 System                                       │
│  (channel manager,        (skills, plugins, MCP,  (bootstrap, health,                         │
│   routing, delivery)       connector directory)    diagnostics, updates)                       │
└───────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                │  ports (Protocol/ABC)
┌───────────────────────────────────────────────▼───────────────────────────────────────────────┐
│ Adapters / infrastructure                                                                     │
│ SQLite stores · filesystem & artifact blobs · model provider SDKs · OS automation (argv-safe) │
│ computer-use backends · channel transports · MCP transports · Electron IPC bridge             │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Package tree (target) and mapping from today

New packages are introduced alongside the existing tree; each extraction PR moves a
module and updates **all** importers in the same change (no compatibility re-export
shims for internals — repo rule). Existing public names that outside users rely on
(tool names, CLI commands, plugin-facing SDK, route paths) are kept via explicit,
versioned external contracts.

```
pulse_kernel/                # feature-agnostic runtime mechanisms
  profile.py                 #   ProfileContext: home, profile, config view, secret scope, clock
  identity/                  #   profiles, connections, typed settings schema + UI metadata
  secrets/                   #   secret vault adapter (env/keychain), scoped access
  store/                     #   SQLite engine, migration registry, repository base, backup helpers
  events/                    #   Event envelope, outbox, bus, subscriptions, activity projections
  policy/                    #   ActionIntent, Grant, ApprovalRequest, UsageLedger, audit, estop
  models/                    #   ModelGateway: routes, invoke/stream, typed errors, cancellation
  capabilities/              #   CapabilityManifest, registry, resolver, executor, bundles
  automations/               #   AutomationDef, trigger engine, durable queue, worker, run log
  api/                       #   Pulse API v1: schemas, method registry, error model, auth scopes
pulse_domains/
  sessions/                  #   transcript store facade (wraps pulse_state until merged into pulse.db)
  chat/                      #   Turn Engine stages + context sources + streaming events
  knowledge/                 #   Brain service API over the Markdown vault & index
  life/                      #   Life domain: model, project scans, focus, drafts, adapters
  workspace/                 #   project folders/grants, artifacts, files, diffs, previews
  channels/                  #   channel manager, session routing, adapter SDK (wraps gateway/)
  catalog/                   #   skills, plugins host, MCP client, connector directory
  system/                    #   bootstrap, health, diagnostics, updates, migrations at startup
pulse_ext/                   # PUBLIC extension SDK: plugin host API v1, manifest schemas, test kit
pulse_cli/, tui_gateway/, gateway/, cron/, acp_adapter/   # thin transports over Pulse API/runtime
apps/desktop, ui-tui, web/   # surfaces; contracts generated from pulse_kernel.api/schemas
tools/computer_use/          # stays an execution backend; becomes a capability adapter, no feature imports
agent/brain/                 # becomes the Knowledge vault engine only; life_*.py leave
```

Mapping of today's areas:

| Today | Target owner |
|---|---|
| `run_agent.py`, `agent/turn_*`, `agent/conversation_loop.py`, `agent/system_prompt.py`, `agent/turn_context.py`, `agent/turn_finalizer.py` | `pulse_domains/chat` Turn Engine; provider/model pieces move under `pulse_kernel/models` adapters |
| `agent/brain/*` (memory files) | `pulse_domains/knowledge` (vault engine stays; `life_*.py` move to `pulse_domains/life`) |
| `agent/brain/life*.py`, Life endpoints, Life state dir | `pulse_domains/life` built on kernel automations/policy/models/events |
| `tools/*`, `toolsets.py`, `model_tools.py`, `tools/registry.py` | `pulse_kernel/capabilities` (registry/resolver/executor) + manifests wrapping existing tool implementations |
| `skills/`, `plugins/`, `optional-skills/`, `optional-mcps/`, `plugin-catalog/` | `pulse_domains/catalog` + `pulse_ext` host API |
| `plugins/memory/*`, `plugins/model-providers/*`, `plugins/context_engine/*` | catalog adapters behind kernel ports (memory provider, model provider, context engine) |
| `pulse_state.py` + siblings | `pulse_domains/sessions` repository; storage tables migrate into `pulse.db` |
| `pulse_cli/web_routers/*`, `tui_gateway/*` | transport adapters over Pulse API v1; one router/method namespace per domain |
| `gateway/*`, `gateway/platforms/*` | `pulse_domains/channels` + adapter SDK; platform adapters stay in `gateway/platforms/` |
| `cron/*` | `pulse_kernel/automations` (cron becomes one trigger type and one built-in job kind) |
| `pulse_platform/*`, `pulse_constants.py`, `pulse_logging.py` | remain infrastructure primitives consumed by `pulse_kernel/profile` & logging |
| `apps/desktop`, `ui-tui`, `web` | surfaces on generated Pulse API clients + design system (`03-visual-language.md`) |

### 4.3 Runtime and process model

- **One `PulseRuntime` facade per process**, assembled at bootstrap (`pulse_domains/system`):
  profile store, event bus, model gateway, policy engine, capability registry, automation
  scheduler/worker pool, API method registry. Existing long-running entry points
  (`pulse gateway run`/gateway daemon, web server, `tui_gateway` JSON-RPC server, cron
  ticker) become transport hosts over this runtime; embedded CLI (`pulse chat`, one-shot
  commands) constructs the same runtime in-process. Same deployment topology as today —
  no new mandatory daemon.
- **Profile multiplexing stays** (one process may serve several profiles). Every runtime
  call carries a `ProfileContext` built at the transport boundary from the existing scope
  helpers; kernel services never call `get_pulse_home()` or read `os.environ` for config.
  Worker threads and async tasks receive the context explicitly; tests interleave two
  contexts A→B→A.
- **Worker model:** the automation runtime owns a small bounded worker pool (per process)
  that leases work items from the durable queue in SQLite. HTTP handlers and ticks only
  `enqueue` + `wake`; they never spawn inference threads. Leases expire; retries are
  bounded; terminal failures land in `blocked` with a typed reason. Inference runs outside
  DB transactions (preserves the existing "never hold the lock during model call" rule).
- **Crash model:** state is durable at every transition; on startup the runtime reconciles
  expired leases, resumes queued work, emits `system.recovered` and reports diagnostics.
  No work is lost because a thread vanished.
- **Graceful shutdown:** stop accepting API calls → cancel in-flight model requests at
  safe boundaries → release leases (mark queued) → flush outbox → close DB.

### 4.4 Pulse API v1

One versioned, typed application API for **all** surfaces.

- **Namespaces:** `sessions.*`, `chat.*`, `knowledge.*`, `life.*`, `automations.*`,
  `capabilities.*`, `policy.*`, `models.*`, `workspace.*`, `channels.*`, `catalog.*`,
  `settings.*`, `system.*`.
- **Methods** are declared once in `pulse_kernel/api/methods/<ns>.py` with request/response
  schemas and auth scope. Transports are generated adapters:
  - JSON-RPC over WebSocket (desktop/TUI; existing `tui_gateway` transport upgraded),
  - HTTP `GET/POST /api/v1/<namespace>/<method>` + SSE `/api/v1/events` (web, remote),
  - in-process Python calls (CLI one-shots, channel adapters).
  One canonical mapping (method name → HTTP path → RPC name) checked by contract tests.
- **Schemas:** typed models (pydantic v2 where already used by the web stack) in Python;
  `scripts/gen_api_contracts.py` emits TypeScript types + a typed client into
  `apps/shared/src/api/` (consumed by desktop/TUI/web). CI fails on drift via fixture
  round-trip tests, not source-text tests.
- **Long-running work never blocks a request:** methods return an `operation_id` / entity
  and results arrive as events (`life.draft.ready`, `automation.run.finished`). Snapshot
  methods exist for initial render and reconnect recovery.
- **Errors:** `{code, message, hint?, retryable, trace_id}`; closed enum of codes
  (`invalid_request`, `not_found`, `conflict`, `permission_required`, `policy_denied`,
  `expired`, `provider_unavailable`, `invalid_model_output`, `rate_limited`,
  `cancelled`, `internal`). UI maps codes to localized copy + action; trace ids link to logs.
- **Events:** `{seq, type, version, at, profile_id, session_id?, correlation…, payload}`.
  Durable outbox table → dispatcher → subscribers (WS/SSE) with resume tokens
  (`events.subscribe {after_seq}`). At-least-once delivery, idempotent client reducer.
  Naming: `<domain>.<entity>.<verb>` (`policy.approval.created`, `life.focus.updated`,
  `automation.run.finished`, `chat.turn.delta`).
- **Auth scopes:** local IPC/loopback desktop and CLI; token-scoped remote; channel
  adapters authenticate per platform; every method declares required scope and whether
  it accepts a `profile` parameter.

### 4.5 Kernel services

#### 4.5.1 Identity, Config & Secrets
- Typed settings registry (name, type, default, description, scope, whether restart
  needed, UI section) is the single source for `config.yaml` validation, defaults,
  migrations and the Settings UI schema exposed via `settings.schema`.
- Profile identity and connection descriptors stay as today; `ProfileContext` packages
  them. Secrets live in the existing secret store; kernel exposes scoped getters; events
  and logs redact by key allow-list.

#### 4.5.2 Profile Store (`pulse.db`)
- One SQLite database per profile (`$PULSE_HOME/pulse.db`, WAL, foreign keys, `0700` dir,
  `0600` file), with a migration registry (`schema_migrations`) and forward-only numbered
  migrations. Backup before every migration (`pulse.db.bak-<version>-<timestamp>`).
- Authoritative data areas: `sessions/messages` (migrated from the existing session DB),
  `events` (outbox + log), `policy_*` (grants, approvals, decisions, audit), `usage`,
  `automations` (defs, runs, work queue), `life_*` (settings, projects, objectives,
  focuses, watches, drafts, desktop goals), `capability_state`, `settings_meta`.
- Brain Markdown vault stays the authoritative memory store; artifact files stay on
  disk with manifests/hashes in the DB. Read-only/derived indexes (FTS, embeddings) are
  rebuildable and may live in separate DB files.
- Repositories are thin typed classes per aggregate; domain code never writes SQL outside
  its repository; transactions group state change + event insert.

#### 4.5.3 Event Bus, Activity & Observability
- Domain services write domain events to the outbox inside the same transaction as the
  state mutation; a dispatcher publishes after commit to in-process subscribers (UI
  streams, automation triggers, channel notifications) and appends to the durable event
  log.
- **Correlation fields** on every log line and event: `profile`, `trace_id`, `session_id`,
  `turn_id`, `tool_call_id`, `approval_id`, `automation_run_id`, `model_call_id`.
  Structured JSON logs remain human-browsable through `pulse logs`.
- **Activity feed** is a projection of events (filtered, paginated); Life History, Chat
  background cards, Scheduled run history and Diagnostics all read it.
- Every event payload contains ids and non-secret summaries; large bodies are referenced.

#### 4.5.4 Model Gateway (`pulse_kernel/models`)
- **Routes:** `Route(mode="active")` = this profile's active chat model; or
  `Route(mode="pinned", provider, model)`. Validation happens at save time using the
  existing provider resolver under the caller's `ProfileContext`; `provider="auto"` is
  never persisted. "Same as chat" writes `active`.
- **Operations:** `invoke(request)` and `stream(request)` with typed request (messages,
  tools?, response_format/json_schema, max_tokens, timeout, purpose, feature), returning
  typed result plus `model_call_id`, token counts and cost estimate (when pricing known).
  Structured output validation lives here; invalid model output is
  `invalid_model_output`, never a provider error.
- **Policy hooks:** before any network call, the gateway reserves budget via
  `UsageLedger`; policy can deny (estop, budget exhausted, feature disabled). Cancellation
  propagates to the provider SDK. Retries are bounded and only for retryable provider
  errors.
- **Adapters:** provider SDK calls, streaming parsers, model catalogs, pricing tables.
  Existing provider plugins become adapters behind this interface. Chat keeps its own
  prompt/caching orchestration but uses the gateway for transport so usage, cancellation
  and errors are uniform — a byte-stability test proves chat prompt content is unchanged
  by this move.
- **Metering:** every call writes a `UsageEntry` (feature, route, tokens in/out, cost
  estimate, latency, outcome). Budgets are per-feature and optional global; defaults are
  explicit, configurable and shown in the UI.

#### 4.5.5 Policy & Consent (`pulse_kernel/policy`)
- **Action classes:** `local_read`, `local_write`, `network_read`, `network_write`,
  `external_send`, `os_accessibility`, `os_input`, `destructive`.
- **Entities:** `Grant` (profile, feature, action_class, scope [project root, app,
  window/args hash, channel], constraints, expiry, max_uses, single_use, created_from),
  `ApprovalRequest` (intent summary, args hash, risk, expires_at, state), `Decision`
  (allow/deny/expired/revoked), immutable `PolicyAuditEvent`, `UsageEntry`.
- **API:** `authorize(ctx, Intent) → Allow(grant) | NeedsApproval(request) | Denied(code)`;
  `consume(ctx, grant_id, args_hash)` atomically increments use **before** dispatch
  (single-use cannot replay after a crash — fail-closed); `decide(ctx, request_id,
  allow|deny)`; `revoke`; `stop_all` (emergency stop, first check in every `authorize`;
  also honours existing `agent.estop`). Approvals expire; expiry emits an event so UIs
  never show dead buttons.
- **Feature extensions:** a feature may register a `PolicyExtension` that derives scoped
  grants for its own actions (e.g. Life allowing navigation within the app/window it is
  currently observing). Core tools only ask the policy port; they never import a feature.
- **Budgets** live in the same ledger (§4.5.4), enforced before reservation and visible
  in UI ("8 of 20 model calls today").
- **Audit:** every decision, consumption, revocation and budget denial appends an audit
  row (no secret values; args hashes and summaries only), exposed via `policy.audit.list`.

#### 4.5.6 Automation Runtime (`pulse_kernel/automations`)
One engine for all recurring/background work.

- **Definition** (stored typed record, exposed via API/UI):
  `{id, owner_feature, name, trigger, guards, steps, limits, consent, enabled, version}`.
  - `trigger`: `schedule` (cron/interval/timezone), `event` (durable event type +
    filter), `manual`, `condition` (evaluated at tick, e.g. "due work exists").
  - `guards`: profile enabled/paused, emergency stop, battery/disk, network policy,
    budget availability, feature capability enabled.
  - `steps`: ordered typed actions; most background work is `enqueue_work` with a domain
    executor id + payload; deterministic local steps may run inline. Domain features
    register **executors** (pure-ish step handlers with typed payload/result) and
    **state providers**; the kernel owns scheduling, leases, retries, budgets, consent,
    run log and events.
  - `limits`: max concurrent runs, per-run timeout, max attempts, daily run/model-call
    budget.
- **Built-ins:** user cron jobs (schedule → prompt/script/tool), Life mechanisms
  (project scan, focus check-in, watch/triage, desktop goal step), Brain maintenance
  (background review queue drain, consolidation), system maintenance (cleanup, recover).
  Cron survives as a trigger type + job kind; existing cron API/CLI/UI stays compatible.
- **Execution:** trigger evaluation creates a `Run` (or coalesces into an open run);
  steps that need the model enqueue `WorkItem`s → worker pool leases → executes outside
  transaction → commits outcome + usage + events atomically. All runs observable via
  `automations.runs.list` and the Activity feed.
- **Triggers from chat:** typed commands (`/life …`) or intent suggestions confirmed by
  the user; free-text regex never grants permissions or starts background work silently.

#### 4.5.7 Capability Platform (`pulse_kernel/capabilities`)
- **CapabilityManifest** (one schema for tools, skills, MCP servers, connectors, channel
  adapters, and plugin-provided capabilities):
  ```
  id, kind (tool|skill|mcp|connector|channel|context_engine|model_provider),
  display_name, description, version, source (builtin|plugin:<id>|mcp:<server>),
  input_schema, output_schema,
  permissions: [fs.read(paths), fs.write(paths), net(domains), shell, os.input,
                os.accessibility, secrets(names), messaging.send],
  availability: { platforms, session_features, requires: [capability_ids], check },
  execution: { target: local|container|ssh|browser|remote, timeout_s, isolation },
  config_schema, health_check, ui_metadata
  ```
- **Registry** discovers built-in manifests (decorated in the same module as the tool
  implementation), plugin manifests (loaded via `pulse_ext`), skills (frontmatter →
  manifest), MCP tools (server manifests). **One registry** feeds model tool schemas,
  Capabilities UI, policy, and audit.
- **Resolver** answers `resolve(session_ctx) → [Capability]` using session platform/
  features (never process env), requirements and user enablement. Process-wide caching
  only for reachability (`check`), never for session-scoped availability.
- **Bundles** replace string-list toolsets: named, ordered selectors referencing
  capability ids/prefixes with exclusions (e.g. core bundle, desktop bundle). `_PULSE_CORE_TOOLS`
  becomes the `core` bundle; tool names/schemas sent to the model stay identical through
  migration (golden-schema test).
- **Executor** validates args against schema, asks Policy for the action class derived
  from manifest permissions + args, dispatches to the adapter with timeout/cancellation,
  sanitizes/limits results, and emits `tool.call.*` events with correlation ids. Tools
  are plain adapter functions; they do not contain approval UI logic.
- **MCP** is a capability source + transport adapter; **skills** are prompt assets with
  manifests and progressive loading; **plugins** contribute capabilities/manifests.

#### 4.5.8 Knowledge (Brain) domain
- Brain keeps its Markdown/Obsidian vault and existing memory logic (recall, encoding,
  consolidation, decay, prospects, user model, outcomes), now behind a service API
  (`knowledge.*`).
- The vault is the single memory store; indexes/caches are derived and rebuildable
  (already designed in `specs/brain.md`).
- Background learning (post-turn review, consolidation) runs as automation definitions
  using the Model Gateway and event triggers, with the same budgets/observability.
- Facts & corrections, provenance and memory settings are exposed through the API for
  the Brain UI; Life no longer embeds Brain facts.

#### 4.5.9 Workspace & Artifacts
- Project folder grants, artifacts manifest (path, hash, origin entity, type, size),
  file operations with policy checks, preview/diff data, reveal/open actions.
- Life project access is a `ProjectGrant` owned here and enforced by policy; results
  written by objectives appear as artifacts with origin links.

#### 4.5.10 Channel Gateway
- Adapter SDK with typed inbound message, capability descriptor (editable, media,
  reactions, threads), outbound delivery with receipt, dedupe keys, rate limits, and
  reconnect; session routing/dedupe stay as today.
- Channel adapters become consumers of Pulse API services (chat/turn, policy approvals,
  automations) instead of calling agent internals. Delivery events flow through the
  event bus for observability.

#### 4.5.11 Extension platform (`pulse_ext`)
- **Public host API v1** (versioned, semver-compatible): `ctx.profile`, `ctx.config`,
  `ctx.storage`, `ctx.capabilities.register(manifest, handler)`, `ctx.events.on`,
  `ctx.policy`, `ctx.logger`, `ctx.models` (for declared model use). Plugins declare
  permissions in `plugin.yaml`; the host shows them on install and enforces them at
  capability execution.
- **Isolation levels:** in-process (trusted/built-in or low-risk plugins) with
  permission-scoped contexts; optional subprocess worker for third-party plugins that
  request it or declare high-risk permissions (shell/os.input) — roadmap after API v1
  stabilises. MCP servers are already out-of-process.
- **Lifecycle:** install → validate manifest → show permissions → enable → health check;
  update/disable/uninstall; config schema drives Settings UI; plugin storage namespaced.
- **Skills** remain the prompt-layer extension (manifest + progressive loading), and a
  skill can require capability ids; **catalog** merges skills, plugins and MCP into one
  Capabilities view (source + permissions + status).

### 4.6 Turn Engine (Chat domain + kernel ports)

The working logic stays; its structure becomes explicit and testable.

```
TurnRequest(profile_ctx, session_id, input, attachments, model_route, options)
   │
   ▼
TurnPipeline.run(ctx):        stages are explicit; each returns typed result + events
  1. session.prepare          resolve/create session, durable user message write before build
  2. prompt.assemble          stable prefix (once per session) + per-turn context sources,
                              tool schemas from CapabilityResolver(capability bundle, session)
  3. model.step               ModelGateway.stream → events (turn.delta / reasoning / usage)
  4. tool.round *             for each tool call: CapabilityResolver.validate →
                              Policy.authorize (approval may surface as inline card) →
                              CapabilityExecutor.run (cancel-aware) → result sanitize →
                              append; loop while model requests tools
  5. finalize                 durable assistant message, usage/cost, turn events
  6. post_turn (async)        review/encode/consolidation automation enqueue (never blocks
                              reply); memory updates only via guarded Knowledge service
```

- **Context Sources:** `ContextSource.collect(ctx) → Contribution{stage: "per_turn" |
  "stable_prefix_session_start", text, tokens, source_id}`. Brain recall, Life awareness
  (only when session is desktop and Life enabled) and other sources register at bootstrap.
  Only `stable_prefix` sources can touch the cached block, and only before the first model
  call of a session. Cache-safety tests compare the built prompt bytes across turns with
  sources active.
- **Structured state:** `TurnContext` carries ids and counters explicitly (no reliance on
  module globals); cancellation and timeouts are first-class; every stage emits events
  with `turn_id`/`model_call_id`/`tool_call_id`.
- **Tool loop** uses only kernel ports (`CapabilityResolver`, `Policy`, `CapabilityExecutor`,
  `ModelGateway`, `EventSink`); no product feature imports.
- **Approval UX contract:** when policy returns `NeedsApproval`, the tool loop suspends
  that tool call (not the whole session) and emits `policy.approval.created`; the surface
  renders the approval card; decision resumes or fails that call with `policy_denied`.
  (Existing inline approval card mechanics are preserved; the contract is now explicit.)

### 4.7 Life domain (`pulse_domains/life`) — on kernel mechanisms

Life stops being core glue and becomes a domain composed of manifests + automations +
policy extension + executors:

- **Entities:** `LifeSettings`, `ProjectGrant` (workspace/policy), `Objective`, `Focus`,
  `Watch`, `Draft`, `DesktopGoal`, `CapabilityLink` (calendar/notes), `LifeUsage`
  (projection of ledger). State vocabulary is frozen from the current implementation and
  asserted by migration tests.
- **Executors registered with Automation Runtime:** `life.project.scan`,
  `life.objective.advance`, `life.focus.checkin`, `life.watch.triage`,
  `life.desktop.step`, `life.calendar.prepare` (opt-in), `life.notes.plan` (opt-in).
- **Policy:** registers a `PolicyExtension` that scopes OS-input grants to the currently
  observed app/window and navigation within it; single-use approvals are ordinary
  `ApprovalRequest`s. `life_inputs.py` disappears.
- **Model route:** stored as `Route` (default `active` = same as chat; optional pinned).
- **OS capabilities:** Calendar/Reminders and Apple Notes are opt-in capability adapters
  under manifests with consent, disabled by default, argv-safe AppleScript execution,
  injectable runner/clock, and `platforms("macos")` tests. Given the owner's stated
  preference, they are not promoted and can be removed in the final phase if unused.
- **Commands:** `life.*` API methods + typed chat commands/suggestion cards; no regex
  permission grants.
- **Migration:** `pulse life migrate` (dry-run/report/apply) reads v0 files, validates,
  writes `pulse.db`, backs up and archives old files under `life/legacy-v0/`; old files
  are moved, not deleted. Legacy HTTP `/api/brain/life*` becomes a mapped alias to
  `life.*` methods until the minimum desktop version moves on.

### 4.8 Surfaces

- **Desktop (Electron + React):** Electron main remains the capability broker (files,
  windows, updates, native dialogs, external links, preview guests) with the existing
  security guarantees; preload exposes a narrow typed bridge. Renderer:
  - one generated API client + event subscription layer;
  - feature-owned nanostores + query cache keyed by profile/connection; no layout mode
    or policy table hides features (see 02-ux.md);
  - contribution registry stays for plugins/surfaces; new visual language
    (`03-visual-language.md`) is implemented as semantic `--pv-*` tokens;
  - route/nav table is data-driven; contract tests keep routes, sidebar IDs, icons and
    deep links in sync.
- **TUI:** same Pulse API client and event stream; parity where practical, no bespoke
  backend calls.
- **Web dashboard:** same API over HTTP/SSE; auth scopes enforced at the transport.
- **CLI:** thin command layer calling API methods in-process or attaching to a running
  runtime; subcommands keep their names (`pulse logs`, `pulse gateway status`, etc.).
- **Channels / ACP:** consume chat/turn, policy approvals and events through the API.

### 4.9 Security and trust model

- **Trust zones:** user (authoritative), model output and fetched external content
  (untrusted input), capability implementations (trusted built-ins; permission-scoped
  plugins), remote channels (authenticated), secrets (isolated).
- **Principle:** tool calls are authorized against actual arguments and declared
  permissions — never against natural-language justification. External content injected
  into prompts is labelled untrusted; capabilities that create side effects still pass
  policy.
- **Default deny** for `local_write`, `network_write`, `external_send`, `os_*`,
  `destructive`; read-only local actions allowed by declared manifest permissions.
- **Egress:** network-capable capabilities declare destinations in the manifest; secret
  injection happens at the adapter boundary; logs/events redact secret values.
- **Policy decides, UI displays.** No surface-side bypass; approvals are objects in the
  kernel, consumed atomically.
- **Auditability:** immutable policy audit + correlated events + usage ledger give a
  verifiable answer to "who allowed what, when, for which profile, at what cost".

### 4.10 Reliability and performance

- **Errors:** typed error taxonomy end-to-end; adapters translate provider/OS/network
  failures; retries bounded with backoff and jitter for retryable classes only; circuit
  breaker per provider and channel adapter. Generic catch-alls are removed from new code
  (e.g. no "Check gateway model and Computer Use driver" for invalid model JSON).
- **Recovery:** startup reconciliation of leases/outbox; DB integrity check + backup
  restore path documented; export/import of user data per profile.
- **Budgets:** startup and idle memory targets unchanged; DB WAL; event delivery p95
  < 100 ms locally; API method p95 < 50 ms excluding model/tool work; initial Life
  snapshot p95 < 150 ms with 1k events (projection query, paginated); Desktop list
  virtualization > 100 rows; UI perf budgets in 02-ux.md.

---

## 5. Verification and quality system

| Layer | Proof |
|---|---|
| Pure domain/kernel logic | table-driven unit tests (transitions, budgets, routing decisions, resolvers) with injected clock/ids |
| Stores & migrations | migration matrix from real-shape v0 fixtures (including malformed/duplicate/partial), transaction atomicity, backup/restore, concurrent single-use consume (exactly one winner) |
| Contracts (Pulse API) | schema round-trip, generated TS type parity via fixtures, error-code exhaustiveness, event resume/idempotency |
| Turn engine & cache safety | golden prompt bytes across turns with context sources; strict alternation; approval suspend/resume; tool schema golden snapshot for `core` bundle |
| Policy | approve/deny/expire/revoke/consume-once; emergency stop denies all; unattended deny context overrides grants; audit row per decision |
| Model Gateway | active vs pinned resolution; `auto` rejected at save; structured-output invalidation; usage written on every path; cancellation; provider adapter fakes |
| Capability platform | resolver returns session-scoped availability with process env absent; manifest permission→policy mapping; tool schema unchanged for existing names |
| Automation runtime | trigger calculations, coalescing, lease expiry/crash recovery, retry bounds, budgets, run log events |
| Profile scope | A→B→A interleaved operations across API, worker, scheduler and adapter calls with two homes under multiplex |
| Adapters | argv-safe AppleScript builders; fake OS runner; computer-use tool integration authorizing exactly one dispatch per single-use grant; channel adapter contract suite |
| Desktop/TUI/Web | vitest unit/component tests, contract client tests, i18n key coverage, a11y roles; Playwright journeys on accessible names; visual snapshots for new visual language |
| Static/architecture | `scripts/check_architecture_boundaries.py` (import rules of §3), existing profile-scope lint, i18n literal lint, raw-colour check on new component code |
| Docs | `docs/pulse-life.md`, `DESIGN.md`, `AGENTS.md` routing updated in the same change; docs check in review checklist |

**Definition of done for every implementation PR:** invariant tests fail before/pass
after; the exact test command and real output included; docs updated; e2e selectors
updated in same change if any visible name changes; no compatibility shims for internal
moves; architecture lint green; user-data migration additive with backup + dry-run.

**Test environment:** Phase 0's first task is a reproducible recipe (`source ./activate`
/ `python -m pm.build_env --source . --out .venv --group dev --group test` then
`scripts/run_tests.sh …`; JS via the repo's workspace install + vitest/playwright), plus
recorded evidence that it works in this checkout. No phase closes without running it.

---

## 6. Migration roadmap (full repo)

Phases are ordered by risk retirement; several can run in parallel once Phase 0–1 land.
Every phase is independently shippable and revertible.

| Phase | Scope | Exit criteria / evidence |
|---|---|---|
| **0 — Safety net & truth** | Reproducible test env; characterization tests for the five audited commits (gateway select/complete incl. `auto`, desktop single-use auth/consume, desktop decision parsing, calendar/notes script builders, tick trigger); restore navigation/layout (02-ux.md UX-0); fix stale e2e selectors; correct `docs/pulse-life.md`; default layout Workspace | All relevant test files pass with recorded commands/output; e2e selectors valid; docs match code |
| **1 — API spine** | `pulse_kernel/api` schema + method registry skeleton; `ProfileContext`; wrap existing services as methods (sessions, settings, life, automations/cron list, knowledge snapshot, capabilities list, policy placeholder) — no behavior change; HTTP + WS maps; generated TS client + parity tests | Contract tests + parity fixtures green; old endpoints still work; one feature (e.g. Life snapshot) consumed through generated client in a branch behind tests |
| **2 — Store foundation & events** | `pulse.db` + migration registry; move Life state v0→DB with dry-run/backup/archive; events outbox + bus + `events.subscribe`; usage ledger tables; migrate cron/automation records | Migration matrix green; Life UI reads snapshot from DB projection; event resume test; no `work.json` writes in new path |
| **3 — Capability platform** | Manifests for all built-in tools (generated from existing registry metadata), bundles replace string toolsets, resolver with session-scoped availability, executor with policy hooks; wrap MCP/skills/plugins as capability sources; keep tool names/schemas identical | Golden tool-schema snapshot unchanged; resolver tests (env absent, GUI session gets desktop capability); registry single-source test; existing tools tests green |
| **4 — Model Gateway** | `pulse_kernel/models`: routes (`active`/`pinned`), invoke/stream with structured-output validation, cancellation, usage; move provider transports behind adapters; route Life, auxiliary, compression, memory review, embeddings through it; chat transport switched behind byte-stability test | Prompt bytes unchanged; usage entries for every path; `auto` impossible to persist; provider plugin contract tests green |
| **5 — Policy & Consent** | Grants/approvals/consume/audit/estop service; replace `tools/approval.py` internals, Computer Use bypass kwarg (`before_desktop_input` removed from core tool), Life input approvals; budgets enforced by gateway+policy; Policy UI endpoints | Decision matrix + concurrency test; computer-use single-dispatch test; audit rows; unattended deny override test; existing approval tests adapted |
| **6 — Automation Runtime & Life domain** | Durable queue/worker pool; triggers (schedule/event/manual/condition) + guards + run log; migrate cron jobs and Life mechanisms onto it; Life executors + `PolicyExtension`; calendar/notes become opt-in manifests; Life HTTP aliases map to `life.*`; remove schedule_pass import from `cron/scheduler_tick.py`, Life imports from `session.py` | Crash/lease/retry tests; automation run for each Life mechanism; Life domain tests (existing characterizations + new); boundary lint; legacy files archived; `/api/brain/life` alias test |
| **7 — Turn Engine formalization** | Typed `TurnContext`/pipeline stages, `ContextSource` registry (Brain recall + Life awareness via ports), explicit approval suspension/resume, event schema for streaming; cache-safety harness | Golden prompt bytes; alternation tests; approval suspend/resume e2e; no feature imports in core stage modules |
| **8 — Extension platform & channels** | `pulse_ext` host API v1 + manifests + permission enforcement; catalog view; channel adapter SDK + gateway adapters on Pulse API services; plugin catalog/lifecycle tests | Plugin API contract tests; sample third-party plugin reload; channel adapter contract suite; permission enforcement test |
| **9 — Surfaces & visual language** | Desktop/TUI/web clients on generated API + event stream; IA per 02-ux.md (all UX phases); new visual language per 03-visual-language.md (tokens, default theme, components, surfaces, snapshots); CLI thin client; route/nav table tests | UX acceptance U1–U12 + visual acceptance checks; a11y/axe/keyboard journeys; visual snapshots reviewed; no hand-written backend DTO types in surfaces |
| **10 — Legacy removal & hard cut** | Remove old facades/shaders, `PolicyTable`/tier code, legacy Life JSON path, `/api/brain/life` alias (after min desktop version), unused compatibility aliases; final architecture-boundary sweep; docs finalisation | Boundary lint zero violations; no references to removed modules (grep); full suite + e2e + visual matrix green; docs match code |

**Rollback:** each phase keeps the previous behavior available through the existing
entry points until its exit criteria pass; state migrations always keep a backup and
never delete old files; user-facing flips (default layout, theme) have a settings
override and migration mapping.

---

## 7. Traceability: finding → target decision → proof

| Finding | Target decision | Proof |
|---|---|---|
| F1 unenforced boundaries / cross-domain imports | §2.1, §4.2 mapping, §4.6 ports, boundary lint | boundary lint in CI; import tests for core ports |
| F2 fragmented capability surface | §4.5.7 manifests/registry/resolver/bundles | golden tool schema; resolver session tests; manifest permission tests |
| F3 no typed API | §4.4 Pulse API v1 + generated clients + contracts | schema/TS parity tests; transport mapping tests |
| F4 state sprawl | §4.5.2 `pulse.db`, migrations, §4.5.3 outbox | migration matrix; backup/restore; single-use concurrency test |
| F5 fragmented inference | §4.5.4 Model Gateway | route validation; usage coverage; cache byte-stability |
| F6 fragmented automation | §4.5.6 Automation Runtime + §4.7 Life executors | trigger/lease/retry/crash tests; run log events |
| F7 extension platform | §4.5.11 `pulse_ext` host API + manifests + permissions | plugin contract tests; permission enforcement; catalog status |
| F8 implicit turn engine | §4.6 Turn Engine pipeline + ContextSource ports | golden prompt bytes; approval suspend/resume; event correlation |
| F9 Life not a domain / audit issues | §4.7 + Policy/Model/Automation usage; OS opt-in | Life tests (existing + new), migration tests, single-use tests |
| F10 surfaces own policy / stale contracts | UX docs (02) + generated clients + visual language (03) | U1–U12; contract client tests; visual/a11y checks |
| F11 weak observability/audit | §4.5.3 event bus + correlation + §4.5.5 audit log | event schema/resume tests; audit-per-decision test; trace id propagation test |
| F12 verification/docs debt | §5 quality system + Phase 0 | recorded test commands/outputs; doc updates in same PR; review checklist |
| Original audit UI restore request | 02-ux.md §4.1–4.3 (all nav visible, Workspace default, tier removal) | U1, U2 Playwright/vitest |
| Original audit gateway `auto` edge case | §4.5.4 active/pinned routes validated at save | route validation tests; UI U6 |
| Original audit `MAX_DAILY` vs removed `MAX_CALLS` | §4.5.4–4.5.5 usage ledger with explicit, visible limits | budget tests; UI usage meter |

---

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Extraction drift/regressions | Phase 0 characterization tests first; one module per PR with all importers updated; golden schema/prompt snapshots |
| Profile leakage in workers/RPC/events | `ProfileContext` explicit; A→B→A tests; existing scope lint extended to new packages |
| Prompt-cache regression | stable prefix only via `ContextSource(stage=stable_prefix)` at session start; byte-equality harness in CI |
| Data loss in migration | dry-run + report, pre-migration backup, archive old files (never delete), verification counts, restore test |
| Paid model spend increase | budget ledger + reservation before call + visible limits + per-feature usage |
| Plugin ecosystem break | public `pulse_ext` host API v1 versioned; capability/tool names and schemas frozen by golden tests; deprecation window for package entry points |
| Scope creep / half-migrated state | phases with fixed exit criteria; no phase starts with red tests from the previous one; final legacy-removal phase is mandatory |
| New visual language regressions | token layer first with legacy bridge, screenshot matrix for legacy themes, contrast unit tests, per-surface snapshot approvals |

## 9. Explicit non-goals

- No microservices, broker or mandatory cloud dependency; local-first topology stays.
- No breaking change to model-facing tool names/schemas or the public skill format in
  this programme (changes there would be separate proposals with their own audits).
- Brain's Markdown/Obsidian vault format is preserved as the memory source of truth.
- No removal of existing providers, channels, plugins or cron capabilities; they are
  re-homed behind adapters, not dropped.
- No change to PULSE's identity/persona rules (`SOUL.md`, origin fact).
- The visual redesign is defined in `03-visual-language.md`; functional IA in
  `02-ux.md`; neither is implemented by this document.
