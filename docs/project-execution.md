# Project execution ledger

Base audit at 208d6c36. Only the paths listed below were inspected. The old BRAIN_AUDIT.md describes an earlier installation.

| Scope | Runtime and gap | Change and check | Status |
|---|---|---|---|
| Owner, memory, graph (A–C, K) | CLI and Desktop serve → run_agent → session.brain_turn_context and brain_encode_turn_async → vault, graph index, recall, record_access. MemoryManager syncs providers separately. StarMap reads the graph. Receipts are optional. | Preserve scope, verify restart, association, correction, scale. | PARTIAL |
| Execution (D, H, I) | Session goals in pulse_cli/goals.py use an auxiliary judge. Life previously inspected two filenames. | Add explicit local objectives and evidence to Life in the existing profile. Exercise real files via scheduler, Desktop and restart. | PARTIAL |
| Provider, tools, learning (F, G, J) | Agent tool executor, skills, bots and subagents have broader authority. Life drafts and check-ins use the profile's selected gateway model route. Brain outcomes already record evidence. | Keep chat and provider configuration separate from file authority. Test verified alternate methods, unseen examples and provider recovery. | PARTIAL |
| Reliability (E, M) | Gateway.run starts InProcessCronScheduler. Profile tick checks stop, drain and ownership before Life. Heartbeat and conversation goals provide no file checkpoint. | Reconcile staged writes under existing Life lock. Exercise real interruptions, revocation and an elapsed-time soak. | PARTIAL |
| Delivery (L) | Electron → serve → scoped Life REST. Source update_cmd refreshes Python and Desktop. | Keep UI in Projects. Verify isolated source build, Git and update path. | PARTIAL |

## Chat and project continuity

The local Desktop starts reviews on first use. After a main chat submission is accepted, recognized requests flow through the profile-scoped Life route. The owner picks and authorizes a folder in the existing chat. The same scheduler and locked queue do the work. No second service or separate database is involved. Results and pending requests flow back through presence and the normal per-turn Brain context. Read [PULSE on your Mac](pulse-life.md) for limits.

A project grant adds nested discovery and recognition of Python contracts in `test_*.py` and `*_test.py`. Direct, literal string equality assertions in top-level test functions form examples. There must be one target and at least three distinct inputs. The worker never imports the file. It searches the existing text operation grammar, runs the generated helper in an isolated interpreter on matched examples, verifies the output on disk, and stores the method in Brain. Explicit `*.examples.json` files can use the same text spec as a manual function objective. Prior methods are tried first on later contracts. A matching example set does not establish general correctness.

Run the focused backend checks with `scripts/run_tests.sh tests/test_brain_autonomy.py tests/test_brain_life.py tests/test_brain_objectives.py`. For the normal chat path, use `PULSE_E2E_WORKSPACE=1 PULSE_TEST_NORMAL_CHAT=1` with the existing Desktop Life Playwright test. The chat provider is a fixture. The local project scheduler, filesystem and example verification are real. The native folder picker is substituted for the temporary test folder.

## Using delegated work

Update the existing source installation with `pulse update --channel main`. Reopen Desktop and open **Life → Projects**. Resume if previously paused. Use **Choose folder → Use folder**. The optional **Use with checks** adds the old README and TESTPLAN check. An existing metadata grant never becomes a content grant on upgrade.

1. Choose **New objective**. Provide a short request, a relative file name and optional priority, target time or prerequisite. A target time orders eligible tasks. It does not guarantee delivery. Prerequisites wait for verified work, and the user can stop dependents.
2. Select **Review plan**. Check the exact action, folder, file and frequency. Clarify or cancel if the plan misses any requirement. The request selects a bounded recipe. Arbitrary natural language constraints cannot be enforced. Only **Approve and queue** grants permission.
3. Leave the Mac awake. The existing scheduler processes eligible work. For operation after quitting Desktop, use `pulse gateway status` and keep the existing gateway running. No additional service is installed. The deterministic project actions require no model or internet. Existing chat, tools and jobs retain their own provider settings.
4. On return, inspect **Projects → Plan and evidence**. Output names start with PULSE- in the chosen folder. Check the method, counts, target, SHA-256 and Brain receipt. A file verified earlier can be changed later by another application. **Stop objective** revokes future work. **Stop all and forget folder** removes all queued tasks and the project registration. It preserves results and historical Brain evidence. Discard a result by removing its separate output file after stopping the watch. Source files are never overwritten.

