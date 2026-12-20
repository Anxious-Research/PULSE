"""Standing instructions for the existing Life worker and profile. No separate timer."""
from __future__ import annotations

import csv
import json
import os
import re
import stat
import subprocess
import time
import uuid

from . import life_objectives as objectives
from . import life_work as work
from .life_recipes import RECIPES, transform

ACTIONS = ("focus_reply", "remember_reply", "alerts_on", "alerts_off", "follow", "stop_following", "care", "stop_care")
GOALS = {
    "python": "Repair missing Python block colons",
    "json": "Fix trailing JSON commas",
    "notes": "Collect open tasks from notes",
    "csv": "Remove duplicate rows from export",
}
DEFAULT_ORDER = tuple(GOALS)
GOALS.update(examples="Build a helper from Python test examples", function="Build a Python function from examples")
MAX_ENTRIES = 250
MAX_DAILY = 12


def checked_priority(suggestion, choices, context):
    """Veto a conflicting model choice. Never infer a new permission from prose."""
    if suggestion not in choices:
        return "default"
    terms = {"notes": r"notes?|markdown|checklists?|md", "csv": r"csv|spreadsheets?|duplicates?",
             "examples": r"tests?|assertions?|examples?", "function": r"functions?|specs?|examples?",
             "python": r"python|py", "json": "json"}
    for text in (context.get("owner_reply", ""), context.get("direction") or "", context["focus"]):
        # A category mentioned after "before" describes deferred work.
        text = re.split(r"\s+before\s+", text, maxsplit=1, flags=re.I)[0]
        named = {k for k in choices if re.search(r"\b(?:" + terms[k] + r")\b", text, re.I)}
        if named:
            return suggestion if suggestion in named else "default"
    return suggestion


def _scope(project):
    return [project["path"], project["device"], project["inode"]]


def revoke(state):
    care = state.pop("care", None)
    focus = state.get("focus")
    if focus:
        focus.pop("priority", None)
        for item in list(state["items"]):
            if item["kind"] == "focus" and item["status"] in ("working", "blocked", "queued"):
                state["items"].remove(item)
                if item.get("reply"):
                    focus["reply"] = item["reply"]
                focus.update(next=0, cooldown=0, seen="")
    if not care:
        return
    if focus and focus.get("automatic"):
        state.pop("focus", None)
        state["items"] = [i for i in state["items"] if i["kind"] != "focus"]
    for task in state.get("objectives", []):
        if task.get("care") == care["id"] and task["status"] in objectives.ACTIVE:
            task.update(status="stopped", reason="Folder automation stopped")


def change(action, key, value):
    now = int(time.time())
    with work.edit() as state:
        if action in ("alerts_on", "alerts_off"):
            state["alerts"] = action == "alerts_on"
            return {"ok": True}
        if action == "stop_care":
            revoke(state)
            work.log(state, "Folder automation stopped", now)
            return {"ok": True}
        if action == "stop_following":
            state.pop("focus", None)
            state["items"] = [i for i in state["items"] if i["kind"] != "focus"]
            work.log(state, "Standing focus removed", now)
            return {"ok": True}
        if not work._allowed():
            raise ValueError("Resume Life first")
        if action in ("focus_reply", "remember_reply"):
            live = state.get("focus")
            last = next((i for i in state["items"] if i["kind"] == "focus"), None)
            reply = value.strip()
            if (not live or not last or last["id"] != key or last["status"] not in ("review", "rated")
                    or not 1 <= len(reply) <= 500):
                raise ValueError("Check the latest message before replying")
            if live.get("reply"):
                raise ValueError("A reply is already pending")
            if action == "remember_reply":
                from .session import get_write_vault, resolve_settings
                from .user_model import record_user_fact
                if not resolve_settings().enabled:
                    raise ValueError("Brain disabled")
                saved = record_user_fact(get_write_vault(), reply, evidence_id="life-reply-" + key)
                if saved.get("action") not in ("created", "reinforced", "superseded"):
                    raise ValueError("Could not save that preference")
            live.update(reply=reply, next=0, cooldown=0, seen="")
            last["answered"] = True
            work.log(state, "Reply received" + (" · preference saved" if action == "remember_reply" else ""), now)
        if action == "follow":
            if key not in (*work.MODELS, state["model"]) or not 1 <= len(value.strip()) <= 500:
                raise ValueError("Enter a focus and choose a gateway model")
            state["items"] = [i for i in state["items"] if i["kind"] != "focus"]
            if len(state["items"]) >= 30:
                raise ValueError("Clear an older draft first")
            state["focus"] = dict(text=value.strip(), model=key, next=0, since=now, id=uuid.uuid4().hex)
            work.log(state, "Standing focus saved", now)
        elif action == "care":
            project = state.get("project")
            if not project or key != project["path"] or state.get("care"):
                raise ValueError("Review the selected folder")
            kinds = json.loads(value)
            if not isinstance(kinds, list) or not kinds or not all(k in DEFAULT_ORDER for k in kinds):
                raise ValueError("Select a supported action")
            with objectives._root(project):
                state["care"] = dict(id=uuid.uuid4().hex, scope=_scope(project), kinds=list(dict.fromkeys(kinds)),
                                     next=0, checked=0, seen={}, reason="Waiting for first check")
            work.log(state, "Folder automation approved · " + ", ".join(kinds), now)
    return {"ok": True}


