<h1 align="center">PULSE</h1>
<p align="center">
  <strong>Personal Unified Learning System for Engagement</strong><br>
  <em>An intelligence that grows with you.</em>
</p>

<p align="center">
  <a href="#the-vision">Vision</a> &nbsp; · &nbsp;
  <a href="#pulse-today">PULSE today</a> &nbsp; · &nbsp;
  <a href="#first-run">First run</a> &nbsp; · &nbsp;
  <a href="#what-carries-over">Memory</a> &nbsp; · &nbsp;
  <a href="#inside-pulse">Source guide</a>
</p>

---

## The vision

Imagine returning to a project after six months. You ask, *“Should we try again?”*

A useful answer depends on why you stopped. Maybe the idea was sound, but the equipment was too expensive. Maybe you promised someone you would wait. Maybe the goal itself has changed. PULSE should be able to find the original decision, explain what has changed since then, and ask whether the goal still matters to you.

That is the personal intelligence we want to build. Its purpose is to **improve your life over time** by understanding what you care about and helping you act on it.

### What defines PULSE

These six principles guide development. Some describe long-term goals that are still being built and tested.

| Principle | What it should mean in everyday use |
| --- | --- |
| **Memory** | Connect people, events and decisions. When you correct a detail, keep enough history to explain why an earlier conclusion changed. |
| **Cognition** | Look for the intention behind a request. Question weak assumptions, weigh the consequences and tell you when a missing fact could change the answer. |
| **Evolution** | Learn from outcomes. If a routine fails, identify the cause, try a better approach and check whether it actually helped before reusing it. |
| **Initiative** | Notice when a blocker disappears or a commitment is slipping. Bring it up at a useful moment and act within the permissions you have given. |
| **Identity** | Carry a consistent personality and understanding of your shared history across conversations, devices and changes of model. |
| **Expression** | Adapt voice, timing, tone and humor to the moment. Recognize when a brief answer helps and when to pause and listen. |

### A lifetime of understanding

A preference you expressed years ago may no longer fit. A person who once helped you on a project may now be your business partner. PULSE should let you revisit what it remembers, correct its interpretation and decide what it can carry forward.

The long-term goal is for PULSE to grow alongside you while leaving you free to change your mind.

---

## PULSE today

PULSE is a personal AI assistant for work that spans days. Start a task in your terminal, find the decision behind it in a past conversation, and turn the steps that worked into a routine you can run again.

### One project, three conversations

> **Monday · Set a preference**
>
> “When we review a release, show me blockers first. Include a link to each failed check.”

> **Wednesday · Recover a decision**
>
> “Search our release notes and past chats. Why did we postpone the Windows build? Quote the decision and flag anything still uncertain.”

> **Friday · Repeat the work**
>
> “Use Monday’s format for the weekly review. Show me a draft here. If I approve it, schedule it for Fridays at 4 PM India time.”

These are example requests. Reading project files requires workspace access. Scheduled delivery needs a running scheduler and a configured destination.

## First run

Choose an installer below. Save the linked script under the filename shown, review it, then run the command from the download directory.

| Platform | Installer | Run |
| --- | --- | --- |
| macOS or Linux | [install.sh](https://pulse-agent.anxious-research.com/install.sh) | `bash install.sh` |
| Windows PowerShell | [install.ps1](https://pulse-agent.anxious-research.com/install.ps1) | `.\install.ps1` |

Open a fresh terminal. Configure your model provider or endpoint, check the installation, then start a conversation.

```sh
pulse setup
pulse doctor
pulse
```

**Try a read-only first request**

> “Look at the current directory. Tell me what this project does and which file I should read first. Cite the lines you used. Leave every file unchanged.”

<details>
<summary><strong>Change models or troubleshoot setup</strong></summary>

- Run `pulse model` to select another model. Available choices depend on your provider configuration.
- If your shell cannot find `pulse`, reopen it and check the installer's PATH instructions.
- Run `pulse doctor` to check your configuration before connecting a messaging account.
- Use `pulse update` to update an existing installation.

</details>

## What carries over

| When you need… | Ask PULSE to… | Where to check |
| --- | --- | --- |
| A standing preference | Remember how you like reports formatted | User profile and saved memory |
| The reason behind a choice | Find the discussion and quote the original message | Session history |
| A repeatable process | Save a successful sequence of steps as a skill | Saved skills |
| A recurring check | Run that skill on a schedule | Scheduled jobs |

A correction can change what happens next. If a report comes back too long, specify the new limit and ask PULSE to update the saved procedure. Run it once on a familiar example before scheduling it.

## Connect a channel

Choose a messaging service during setup, then start the gateway.

```sh
pulse gateway setup
pulse gateway start
```

Send a test message from your chosen channel. Confirm the reply arrives in the intended conversation before scheduling reports. The gateway supports services including Telegram, Discord, Slack, WhatsApp and Signal.

## Inside PULSE

| Follow the path from… | Start here |
| --- | --- |
| A terminal command or incoming message | [CLI](./pulse_cli/) · [Gateway](./gateway/) |
| A model request to an external action | [Providers](./providers/) · [Tools](./tools/) |
| A reusable procedure to an extension | [Skills](./skills/) · [Plugins](./plugins/) |
| A proposed change to its verification | [Specifications](./specs/) · [Tests](./tests/) · [Evaluations](./evals/) |

<details>
<summary><strong>Memory design and review notes</strong></summary>

Read the [brain audit](./BRAIN_AUDIT.md) alongside the [compliance notes](./BRAIN_COMPLIANCE.md). The [roadmap](./BRAIN_V3_ROADMAP.md) describes planned work. Check the implementation and tests before relying on a roadmap item.

</details>

---

<p align="center">
  <a href="./CONTRIBUTING.md#development-setup">Development setup</a> &nbsp; · &nbsp;
  <a href="./SECURITY.md">Report a security issue</a> &nbsp; · &nbsp;
  <a href="./LICENSE">MIT license</a>
</p>

<p align="center">
  <strong>Built to understand. Designed to evolve.</strong><br>
  <sub>ANXIOUS RESEARCH</sub>
</p>