### Automatic work

**Start automatic work** grants the selected actions for one registered folder. Within about a minute of an eligible scheduler check, Life considers one changed file. The grant covers existing and new directly contained files, with at most 250 directory entries including outputs. Only plain files with supported names and sizes qualify. No hidden files, links, subfolders or PULSE- outputs are selected. No-ops produce no copies. Model suggestions only change the order of approved categories. The worker rechecks the original hash, folder identity and approval before publication. **Stop automatic work** revokes this authority. An ordinary focus, chat message or filename cannot authorize a new operation.

Up to 12 automatic jobs may start per rolling day. Model-backed drafts and check-ins use the gateway model route and are not subject to a fixed daily attempt cap. When the list of 20 objectives fills, the oldest verified automatic entry without dependents can leave the list. Its output stays on disk. If no entry qualifies, free a slot in Projects. A folder exceeding 250 entries must be reorganized by the owner. The list of supported automatic actions is Markdown task extraction, CSV deduplication, JSON comma repair and Python colon repair. Function generation still requires a separate reviewed objective.

### Supported requests and exact limits

| Request | Approved file | Acceptance |
|---|---|---|
| Extract open tasks | release.md | Separate tab-delimited text with source line numbers and unchecked Markdown tasks. Skips fenced examples and completed items. No task is executed. |
| Remove duplicate rows | data/export.csv | Unique exact rows, first occurrence order, original fields and header. UTF-8 comma output. Ambiguous delimiter, ragged rows or duplicate headers block. |
| Fix JSON trailing commas | config.json | Preserve string contents, remove trailing separators and parse strictly. Reject duplicate keys. |
| Repair missing block colons | src/module.py | The isolated Python compiler accepts the result. No imports, project tests or behavior claims. |
| Build a Python function to turn titles into slugs | spec.json | Search up to three distinct text operations, then run the generated function on all examples in a fresh isolated interpreter. No input file is executed. Review unseen cases. |

Example spec.json

```json
{"name":"slug","examples":[["Hello World","hello-world"],["  One ","one"],["A   B","a-b"]]}
```

The grammar supports case, stripping, spacing, separators and reversal. A fitting program can be ambiguous. Add counterexamples in the spec to refine it. No shell, dynamic imports, repository hooks, arbitrary source execution, dependency installation, messages, automatic merges or external publication are granted.

One registered folder per profile, up to 20 objectives, one selected per pass. Relative inputs use ordinary ASCII names with no hidden components or links. UTF-8 only, at most 256 KiB per input, 64,000 characters for JSON and Python, 10,000 rows including header for CSV. Output is capped at 512 KiB. Watches check every five minutes while active and reconcile on startup. They stop at 20 verified runs. Duplicate input revisions reuse the same destination. A stopped or completed objective can be removed before approving the same request again.

## Execution and recovery

The profile's Life file and SQLite writer lock serialize approval, queue selection and checkpoints. The approval fingerprint binds the projected scope and criteria to the folder identity. This detects stale selections. It is not authentication. The existing backend and its authenticated clients remain trusted. No new port, timer, process manager, vault or user identity was added.

The existing scheduler checks pause, drain and profile ownership. Life ranks ready work by checkpoint, aging, priority and deadline. It checks dependencies and resources, reopens the pinned folder without following links, inspects one file and validates the transformation. It commits the expected digest before publication, checks the source again, publishes without clobbering, rereads both files, and records the outcome with a replay-safe event identifier. A restart reconciles a matching pending result. Conflicts, unsuitable input and ambiguous requests require review. Transient failures back off before blocking. An incomplete hidden pending file may need manual inspection. The file and the Brain vault do not share a cross-store transaction.

