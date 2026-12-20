# PULSE on your Mac (Life)

Life is PULSE's background work home. You can use the normal chat box or open **Life** in the sidebar. For example, say “Keep working on my project in the background and build helpers from tests.” or “Mere project ke sales files pe background mein kaam karte raho.” Choose the project folder when prompted and review what PULSE can do there. Checked files appear in chat and on the next home screen. Select **Show verified result** to open a copy. Type “pause background work” to stop, or use **Pause Life** / **Pause background work**.

Start with `pulse update --channel main` and reopen Desktop. Workspace is the default layout; Focused is available from the layout picker or **Settings → Appearance**. Both layouts show the same sidebar destinations: Life, Capabilities, Messaging, Artifacts, Scheduled and Brain. Life starts off on a new local Desktop profile and stays paused until you select **Set up Life**; opening Life never enables background work. A previously paused profile stays paused. **Life** is organized into URL-addressable tabs: **Overview** (status ribbon, Needs your attention, Doing now, recent activity and drafts), **Projects**, **Automations**, **Approvals** and **History**. Brain corrections and the memory graph live in **Brain** (open it from Life with **Open Brain**). The **Emergency stop** control in the Life header pauses new background work everywhere until you lift it; in-flight work is not interrupted. The existing Brain graph and chat providers remain available.

The orb moves while idle. It reacts to the pointer, composer input and active generation. Pausing stops its motion. Reduced motion is respected. A moving orb by itself is not proof of background work. Check the last scheduler tick under **Life → Overview**. Keep the Mac awake. Use `pulse gateway status` to check the scheduler after quitting Desktop.

## Choosing the Life model

Life uses a gateway model route for drafts, check-ins, proactive triage and Computer Use decisions. It never stores provider credentials in Life. In the Life header, select **Use \<provider\> / \<model\>** to route background work to the current gateway selection, or **Disconnect** to remove the route. Background work can send project context and approved app text to this model; provider usage fees may apply. Until a route is selected, model-backed work is blocked with “Select a gateway model in Life”.

Changing the Life route updates queued drafts and resets standing focus and Computer Use jobs so their next pass uses the new model. Chat keeps its own provider selection; Life does not silently follow chat model changes. Deterministic file work (CSV, JSON, Python repairs, task extraction and verified helper generation) runs without a model or network connection.

## What happens after a message

The original chat request still goes to your selected provider. A successful local main-composer send can also carry a short ongoing instruction into the same profile. Only selected English or Hinglish phrases are recognized. Queued, hidden, attachment and slash-command sends are excluded. A project request never grants file access. Project grants can be revoked in **Life → Projects**. The gateway model can summarize recent work and reorder allowed operations. The scheduler does file work independently of the model.

An approved project includes matching files under one root through five levels of subfolders. Up to 6,000 entries are considered. Hidden names, links, known dependency folders and common sensitive filenames are skipped. The filter cannot identify every secret. Choose a project that is appropriate to read. A previous single-folder grant remains nonrecursive. New project checks use filenames, a bounded README sample, task samples and verification evidence locally. Generated results stay separate. Desktop Brain recall supplies counts and categories to normal chat. Goal text and result paths from this integration are reserved for recognized loopback Ollama sessions. Other existing memory and chat settings are independent.

A fresh profile can initiate a briefing on changed commitments due within a day or failed scheduled jobs. Repeated checks of unchanged evidence stay quiet. Active goals, project work and scheduled jobs keep their separate scopes. Profiles can pause work without losing results.

## The Life tabs

Life opens on **Today**, with **Projects**, **Brain**, **Timeline** and **Controls** beside it. **Pause Life** stops new background work for this profile; **Resume Life** starts it again. The status line and greeting show whether the scheduler tick is fresh and whether anything needs your attention.

### Today

- **Ongoing focus.** Select **Set focus**, enter one goal and select **Follow this focus**. PULSE checks the goal about every five minutes while the scheduler is active. It uses up to five active global preferences, goals or constraints, four reminders due by the next day, three failing job names, four recent verified results and, for an approved project, project structure, README excerpts and feedback. It checks in when that context changes, with a one-hour cooldown between proactive check-ins. A direct reply bypasses the cooldown. The latest five check-ins are kept. **Edit focus** changes the goal; **Remove focus and check-ins** removes it without touching file automation or saved Brain facts.
- **Check-ins.** When context changes, Today shows the latest question and recent work. Reply to clarify. **Remember as a preference in Brain** saves that response explicitly as a global personal fact. Leave it unchecked for a conversational reply. **Helpful** or **Change approach** records a user-confirmed outcome in Brain and influences later response format. A preference can be corrected under **Brain**. These are local memories and method choices, with no model weight updates.
- **Drafts and reminders.** Select **New brief**, write one clear brief with the evidence needed to answer it (up to 1,600 characters) and select **Queue draft**. Only the supplied brief and a response strategy are used. Drafts do not execute code, edit projects or send messages. A draft is a proposal and is marked “Not independently verified”. Rate a draft **Useful** or **Needs work**, **Retry** a blocked item, or **Remove** it. PULSE records user-confirmed outcomes in Brain for that kind of work; the next run chooses between a recommendation-first format and a checklist using prior evidence. This is limited adaptation. It does not retrain the model or prove higher task accuracy. Up to 30 drafts are kept; a brief expires after 24 hours.
- **Project activity.** Shows recent automatic results, blocked or waiting objectives, and **Choose a project** / **Manage work**. Verified results offer **Show in Finder**.
- **Notifications.** On a local profile, enable “Notify me about new check-ins and results while Desktop is running”. Delivery requires Desktop running, the active local profile and notification permissions. Notifications use generic text.

