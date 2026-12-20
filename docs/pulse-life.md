# PULSE on your Mac

Use the normal chat box. For example, “Keep working on my project in the background and build helpers from tests.” You can also say “Mere project ke sales files pe background mein kaam karte raho.” Choose the project folder when prompted and review what PULSE can do there. Checked files appear in chat and on the next home screen. Select **Show verified result** to find a copy. Type “pause background work” to stop, or use the pause control by the orb.

Run `pulse update --channel main` and reopen Desktop. This update starts in Simple view. Switch to Advanced to use your saved developer layout. A new local profile starts background reviews automatically. A previously paused profile stays paused.

## Voice, apps and background work

- Click the animated PULSE symbol to talk. Where available, Control + Option + P starts or ends a conversation from another app. Under **Voice & access → Voice**, choose **Set up voice** if speech recognition is missing. Enable hands-free listening separately. **Keep PULSE running** keeps Desktop in the menu bar when its window closes.
- Choose your chat model in the composer. Under **Voice & access → Background**, review the provider and model and select **Use** to authorize background inference. You can also use **Activity → Controls**. This can send project summaries, task excerpts, saved preferences and approved app text to that provider and incur charges. Disconnect to withdraw the route. Local file checks work independently. A missing model holds new inference tasks until selection or expiry.
- **Apps** separates chat tools from unattended app access. Grant a supported Mac app individually. Background navigation and local findings are limited to the approved scope. Proposed inputs such as typing and clicking require review. Use **Stop computer use** to revoke app access.
- If a project is unreadable or your entire home directory was selected, use **Choose another folder**. Confirm the path before proceeding. This replaces the old project grant and task list while keeping existing files.
- Check **Activity → Today** for the last background check. Motion indicates interface state. Background progress depends on the scheduler and an awake Mac.

## What happens after a message

The original chat request still goes to your selected provider. A successful local main-composer send can also carry a short ongoing instruction into the same profile. Only selected English or Hinglish phrases are recognized. Queued, hidden, attachment and slash-command sends are excluded. A project request never grants file access. Project grants can be revoked in **Activity → Projects**. The approved background model can summarize recent work and prioritize authorized operations.

An approved project includes matching files under one root through five levels of subfolders. Up to 6,000 entries are considered. Hidden names, links, known dependency folders and common sensitive filenames are skipped. The filter cannot identify every secret. Choose a project that is appropriate to read. A previous single-folder grant remains nonrecursive. New project checks use filenames, a bounded README sample, task samples and verification evidence locally. Generated results stay separate. Full project context in chat requires a matching approved provider and model.

A fresh profile can initiate a local briefing on changed commitments due within a day or failed scheduled jobs. Repeated checks of unchanged evidence stay quiet. Profiles can pause work without losing results.

## More precise controls in Activity

1. Run `pulse update --channel main` in the existing source installation. Reopen PULSE. Open **Activity**. If paused, choose **Resume work**. Use `pulse gateway status` to check the existing background service. A recent scheduler tick appears in **Today**. If the last tick is more than three minutes old, check the gateway and the selected profile.
2. Under **Projects → Choose folder → Use folder**, select the exact folder to work in. In **Automatic work**, grant only the file operations you want, then select **Start automatic work**. This covers matching existing and future files at that folder's top level. See [Project execution](project-execution.md) for the limits. No model is required for automatic files.
3. Under **Today → Set focus**, enter one ongoing goal and select **Follow this focus**. A useful goal is “Help me prepare the Mac beta. Prioritize open tasks in my release notes. Ask about unresolved decisions in Hinglish.”
4. When context changes, **Today** shows the latest question and recent work. Inspect **Projects** for verification details. Reply to clarify. **Remember as a preference in Brain** saves that response explicitly as a global personal fact. Leave it unchecked for a conversational reply. **Helpful** or **Change approach** influences later response format. A preference can be corrected under **Brain**. These are local memories and method choices, with no model weight updates.
5. Optionally enable desktop notifications in **Today**. Delivery requires Desktop running, the active local profile and notification permissions. Notifications use generic text. Older events can be coalesced. **Edit focus → Remove focus and check-ins**, **Stop automatic work**, and **Pause work** have separate scopes. Removing the focus leaves file automation and saved Brain facts in place. Stopping automatic work leaves explicit single-file grants and previous results in place.