CSV learning compares a fallback to the baseline on 12 generated controls covering four separators, quoting and three widths. A successful alternate records evidence in Brain. **Restore baseline CSV method** disables reuse. New function requests try verified operation sequences before enumeration. Every case must still pass. Neither mechanism changes model weights. No procedure can add executable grammar or grant permissions.

## Reproduction

Use the repository-supported development Python and installed Desktop dependencies. Run these commands from the checkout. The scripts create disposable homes and use synthetic files. The seven-day command takes actual elapsed time. Redirect its output to a persistent log.

```sh
scripts/run_tests.sh tests/test_brain*.py
PULSE_TEST_LOCAL_MODEL=qwen3.5:0.8b python scripts/life_autonomy_check.py
python scripts/life_evidence.py
python scripts/life_gateway_check.py
python scripts/life_soak.py --seconds 200 --period 45
python scripts/life_soak.py --seconds 604800 --period 36000
cd apps/desktop
npm run build
npm run typecheck
npx playwright test e2e/life.spec.ts
```

For local check-ins and drafts, set PULSE_E2E_FOCUS=1, PULSE_E2E_LOCAL_DRAFT=1 and PULSE_E2E_LIFE_MODEL to an installed supported model. PULSE_DESKTOP_PYTHON should point to the checkout's development interpreter. The Electron test substitutes a file picker and chat provider. The scheduler, approval API, Brain, project files and generated function are real. The foreground gateway test uses the real CLI in another temporary home.

## Earlier acceptance record on macOS arm64 at 2d801961

These observations used disposable profiles. The classifications below apply to the named behaviors, not the whole product.

| Test | Status | Evidence and boundary |
|---|---|---|
| A | PARTIAL | A stored report preference reached the turn context in a fresh process. Longitudinal personal identity and chat-model paraphrase were not established. |
| B | VERIFIED | Three indirect Meridian queries located the linked Oak evidence among 2,000 distractors in both processes. |
| C | VERIFIED | After a Life correction and process restart, the new Italian preference appeared in context and the old Spanish preference did not. |
| D | VERIFIED | Desktop approval, window exit, gateway scheduler, generated text function, three supplied cases and a fourth unseen case. Applies to supported objectives only. |
| E | VERIFIED | Forced process exit immediately after publishing a file. On restart, the scheduler recovered the original inode and recorded a single result. |
| F | VERIFIED | Failed comma parsing led to alternate delimiter selection, row verification and a new file. No general tool repair claim. |
| G | VERIFIED | Seven unseen CSV inputs improved from 2 to 7 first-pass successes. Both strategies ultimately produced identical correct outputs. Function search required 22 candidates initially, 1 on a new matching task and 12 after a change in requirements. |
| H | VERIFIED | Repeatedly changed approved exports triggered processing across five worker starts without new messages. |
| I | VERIFIED | Tests cover duplicate suppression, ambiguity, changed grants, profile boundaries, symlink refusal, pause, stop and preserving an existing output. |
| J | PARTIAL | An injected provider outage retained a queued triage task and a later successful call completed it. No physical network outage was induced. |
| K | PARTIAL | Cold indexes took 150 and 144 ms. Three linked lookups averaged 165 and 163 ms respectively. Peak RSS reached 68.3 MiB in the recall process. Synthetic corpus, no long-term precision study. |
| L | PARTIAL | Native Desktop source build and real foreground gateway in separate fixtures. Gateway deduplicated an export in 4.54 seconds including startup. Source checks and channel integration tests ran without upgrading an installed app. |
| M | PARTIAL | The initial short run exposed delayed rechecking after restart. After correction, 201.5 elapsed seconds, 5 starts, 5 changed inputs and exactly 5 results. Worker peak RSS about 52 MiB. The seven-day harness is implemented. A complete week, real sleep/wake and login cycles remain unverified. |

The regression run covered 53 files with 856 passing tests and two skips. This is a selected suite. Full arbitrary project engineering, sandboxed Git worktree application, automatic development of novel tools, cross-provider personal-model evaluation and full transactional recovery of ambiguous memory writes remain open. The current permissions do not grant any of these capabilities.