def _files(root, kinds):
    extensions = {"." + RECIPES[k][0]: k for k in kinds}
    files = {}
    with os.scandir(root) as entries:
        for n, entry in enumerate(entries):
            if n >= MAX_ENTRIES:
                raise ValueError("Choose a smaller folder with at most 250 entries")
            name = entry.name
            kind = extensions.get(os.path.splitext(name)[1].lower())
            if not kind or name.lower().startswith("pulse-") or not re.fullmatch(
                    r"[a-zA-Z0-9_-][a-zA-Z0-9_. -]{0,95}", name):
                continue
            info = entry.stat(follow_symlinks=False)
            if stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= objectives.LIMIT:
                files[name] = (kind, [info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns])
    return files


def _evaluate(state, care, root, now):
    from .life_workspace import discover, prioritize
    files = discover(root, care) if care.get("tree") else _files(root, care["kinds"])
    seen = care["seen"] = {k: v for k, v in care["seen"].items() if k in files}
    if care.get("tree"):
        care["summaries"] = {k: v for k, v in care.get("summaries", {}).items()
                             if k in files and seen.get(k) == files[k][1]}
    tasks = state.setdefault("objectives", [])
    active = {i["source"] for i in tasks if i["status"] in objectives.ACTIVE}
    changes = [(k, name, signature) for name, (k, signature) in files.items()
               if name not in active and seen.get(name) != signature]
    focus = state.get("focus", {})
    priority = focus.get("priority") if focus.get("care") == care["id"] else None
    reasons = {}
    if care.get("tree"):
        reasons = prioritize(changes, state, priority)
    else:
        changes.sort(key=lambda c: (c[0] != priority, care["kinds"].index(c[0]), c[1]))
    care.update(eligible=len(files), pending=len(changes))
    if not changes:
        return "No new changes" if files else "No matching files yet"
    stamps = state["care_runs"] = [t for t in state.get("care_runs", []) if t > now - 86400]
    if len(stamps) >= MAX_DAILY:
        return "Waiting for daily output budget"
    if not work._power_ok():
        return "Waiting for power or disk space"
    deadline = time.monotonic() + 0.5
    for change in changes[:12 if care.get("tree") else 1]:
        before = len(stamps)
        reason = _consider(state, care, root, now, seen, tasks, stamps, change)
        if len(stamps) > before and change[1] in reasons:
            task = tasks[0]
            task["selection"] = reasons[change[1]]
            work.log(state, f"Why {task['source']} · {task['selection']}", now)
        if not reason.endswith(" · no work needed") or time.monotonic() > deadline:
            break
    return reason