### What triggers a check-in

The existing scheduler checks the focus about every five minutes. It uses up to five active global preferences, goals or constraints, four reminders due by the next day, three failing job names and four recent verified results. Results include filenames and may include a sample task from a still-approved automatic Markdown index after rechecking both hashes. The model receives a bounded local summary. Its category choice reorders future authorized work only. An unknown choice falls back to the order selected by the owner. The first file can be processed before the model makes its choice.

An unchanged summary does not generate another message. A one-hour cooldown limits proactive interruptions. Direct replies and a new focus bypass the cooldown. The most recent five check-ins share the 30-item queue. The latest exchange is included with a direct reply. Pending context, replies, history and local results can contain private information in plain text within the profile. Remove old drafts if all slots are occupied. Quitting Desktop stops desktop notifications. Background work still needs a running scheduler on an awake Mac.

## Optional drafts and checks

1. Update both Desktop and the backend from the same source revision. Open **Activity** and check that background work is running. This enables lightweight local workload reviews for the selected profile.
2. Select the background model under **Controls**. Review which provider receives the brief.
3. Choose **Today → Drafts → New brief**. Enter a task and choose **Queue draft**. Check the output before using it.
4. Rate a draft **Useful** or **Needs work**. PULSE records a user-confirmed outcome in the native Brain for that kind of work. The next run chooses between a recommendation-first format and a checklist, using prior success and failure evidence. This is limited adaptation. It does not retrain the model or prove higher task accuracy. Clear drafts does not erase Brain feedback.
5. Under Controls, optionally select **Watch for 24 hours**. On the next eligible scan, changed due reminders and failed jobs can produce a local triage draft without another chat. Up to five due reminder texts and five failing job names and statuses form the brief. Identical snapshots do not start a new run. Empty scans do not call a model. The timed watch expires even while the Mac sleeps. Choose **Watch until stopped** instead for ongoing checks across days. Stop watching cancels queued triage. A full list of 30 drafts pauses new intake until you remove an item.
6. Under **Projects → Choose folder**, select one local folder, review its path and click **Use folder**. **New objective** opens the scoped execution flow described in [Project execution](project-execution.md). **Use with checks** also enables the optional metadata check. The check verifies that README.md and TESTPLAN.md are regular nonempty files at the folder root. It records only metadata and a finding, never opens either file or runs project code. Replacing the folder invalidates the check. Changes in the result appear in Timeline. **Stop all and forget folder** removes the grant and path, including while paused. This check runs independently of the model and reminder watch. Clearing drafts leaves the folder grant intact.
7. Use Projects to see commitments, record completion and access existing scheduled work. Mark done reconciles the reminder through the existing Brain lifecycle. Use Brain to correct a fact while preserving its history and scope. Timeline shows recent events and changes in workload counts. Refresh after reconnecting.

## Background behavior

The existing scheduler runs reviews about every 15 minutes and checks for changes during a watch at most every five minutes. The actual interval depends on scheduler ticks. Keep PULSE running in Controls keeps the app accessible from the Mac menu bar. Closing a window and quitting are different. After quitting, scheduled checks require the existing gateway to be running and ticking the profile. Check with pulse gateway status. Normal gateway installation and login policies apply. Life does not install a service, change sleep settings or wake the Mac.

The worker reserves one job per profile at a time. It defers model work on low battery or low disk space. A single brief expires after 24 hours. The draft worker never replays an interrupted inference automatically. A transient provider failure during focus review or proactive triage can retry up to three times with backoff. File objectives have separate checkpoints. After a stale claim is reconciled, review and retry explicitly. A paused in-flight inference may finish at the selected provider but the response is discarded. Pause work does not pause unrelated scheduled jobs, ordinary chat memory, or other profiles. Existing global stop checks remain in force.

## Storage and recovery