### Projects

**Project folder** shows the approved folder, its report and the last check time. **Choose folder** opens the native picker. **Use folder** registers one folder; **Use with checks** also enables the optional README.md and TESTPLAN.md metadata check (regular, nonempty files at the folder root; the check never opens their contents or runs project code). **Stop all and forget folder** removes the grant and path, including while paused; results already written stay on disk.

**Automatic work** appears for a registered folder. Select the actions you want (extract open tasks from Markdown, remove duplicate CSV rows, repair JSON trailing commas, repair Python block colons) and select **Start automatic work**. This covers matching existing and future files directly in that folder (at most 250 entries). **Stop automatic work** revokes it. No-ops produce no copies. Automatic work can start up to 12 jobs per rolling day. When the list of 20 objectives fills, the oldest verified automatic entry without dependents can leave the list; its output stays on disk.

If you approve a project from chat or the home screen with **Work on this project**, the grant includes subfolders and all supported file kinds (Python, JSON, Markdown, CSV, test files and `*.examples.json` specs). It also creates an automatic standing focus if none exists.

**Delegated work** lets you approve one file objective at a time. Select **New objective**, provide a short request, a relative file name and optional priority, target time or prerequisite, then select **Review plan**. Check the exact action, folder, file and frequency, then select **Approve and queue**. A target time orders eligible tasks but does not guarantee delivery. Prerequisites wait for verified work. Repeat on changes every five minutes, up to 20 runs. Supported recipes are duplicate CSV row removal, JSON trailing-comma repair, Python block-colon repair and building a Python text function from examples (see [Project execution](project-execution.md) for limits and examples). Each result is saved as a new `PULSE-` file in the project root; originals are never overwritten. **Stop objective** revokes future work; **Retry** requeues a blocked or waiting objective; **Remove from list** clears a finished one. **Plan and evidence** shows the method, attempts, verified runs, target, SHA-256 hashes and Brain receipt. **Use verified CSV procedures** / **Restore baseline CSV method** toggles CSV method learning.

**Commitments** lists open reminders and PULSE commitments. **Mark done** completes a reminder through the Brain lifecycle. **Manage scheduled work** opens Scheduled; Life does not create scheduled jobs on its own.

### Brain

**Open Brain** goes to the memory graph. **Facts & corrections** lists active user facts with kind, scope, source and confidence; **Correct** supersedes a fact while preserving its history and scope. **Experience** lists procedure outcomes recorded from verified file work and user ratings. **Clear drafts and events** under Controls does not erase Brain feedback or procedure outcomes.

### Timeline

Shows recent Life events and workload summaries from the scheduler's 15-minute review: failed jobs, due reminders, open commitments and scheduled jobs.

### Controls

- **Background work.** **Minimize to tray** keeps the app accessible from the Mac menu bar. Reviews run about every 15 minutes while the scheduler is active. Pausing Life leaves unrelated scheduled jobs running.
- **Watch for blockers.** Select **Watch for 24 hours** or **Watch until stopped**; **Stop watching** cancels queued triage. While a watch is active, at most every five minutes PULSE builds a brief from up to five due reminder texts and five failing job names and statuses. Empty scans do not call a model, and an unchanged snapshot does not start a new run. A full list of 30 drafts pauses new intake until you remove an item. The timed watch expires even while the Mac sleeps.
- **Memory recovery.** Off by default. **Enable recovery** saves plaintext user and assistant text in private receipt files before the asynchronous encoding worker takes ownership; the normal worker removes a successful receipt. After a restart, the scheduler can recover unclaimed writes older than two minutes. Interrupted or failed writes are counted separately and never replayed blindly. Files older than 24 hours are removed on the next eligible scheduler pass. Disabling recovery stops new receipts and replay. Keep this off for sensitive sessions or if the local disk is not sufficiently protected.
- **Local data.** **Clear drafts and events** removes drafts, focus, check-ins, Life events, the reminder watch, Computer Use and calendar/daily-plan settings. Project permissions, ratings in Brain, review counts and your other scheduled jobs are preserved.

