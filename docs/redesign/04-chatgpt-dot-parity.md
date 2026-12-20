# ChatGPT Desktop + dot → PULSE Parity Blueprint

Status: **observed reference; patterns adopted selectively, implementation tracked in this repo**

This note records what we learned from the installed ChatGPT desktop app on the user's Mac
and how each pattern maps onto PULSE. It is a UX/architecture reference, not a port: no
ChatGPT code, copy, or assets are copied into PULSE. Every PULSE change is an original
implementation that satisfies PULSE's own invariants (`AGENTS.md`, `DESIGN.md`,
`docs/redesign/01-architecture.md`, `02-ux.md`, `03-visual-language.md`).

## How this was produced

- `/Applications/ChatGPT.app/Contents/Resources/app.asar` (main/Electron process) and
  `webview.asar` (renderer UI) were extracted read-only into a temp directory with
  `@electron/asar`; the `webview.asar` renderer ships a static message catalog and route
  modules. We read UI labels, message ids, and feature groupings from that catalog.
- The REA (`rea-agents`) static-analysis run over `app.asar` was attempted with
  `--integrity-policy record-and-continue`; its JavaScript worker did not finish a
  586-source projection within the session budget and produced no JSON artifact, so it is
  not cited as evidence here. The findings below come from direct inspection of the
  extracted bundle's user-visible strings.
- No "dot" standalone application exists in `/Applications`. **dot is a feature inside
  ChatGPT desktop** ("Orbit" / multi-dot), not a separate binary.

## What ChatGPT desktop's "dot" is (observed)

`dot` (also called `{dot}` / Orbit in message ids) is a persistent, user-owned proactive
assistant identity inside the ChatGPT desktop app. Observed characteristics:

| Area | Observed behavior (from UI message catalog) |
|---|---|
| Identity | Each dot has a name, avatar, accent color, and custom instructions ("What should this {dot} know? How would you like it to help?"). Users can create multiple dots (`multiDotSidebar.createDot`, `orbit.additionalCreation.*`) and open "your dot" from the command menu (`codex.command.openOrbit.dot`). |
| Privacy | "Your private {dot}" framing; separate appearance/instructions per dot; deleting a dot archives its conversations and removes its memories and scheduled tasks (`restricted.aeon.resetOrbit.commandDescription.dot.productName`). |
| Reach | "Ways to reach this dot outside the app": text messaging, email, Slack, Teams (`multiDotSidebar.customize.*`), plus connected plugins/connectors with read/write access summaries (`orbit.additionalCreation.selectedConnectorsWithWriteAccess`). |
| Background work | Scheduled tasks/automations live in a **Scheduled** inbox route (`sidebarElectron.inboxRouteNavLink: "Scheduled"`), with schedule modes (interval, daily, weekdays, weekly, monthly, custom), project destination, model/reasoning pickers, notification policy (all runs / important / failures), run-now, pause/resume, run history, and delete confirmations (`settings.automations.*`, `inbox.automations.*`). Suggested tasks can be turned into scheduled tasks (`appgenAutomations.suggestion.setup`). |
| Sidebar IA | New chat, search, Projects, Scheduled, Library, Apps, plus pinned chats and projects, custom sections, archive, "Organize sidebar", sort, "Show more/less", and unread state (`CHATGPT_SIDEBAR_MENU_ITEM_*`, `sidebar.*`, `sidebarElectron.*`). Pinned/archived/shared are first-class. |
| Projects | Cloud or local folders, project-only vs shared memory scope (irreversible warning), project home, pin/unpin, rename, remove with clear "files and chats are not deleted" copy (`projectSetup.*`, `chatgptProjectActions.*`, `sidebarElectron.removeProject.*`). |
| Composer | Home composer has **Chat / Work** mode toggle ("Ask questions and explore ideas" vs "Get tasks done with your files and apps"), model + reasoning effort, plugin toggles, folder/file pickers, dictation, Appshots (attach current window text), and screenshot-to-chat commands (`composer.home.modeToggle.*`, `composer.workMode.*`, `composer.appshotCapture.*`). |
| Approvals | Permission requests are phrased as concrete questions ("Allow ChatGPT to edit the contents of {paths}?"), with Allow once / session / always-for-site scopes, and an auto-review pipeline that reports approved/denied/timed-out/aborted with a one-line action summary (`permissionRequest.*`, `browserAuth.preApproval.once`, `localConversation.automaticApprovalReview.*`). |
| Memory | "Saved memories" page with search, sort, filter, usage meter, delete-one/delete-all confirmations, and a revert path for memory experience (`settings.chatGpt.personalization.memories.*`). |
| Artifacts/Library | Artifacts have templates gallery, document/presentation/site/spreadsheet creation prompts, slideshow/presenter controls, and a Library of files with preview/search (`home.artifactTemplates.*`, `artifactViewer.present.*`, `libraryFilePreview.*`). |
| Workspace | Tabs with close/close-others/close-right/pin-to-sidebar/rename, a navigation/file-tree panel, and Mini overlay plus realtime Voice Chat (`codex.tabs.*`, `codex.command.*`, `realtimeVoice.*`). |
| Onboarding | Role-based starter prompts (engineering/product/finance/marketing/sales) and connector setup suggestions (`electron.onboarding.welcomeV2.roleCopy.*`, `restricted.orbitPluginSuggestions.*`). |