Life stores up to 30 briefs and outputs, 80 activity entries and 60 review snapshots per profile under its life directory. Clear drafts and events also removes the standing focus and cancels the reminder watch and background app and calendar access. Ratings, review counts and other jobs remain. The model can be wrong. Basic filters block some unsupported build tools and offline conflicts. If a brief is blocked, revise it with evidence or choose another model for a new brief. A successful model response only indicates a draft available for human review.

Memory recovery is a separate opt-in. It saves plaintext user and assistant text in private receipt files before the asynchronous encoding worker takes ownership. The normal worker removes a successful receipt. After a restart the scheduler can recover unclaimed writes older than two minutes. Interrupted or failed writes are counted separately and never replayed blindly. Files older than 24 hours are removed on the next eligible scheduler pass. Disabling recovery stops new receipts and replay. Keep this off for sensitive sessions or if the local disk is not sufficiently protected.

## Engineering handoff

Run the desktop build and `e2e/life.spec.ts` with `PULSE_E2E_WORKSPACE=1` for a disposable project and mock inference provider. Add `PULSE_TEST_NORMAL_CHAT=1` to start from a chat request. Check setup, results and pause separately from live voice and app control.

Remaining validation includes real sleep and login cycles, a seven-day unattended trial, longer-term paired learning measurements and cross-machine release verification. Project execution is restricted to the documented file recipes. Broader repository edits and arbitrary software tasks remain out of scope for these permissions. No arbitrary project shell, auto-merge, file deletion, account access or publishing is enabled by Life.

## Decision and execution flow

1. Chat and voice share `owner-command.ts` for local status, pause, resume, reveal and stop commands. Only whole commands from the active local owner qualify. Ordinary chat goes to the selected provider. Attachments, queued sends, hidden text and other profiles stay outside the main composer shortcut.
2. The profile worker ranks changed files inside an existing recursive grant. Goal terms in the filename take precedence, followed by the approved priority, user feedback, recent outcomes for that operation in the same grant, and stable order. Timeline records why a task was chosen. This changes task order without expanding permissions or training model weights.
3. A worker pass can continue to a second or third selection after verifying the preceding output. It yields between operations, checks for pause and grant changes, and stops starting additional work after two seconds. The next scheduler pass can continue the backlog. Existing power, publication and scope checks still apply.
4. `life_attention.py` selects one event for the active profile. Approval requests outrank folder and app issues, project access requests, blocked objectives and recent outputs. Chat, Home, voice status and notifications use that decision. A dismissal is stored against the event, preserves files and cannot approve or dismiss a pending computer action. A new result gets a new identity.
5. A lightweight status poll carries a revision. When it changes, Desktop refreshes the detailed activity view. The full view also has a periodic fallback. The gateway scheduler owns unattended checks. Closing the app does not by itself install or start the gateway.

## Mac verification record

| Workflow | Evidence | Limits |
| --- | --- | --- |
| First launch, chat and queue | Electron with an isolated local profile reached onboarding without a provider, received a test reply and exercised queue, stop and steering controls | Mock inference |
| Activity and Brain | Opened controls, started and stopped a watch, opened project selection, paused work and navigated to the memory graph | No personal vault used |
| Home and conversation | Animated home, Voice and Apps panels, background project chooser, real sample file output and independent Python probe, typed pause and resume, pause retained on reload | Folder picker supplied a temporary test path |
| Background execution | Approved a function, closed Desktop, ran the scheduler worker, loaded the generated function, checked the original and reopened Desktop to verify the result | A short scheduler run on an awake Mac |
| Project decisions | Regression tests cover three verified files, owner direction, past outcomes, isolated grants, duplicate dismissal, stale feedback and protected approvals | Supported file operations only |
| Voice and gateway | Automated checks cover command dispatch, stale owners, wake capture, rearming, model changes and reconnect behavior | Physical microphone, live transcription and the owner's provider were not exercised |

Open acceptance work includes testing authenticated app actions against disposable documents, manually reviewing every secondary screen at narrow and wide sizes, and testing sleep, login and extended unattended recovery. No claim of complete hands-free computer control follows from the isolated tests.