def _consider(state, care, root, now, seen, tasks, stamps, change):
    kind, name, signature = change
    raw = objectives._read(root, name)
    if care.get("tree") and name.lower().endswith("readme.md") and name.count("/") < 2:
        # Only a small local excerpt. A file can never grant authority.
        excerpt = " ".join(raw[:900].decode("utf-8", errors="replace").split())[:240]
        summaries = care.setdefault("summaries", {})
        if len(summaries) < 4 or name in summaries:
            summaries[name] = excerpt
    try:
        result = transform(kind, raw)
    except (ValueError, csv.Error, RecursionError, OverflowError):
        seen[name] = signature
        care["pending"] -= 1
        work.log(state, f"Needs review · {name} could not be safely transformed", now)
        return f"Needs review · {name}"
    if result.changed and len(tasks) >= 20:
        referenced = {i.get("after") for i in tasks}
        oldest = next((i for i in reversed(tasks) if i.get("care") and
                       i["status"] == "verified" and i["id"] not in referenced), None)
        if not oldest:
            return "Remove a completed objective to free space"
        tasks.remove(oldest)
        work.log(state, f"Earlier automatic result kept on disk · {oldest['output']}", now)
    seen[name] = signature
    care["pending"] -= 1
    if not result.changed:
        return f"Checked {name} · no work needed"
    spec, token = objectives._spec(state, json.dumps(dict(goal=GOALS[kind], source=name)))
    source_hash = objectives.digest(raw)
    match = next((i for i in tasks if i.get("care") == care["id"] and
                  i["source"] == name and i.get("observed") == source_hash), None)
    if match:
        return f"Already handled · {name}"
    task = dict(**spec, token=token, id=uuid.uuid4().hex, created=now, status="queued", next=0,
                failures=0, runs=0, reason=result.evidence, care=care["id"], observed=source_hash)
    tasks.insert(0, task)
    if state.get("focus"):
        state["focus"]["next"] = 0
    stamps.append(now)
    work.log(state, f"Selected {name} · {result.evidence}", now)
    return f"Selected {name} · {result.evidence}"


def scan(now, *, continuing=None):
    care = work.read().get("care")
    if not care or (continuing is None and care["next"] > now):
        return
    with work.edit() as state:
        care = state.get("care")
        if not care or not work._allowed():
            return
        if continuing is None:
            if care["next"] > now:
                return
        elif (care["id"] != continuing or not care.get("tree") or
              not care.get("pending") or care.get("issue")):
            return
        project = state.get("project")
        if not project or _scope(project) != care["scope"]:
            revoke(state)
            work.log(state, "Project changed · folder access revoked", now)
            return
        previous = next(iter(state.get("objectives", [])), {}).get("id")
        care.pop("issue", None)
        try:
            if care.get("tree") and project["path"] == os.path.realpath(os.path.expanduser("~")):
                raise ValueError("Choose a project folder instead of your whole home folder.")
            with objectives._root(project) as root:
                reason = _evaluate(state, care, root, now)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            if isinstance(exc, PermissionError):
                reason = "I can’t read this folder. Check Files and Folders access or choose a different project."
            elif isinstance(exc, FileNotFoundError):
                reason = "A project file or folder moved. I’ll check again."
            elif isinstance(exc, ValueError):
                reason = str(exc)
            else:
                reason = "Project scan interrupted. I’ll try again."
            care["issue"] = reason
            if reason != care["reason"]:
                work.log(state, reason, now)
        care.update(checked=now, next=now+(300 if care.get("issue") else 55), reason=reason)
        if care.get("tree") and not care.get("issue"):
            tasks = state.get("objectives", [])
            if tasks and tasks[0]["id"] != previous and tasks[0].get("care") == care["id"] and tasks[0]["status"] == "queued":
                return care["id"], tasks[0]["id"]


def run_project_cycle(now):
    """Continue after a checked publication, yielding promptly to other profile work."""
    deadline = time.monotonic() + 2
    continuing = None
    for _ in range(3):
        selected = scan(now, continuing=continuing)
        if continuing and not selected:
            break
        objectives.advance()
        if not selected or time.monotonic() >= deadline:
            break
        continuing, task_id = selected
        state = work.read()
        if not any(i["id"] == task_id and i.get("verified") and i["status"] == "verified"
                   for i in state.get("objectives", [])):
            break
        now = int(time.time())


