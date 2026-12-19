# Project execution ledger

Base audit at 208d6c36. Only the paths listed below were inspected. The old BRAIN_AUDIT.md describes an earlier installation.

| Scope | Runtime and gap | Change and check | Status |
|---|---|---|---|
| Owner, memory, graph (A–C, K) | CLI and Desktop serve → run_agent → session.brain_turn_context and brain_encode_turn_async → vault, graph index, recall, record_access. MemoryManager syncs providers separately. StarMap reads the graph. Receipts are optional. | Preserve scope, verify restart, association, correction, scale. | PARTIAL |
| Execution (D, H, I) | Session goals in pulse_cli/goals.py use an auxiliary judge. Life previously inspected two filenames. | Add explicit local objectives and evidence to Life in the existing profile. Exercise real files via scheduler, Desktop and restart. | PARTIAL |
| Provider, tools, learning (F, G, J) | Agent tool executor, skills, bots and subagents have broader authority. Life drafts use loopback Ollama. Brain outcomes already record evidence. | Keep chat and provider configuration separate from file authority. Test verified alternate methods, unseen examples and provider recovery. | PARTIAL |
| Reliability (E, M) | Gateway.run starts InProcessCronScheduler. Profile tick checks stop, drain and ownership before Life. Heartbeat and conversation goals provide no file checkpoint. | Reconcile staged writes under existing Life lock. Exercise real interruptions, revocation and an elapsed-time soak. | PARTIAL |
| Delivery (L) | Electron → serve → scoped Life REST. Source update_cmd refreshes Python and Desktop. | Keep UI in Projects. Verify isolated source build, Git and update path. | PARTIAL |

## Using delegated work

Update the existing source installation with `pulse update --channel main`. Reopen Desktop, enable Life and open Projects. Use **Choose folder → Use folder**. The optional **Use with checks** adds the old README and TESTPLAN check. An existing metadata grant never becomes a content grant on upgrade.

1. Choose **New objective**. Provide a short request, a relative file name and optional priority, target time or prerequisite. A target time orders eligible tasks. It does not guarantee delivery. Prerequisites wait for verified work, and the user can stop dependents.
2. Select **Review plan**. Check the exact action, folder, file and frequency. Clarify or cancel if the plan misses any requirement. The request selects a bounded recipe. Arbitrary natural language constraints cannot be enforced. Only **Approve and queue** grants permission.
3. Leave the Mac awake. The existing scheduler processes eligible work. For operation after quitting Desktop, use `pulse gateway status` and keep the existing gateway running. No additional service is installed. The deterministic project actions require no model or internet. Existing chat, tools and jobs retain their own provider settings.
4. On return, inspect **Projects → Plan and evidence**. Output names start with PULSE- in the chosen folder. Check the method, counts, target, SHA-256 and Brain receipt. A file verified earlier can be changed later by another application. **Stop objective** revokes future work. **Stop all and forget folder** removes all queued tasks and the project registration. It preserves results and historical Brain evidence. Discard a result by removing its separate output file after stopping the watch. Source files are never overwritten.

### Supported requests and exact limits

| Request | Approved file | Acceptance |
|---|---|---|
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
python scripts/life_evidence.py
python scripts/life_gateway_check.py
python scripts/life_soak.py --seconds 200 --period 45
python scripts/life_soak.py --seconds 604800 --period 36000
cd apps/desktop
npm run build
npm run typecheck
npx playwright test e2e/life.spec.ts
```

For a local draft test, set PULSE_E2E_LOCAL_DRAFT=1 and PULSE_E2E_LIFE_MODEL to an installed supported model. PULSE_DESKTOP_PYTHON should point to the checkout's development interpreter. The Electron test substitutes a file picker and chat provider. The scheduler, approval API, Brain, project files and generated function are real. The foreground gateway test uses the real CLI in another temporary home.

## Acceptance record on macOS arm64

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
| J | PARTIAL | Injected provider outage retained a queued triage task. A later successful call completed it. The actual local model was tested separately. No physical network outage was induced. |
| K | PARTIAL | Cold indexes took 150 and 144 ms. Three linked lookups averaged 165 and 163 ms respectively. Peak RSS reached 68.3 MiB in the recall process. Synthetic corpus, no long-term precision study. |
| L | PARTIAL | Native Desktop source build and real foreground gateway in separate fixtures. Gateway deduplicated an export in 4.54 seconds including startup. Source checks and channel integration tests ran without upgrading an installed app. |
| M | PARTIAL | The initial short run exposed delayed rechecking after restart. After correction, 201.5 elapsed seconds, 5 starts, 5 changed inputs and exactly 5 results. Worker peak RSS about 52 MiB. The seven-day harness is implemented. A complete week, real sleep/wake and login cycles remain unverified. |

The regression run covered 53 files with 856 passing tests and two skips. This is a selected suite. Full arbitrary project engineering, sandboxed Git worktree application, automatic development of novel tools, cross-provider personal-model evaluation and full transactional recovery of ambiguous memory writes remain open. The current permissions do not grant any of these capabilities.

In a separate warm scheduler probe, an idle interval of 12.02 seconds including one tick used 0.009 process CPU seconds. A 9,000-row CSV with 8,000 duplicates reached verified status in 0.081 seconds and used 0.038 process CPU seconds. Peak process RSS was 45.8 MiB. These are single observations without Electron or model weights. The Electron run used a real local qwen3.5:4b for the draft, then reopened the temporary Desktop profile after the function test and displayed the verified file. The registration-only option did not enable README checks.