## Mapping to PULSE (what we adopt, what we deliberately do not)

PULSE already has the same primitives under its own canonical vocabulary (02-ux.md §3):
**Life** (background autonomy; comparable to dot), **Scheduled**, **Brain**, **Artifacts**,
**Capabilities**, **Messaging**, **Workspace/Focused**. We adopt the *patterns*, not the
surface:

1. **One calm home per job** — Life is the answer to "what is PULSE doing, what does it
   need, what is it allowed to touch, what has it cost?" Its IA is now URL-addressable tabs:
   `?tab=overview` (status ribbon, attention queue, doing now, recent activity, focus/drafts),
   `projects`, `automations`, `approvals`, `history`. (Implemented in
   `apps/desktop/src/app/life/index.tsx`.)
2. **Explicit opt-in before autonomy** — a fresh profile opens Life in a setup state and
   stays paused until the user confirms. Opening Life never enables background work
   (`agent/brain/life_workspace.py::arrive`).
3. **Approvals are concrete, single-use, and visible** — pending desktop actions render as
   an approval card in Life's attention queue and the Approvals tab, with target app,
   description, expiry, and Allow once / Deny. Emergency stop is always reachable in the
   Life header and reported by the API (`estop` in `life.snapshot`).
4. **Scheduled work is one concept** — Life's Automations tab links to Scheduled
   (`/cron`) instead of duplicating a job editor; "watch" and "scheduled jobs" share one
   list with last/next run.
5. **Projects keep memory and permissions explicit** — project folder selection, checks,
   commitments, and scheduled work stay in one Projects tab; forgetting a folder is
   separate from pausing Life.
6. **Sidebar and composer stay focused** — PULSE keeps canonical nav labels
   (Life, Artifacts, Scheduled, Brain, Capabilities, Messaging) visible in both Workspace
   and Focused layouts (Phase 0), a single composer with attachments/mode, and Workspace as
   the default layout. We did not add ChatGPT-specific concepts (cloud vs local projects,
   per-dot accents, Teams/Enterprise sharing) because they conflict with PULSE's
   local-first, single-user profile model.
7. **Memory is Brain, not a hidden Life tab** — corrections and saved facts live in Brain
   (StarMap route); Life links out with "Open Brain" rather than embedding a second copy.

## Deliberate differences (why PULSE is not a clone)

- **Local-first and profile-scoped**: no account, cloud project, or shared-dot model is
  required. Every profile keeps its own `pulse.db`, Life state, and secrets.
- **Consent-first autonomy**: dot's background execution is adopted only through PULSE's
  Policy & Consent engine (single-use approvals consumed atomically, budgets, audit) and
  the Automation Runtime with leases — never fire-and-forget threads.
- **Canonical vocabulary**: PULSE uses Life/Scheduled/Brain/Capabilities/Messaging and
  rejects ChatGPT labels ("Tasks", "Library", "Apps", "Customize") in its UI.
- **No proprietary code or assets**: visual language is PULSE's own "Quiet Signal" tokens
  (Signal Indigo interactive, Pulse Cyan live/autonomous), not ChatGPT's palette.

## Observed command-menu coverage (for the future PULSE palette)

ChatGPT desktop exposes nearly every surface through one command menu
(`codex.commandDescription.*`): new chat / new standalone chat / new window / new tab,
search chats and files, find in chat, toggle sidebar / pinned summary / terminal / review
panel / workspace tabs, open model picker / recent models / project picker / environment
picker, toggle dictation / voice / plan mode / fast mode, capture appshot, screenshot to
current or new chat, open dot, open settings / MCP settings / skills, create project,
add local project, pin/archive chat, open PR, and Spotlight search from anywhere. PULSE's
palette should mirror the *coverage* (every Life, Scheduled, Brain, Artifacts and layout
action reachable by keyboard) using PULSE's canonical names and keybinds.

## Gaps / next parity slices

- Command palette coverage for Life actions (pause/resume/emergency stop, open tab, new
  brief) — the palette now has a "Life" destination; direct actions are next, mirroring
  `codex.command.*` discoverability.
- Scheduled task editor parity: notification policy, run history, run-now from Life.
- Brain memory management parity: search/sort/filter/usage on top of the Markdown vault.
- Onboarding role-based starter prompts for Life setup.
- Artifact presentation/slideshow and Library browser refinements.