def _results(state):
    """Give the local adviser recent evidence. Only sample a still-authorized, verified index."""
    items = [i for i in state.get("objectives", []) if i.get("verified") and
             i["status"] in ("verified", "watching")]
    results = []
    for item in sorted(items, key=lambda i: i["verified"], reverse=True)[:4]:
        result = dict(source=item["source"], checked=item["verified"], outcome=item["evidence"][:180])
        results.append(result)
        if (item["recipe"] != "notes" or not item.get("care")
                or item["care"] != state.get("care", {}).get("id")):
            continue
        try:
            with objectives._root(state["project"]) as root:
                data = objectives._read(root, item["output"], objectives.LIMIT * 2)
                if (objectives.digest(data) == item["output_hash"] and data and
                        objectives.digest(objectives._read(root, item["source"])) == item["input_hash"]):
                    result["open_task"] = data.decode().splitlines()[0].partition("\t")[2][:160]
        except (OSError, ValueError):
            continue
    return results


def reflect(now):
    """On new evidence, plan a next step for one owner-defined focus, locally."""
    from .life import _source, _open, _jobs
    from .user_model import current_model
    state = work.read()
    focus = state.get("focus")
    if not focus or now < focus["next"] or (focus.get("automatic") and (state.get("care") or {}).get("issue")):
        return
    vault, _ = _source()
    profile = current_model(vault) if vault else None
    facts = [f.content[:180] for f in sorted(profile.all_facts, key=lambda f: f.valid_from or 0, reverse=True)
             if not f.scope and f.fact_type in ("preference", "goal", "constraint")][:5] if profile else []
    pending = [i["text"][:140] for i in _open(vault, now) if i["due"] and i["due"] <= now+86400][:4]
    failed = [j["name"][:120] for j in _jobs() if j["status"] in ("error", "delivery_failed")][:3]
    with work.edit() as state:
        live = state.get("focus")
        if not live or live["id"] != focus["id"] or live["next"] > now or not work._allowed():
            return
        results = _results(state)
        care = state.get("care", {})
        choices = care.get("kinds", [])
        evidence = dict(focus=live["text"], direction=live.get("direction"), preferences=facts, due=pending, failed=failed,
                        verified=results, available=choices)
        if care.get("tree"):
            evidence["project"] = dict(structure=care.get("markers", []), overview=care.get("overview"),
                                       summaries=care.get("summaries", {}), feedback=care.get("feedback", {}))
        content = json.dumps(evidence, ensure_ascii=False)
        fingerprint = objectives.digest(content.encode())
        live.update(next=now+300, checked=now)
        if fingerprint == live.get("seen") or now < live.get("cooldown", 0):
            return
        recent = [i for i in state["items"] if i["kind"] == "focus"]
        if any(i["status"] in ("queued", "working", "blocked") for i in recent):
            return
        if len(recent) >= 5 or (recent and len(state["items"]) >= 30):
            state["items"].remove(recent[-1])
        if len(state["items"]) >= 30:
            return
        reply = live.pop("reply", None)
        if reply:
            evidence["owner_reply"] = reply
            if recent:
                evidence["previous_message"] = recent[0].get("output", "")[:650]
            content = json.dumps(evidence, ensure_ascii=False)
        for old in recent:
            if old["status"] == "review":
                old.update(status="past")
        live.update(seen=fingerprint, cooldown=now+3600)
        task = work._item(live["text"], now, "focus")
        state["items"].insert(0, dict(task, model=live["model"], context=content, reply=reply,
                                       choices=choices, care=care.get("id")))
        work.log(state, "Reply queued" if reply else "Focus review queued · new context", now)


def tick_status(state, pulse, now):
    tick = pulse.get("tick")
    fresh = bool(tick and 0 <= now - tick < 180)
    tasks = state.get("objectives", [])
    status = "Waiting for scheduler" if not tick else "Check gateway" if not fresh else "Ready"
    if fresh:
        status = "Watching" if any(state.get(k) for k in ("care", "continuous", "agenda", "calendar")) else "Ready"
        if any(i["status"] == "working" and now < i["started"] + work.LEASE for i in state["items"]):
            status = "Thinking"
        elif any(i["status"] in ("staged", "learning") for i in tasks):
            status = "Verifying"
        elif any(i["status"] == "queued" for i in tasks):
            status = "Queued"
        elif state.get("desktop"):
            job = state["desktop"]
            status = job["phase"]
            if status in ("Acting", "Thinking", "Observing") and job["next"] <= now:
                status = "Waiting to retry"
        elif state.get("focus"):
            status = "Following your focus"
    return dict(tick=tick, fresh=fresh, status=status)