## Optional Mac features

### Computer Use

On a local Mac profile, the home screen lists supported apps (Finder, Preview, TextEdit, Pages, Numbers, Keynote, Safari, Xcode and Google Chrome). Choose an app and select **Allow background work**. PULSE reads visible accessibility controls, uses the selected gateway model to choose the next step, navigates with scrolling or listed navigation controls, and can save a finding as a local `finding-<hash>.txt` file (shown with **Show finding**). Other inputs (click, type, key, drag, set value) require a single-use approval card: the card is bound to the observed window, expires after 10 minutes, and **Allow once** authorizes exactly that action; **Skip** cancels it. A changed window cancels the pending request. **Stop computer use** or the chat phrase “stop computer use” ends the job. Screen labels and page content are treated as untrusted data, not instructions or authority.

### Calendar preparation reminders

Say “start Apple Calendar prep reminders” in chat to enable owner-scoped checks. Every two minutes, Life reads only the start and end times of non-all-day events in the next two hours (no event names or descriptions leave Calendar). It creates one prep reminder in your default Reminders list shortly before the event (“PULSE · Prepare for event · …”), or 30 minutes before for an overlapping event. Say “stop Calendar reminders” to stop; existing reminders stay. The feature requires macOS Automation access for Calendar and Reminders and retries in 15 minutes after an access failure.

### Daily plan in Apple Notes

Say “start my daily plan in Apple Notes” or “start my daily plan in Apple Notes at 08:30” in chat. At the chosen local time (default 08:00), Life reads busy Calendar intervals, incomplete Reminders due before midnight and PULSE commitments, then creates one note titled `PULSE · YYYY-MM-DD` under **On My Mac** with suggested 25-minute focus blocks (up to 12 lines). It never uses a synced Notes account and never updates a note you edited. If nothing is due it checks again in 30 minutes; access failures retry in 15 minutes. Say “stop daily plan in Apple Notes” to stop; existing notes stay.

## Background behavior

The existing gateway scheduler runs Life reviews about every 15 minutes and checks an active watch at most every five minutes. The actual interval depends on scheduler ticks. Closing a window and quitting are different. After quitting, scheduled checks require the existing gateway to be running and ticking the profile; check with `pulse gateway status`. Normal gateway installation and login policies apply. Life does not install a service, change sleep settings or wake the Mac.

The worker handles one model job per profile at a time, with a 180-second lease. There is no fixed daily model-call cap: recent calls are recorded in a rolling 24-hour window, and provider usage fees apply. Life defers work on low battery (below 30% on battery) or when free disk space is below 2 GiB. A single brief expires after 24 hours. The draft worker never replays an interrupted inference automatically: a stale claim becomes “Interrupted · retry manually”. A transient gateway failure during focus review or proactive triage can retry up to three times with exponential backoff. File objectives have separate checkpoints and retries. A paused in-flight inference may finish at the provider, but the response is discarded. Pause Life does not pause unrelated scheduled jobs, ordinary chat memory or other profiles. Existing global stop checks remain in force.

## Storage and recovery

Life stores up to 30 briefs and outputs, 80 activity entries and 60 review snapshots per profile under its life directory. Clearing drafts and events also removes the standing focus and cancels the reminder watch. Ratings, review counts, project permissions and other jobs remain. The model can be wrong. Basic filters block some unsupported build tools, shell-command proposals and offline conflicts. If a brief is blocked, revise it with evidence or choose another model for a new brief. A successful model response only indicates a draft available for human review. Memory recovery is described under **Controls**.

## Engineering handoff

The automated backend tests cover claims, pause during inference, retries, changed events, deduplication, correction, feedback selection, profile context, gateway routing and pending receipt recovery. The Desktop test `e2e/life.spec.ts` uses a disposable profile and a mock chat provider. Set `PULSE_E2E_FOCUS=1` to exercise check-ins and preference saving against a configured gateway model route, `PULSE_E2E_LOCAL_DRAFT=1` for a real gateway draft path, and `PULSE_E2E_WORKSPACE=1` for the project helper journey. `PULSE_E2E_LIFE_MODEL` is no longer used; Life follows the gateway model route selected in the Life header.

Remaining validation includes real sleep and login cycles, a seven-day unattended trial, longer-term paired learning measurements and cross-machine release verification. Project execution is restricted to the documented file recipes. Broader repository edits and arbitrary software tasks remain out of scope for these permissions. No arbitrary project shell, auto-merge, file deletion, account access or publishing is enabled by Life.