In a separate warm scheduler probe, an idle interval of 12.02 seconds including one tick used 0.009 process CPU seconds. A 9,000-row CSV with 8,000 duplicates reached verified status in 0.081 seconds and used 0.038 process CPU seconds. Peak process RSS was 45.8 MiB. These are single observations without Electron or model weights. The Electron run used a real model for the draft, then reopened the temporary Desktop profile after the function test and displayed the verified file. The registration-only option did not enable README checks.

## Standing focus and automatic work on macOS arm64

The previous worker depended on a target filename or a reminder watch. The same profile now feeds Life from the gateway or desktop scheduler. The worker considers authorized changes, advances one objective through independent checks, then reviews the owner's focus using Brain evidence. The existing API and Desktop expose results, corrections and activity. A model response can change category order but cannot add file permissions. Follow [the activation guide](pulse-life.md) for setup and controls.

| Requirement | Status | Evidence and limit |
|---|---|---|
| Work without another message | VERIFIED | In a temporary profile, the real scheduler started with an empty folder. Two files arrived later. The script read back a line-numbered open task at 66.6 s and a deduplicated CSV at 126.2 s. The unapproved JSON stayed untouched. |
| Resource use | VERIFIED | A single timed run of the scheduler fixture took 127.82 s, 0.77 s user CPU and 1.12 s system CPU. The macOS time utility reported peak RSS of 40,452,096 bytes. This excludes Electron and any model runtime. It is not a battery or whole-system measurement. |
| Decision and correction loop | PARTIAL | Tests inject a category choice, confirm the next file order changes, check that rejection clears the priority and verify that an explicit preference enters the next prompt. No long-term improvement in conversational accuracy has been measured. |
| Legacy profile | VERIFIED | The integration fixture reads the previous work and review shapes with an existing draft and selected project. It records a fresh tick, preserves the draft and grants no new access. No migration is required. |
| Reliability and revocation | VERIFIED | Tests cover queue rollover without dropping manual or dependency-linked entries, retry recovery, stale sources, link refusal, no-op detection, pending context on revocation and cancellation during inference. |
| Notification delivery | IMPLEMENTED BUT UNVERIFIED | Event selection and opt-in are covered. Native banner delivery under macOS notification permissions was not exercised. |
| General project agent | PARTIAL | File work is restricted to the listed transformations. Free-form project decomposition, application control and unrestricted repository changes are outside this worker. |

A selected regression run across 54 files passed 866 tests with two skips. A further run of the autonomy module passed all 11 cases including the legacy-profile check added after that suite. The original seven-day, real login and sleep/wake checks remain open.

Desktop build and 38 selected frontend tests passed. In separate Electron runs, the local 4B model identified the Intel tester task in the check-in and the owner saved a reply in Brain. The lightweight model also passed the reply flow. A first-window timeout occurred in the separate project case, which passed on retry in 28 seconds. A small model proposed CSV for a notes-only goal. The new category check falls back to owner order on recognized conflicts. It is a limited keyword check, not general language understanding.

## Desktop integration check after the chat-first change

**VERIFIED** on macOS arm64 with a disposable profile. The normal composer accepted an ongoing project request, displayed a folder question, required a grant, generated a Python helper from three literal assertions, and preserved the source. A fourth input produced the expected result. The same chat showed the verified result. Command-N opened a new chat with the orb and the same evidence. The test observed a changing computed rotation. The chat response came from a mock inference provider. This test checks routing, execution and evidence continuity. It does not measure model reasoning quality.

**VERIFIED** for 53 selected backend tests and eight interface mode tests. A separate learning fixture reused a successful text transformation on the first attempt with a new contract. Replaying the same reminder produced one local briefing in a controlled worker test.

**PARTIAL** for general assistance. A single project root can contain several subprojects. The scanner recognizes specific file formats and the worker supports the transformations above. Intent recognition is phrase-based. Arbitrary app operation, open-ended software delivery, private model equivalence and long-term unattended reliability remain unverified.
