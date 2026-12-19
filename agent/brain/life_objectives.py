"""Explicit file objectives inside the existing profile's Life queue."""
from __future__ import annotations

from contextlib import contextmanager
import csv
import hashlib
import json
import os
import stat
import subprocess
import time
import uuid

from . import life_work as work
from .life_project import _open_root
from .life_recipes import RECIPES, plan, transform

STARTED = int(time.time())
LIMIT = 256 * 1024
ACTIVE = ("queued", "watching", "waiting", "staged", "learning")
ACTIONS = ("preview_objective", "delegate", "stop_objective", "retry_objective",
           "dismiss_objective", "reset_csv", "learn_csv")
CSV_GOAL = "Validate and deduplicate CSV tables with a consistent delimiter"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _spec(state, value):
    project = state.get("project")
    if not project:
        raise ValueError("Choose a project first")
    request = json.loads(value)
    if not isinstance(request, dict):
        raise ValueError("Expected a project objective")
    goal, source = request.get("goal"), request.get("source")
    if not isinstance(goal, str) or not isinstance(source, str):
        raise ValueError("Enter a goal and input file")
    recipe = plan(goal, source)
    priority = request.get("priority", "normal")
    deadline = request.get("deadline", 0)
    if priority not in ("normal", "high") or type(deadline) is not int or deadline < 0:
        raise ValueError("Invalid priority or deadline")
    after = request.get("after", "")
    if not isinstance(after, str):
        raise ValueError("Invalid prerequisite")
    if after and not any(i["id"] == after for i in state.get("objectives", [])):
        raise ValueError("Unknown prerequisite")
    spec = dict(goal=goal.strip(), source=source, recipe=recipe, criteria=RECIPES[recipe][2],
                repeat=request.get("repeat") is True, priority=priority, deadline=deadline, after=after)
    scope = [project[k] for k in ("path", "device", "inode")]
    key = digest(json.dumps([scope, spec], sort_keys=True).encode())
    return spec, key


def change(action, key, value):
    now = int(time.time())
    with work.edit() as state:
        items = state.setdefault("objectives", [])
        if action in ("reset_csv", "learn_csv"):
            state["csv_frozen"] = action == "reset_csv"
            work.log(state, "CSV learning disabled and baseline restored" if state["csv_frozen"]
                     else "CSV learning enabled", now)
            return {"ok": True}
        if action in ("preview_objective", "delegate"):
            if not work._allowed():
                raise ValueError("Enable Life first")
            spec, token = _spec(state, value)
            if action == "preview_objective":
                return dict(token=token, **spec)
            if key != token:
                raise ValueError("Scope changed. Review the plan again")
            duplicate = next((i for i in items if i["token"] == key), None)
            if duplicate:
                return {"ok": True, "id": duplicate["id"]}
            if len(items) >= 20:
                raise ValueError("Remove a finished responsibility first")
            item = dict(**spec, token=key, id=uuid.uuid4().hex, created=now, status="queued",
                        next=0, failures=0, runs=0, reason="Approved · waiting for a scheduler tick")
            items.insert(0, item)
        else:
            item = next((i for i in items if i["id"] == key), None)
            if not item:
                raise ValueError("Objective no longer available")
            if action == "stop_objective":
                item.update(status="stopped", reason="Permission revoked")
            elif action == "retry_objective" and item["status"] in ("blocked", "waiting") and work._allowed():
                item.update(status="queued", next=0, failures=0, reason="Retry authorized")
            elif action == "dismiss_objective" and item["status"] not in ACTIVE:
                if any(i["after"] == key for i in items):
                    raise ValueError("Another responsibility depends on this one")
                items.remove(item)
            else:
                raise ValueError("Objective changed. Refresh and review")
        work.log(state, f"{action.replace('_', ' ')} · {item['source']}", now)
        return {"ok": True, "id": item["id"]}


@contextmanager
def _root(project):
    fd = _open_root(project["path"])
    try:
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) != (project["device"], project["inode"]):
            raise ValueError("Project was replaced. Reauthorize the folder")
        yield fd
    finally:
        os.close(fd)


def _read(root, name, limit=LIMIT):
    fd = os.open(".", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
    try:
        parts = name.split("/")
        if any(p in ("", ".", "..") for p in parts):
            raise ValueError("Unsafe path")
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
            raise ValueError("Expected one regular file within the size limit, without links")
        file = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(file, "rb") as stream:
            if not os.path.samestat(info, os.fstat(file)):
                raise ValueError("File changed during inspection")
            data = stream.read(limit + 1)
            if len(data) > limit:
                raise ValueError("File grew beyond the size limit")
            return data
    finally:
        os.close(fd)


def _publish(fd, name, data):
    # A crash can leave the staging file, the published link, or both.
    # A private, unpredictable staging name is never opened for overwrite.
    temp = "." + name + ".pending"
    try:
        stage_info = os.stat(temp, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        stage_info = None
    if stage_info:
        # Never unlink a foreign entry. A complete abandoned stage with
        # matching bytes can be linked in place. Partial stages need review.
        if not stat.S_ISREG(stage_info.st_mode) or stage_info.st_nlink > 2:
            raise ValueError("Unexpected staging entry")
        if stage_info.st_nlink == 1:
            if _read(fd, temp, LIMIT * 2) != data:
                raise ValueError("Incomplete stage. Inspect the pending file before retry")
            if not work._allowed():
                raise ValueError("Paused during recovery")
            os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        if not os.path.samestat(stage_info, os.stat(name, dir_fd=fd, follow_symlinks=False)):
            raise ValueError("Conflicting staging entry")
        os.unlink(temp, dir_fd=fd)
        os.fsync(fd)
    try:
        existing = _read(fd, name, LIMIT * 2)
    except FileNotFoundError:
        stage = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
            if not work._allowed():
                raise ValueError("Paused before publication")
            os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(temp, dir_fd=fd)
        os.fsync(fd)
        existing = _read(fd, name, LIMIT * 2)
    if existing != data:
        raise ValueError("Output conflict. Existing file preserved")


def _procedures(goal):
    from .outcomes import Procedure, find_procedure
    from .session import get_agent_vault, resolve_settings
    if not resolve_settings().enabled:
        return []
    vault = get_agent_vault()
    node = find_procedure(vault, goal) if vault else None
    if not node or node.frontmatter.status in ("archived", "superseded"):
        return []
    proc = Procedure.from_node(node)
    if proc.goal != goal:
        return []
    return list(dict.fromkeys(
        o["action"] for o in reversed(proc.outcomes)
        if o.get("action") and o.get("verification") == "verified" and o.get("verdict") == "success"
        and str(o.get("event_id", "")).startswith("objective-")
    ))[:5]


def _remember(item):
    from .outcomes import record_outcome
    from .session import get_write_vault, resolve_settings
    if not resolve_settings().enabled:
        item["memory"] = "Brain disabled"
        return
    goal = CSV_GOAL if item["recipe"] == "csv" else item["criteria"]
    event = "objective-" + item["id"] + "-" + item["input_hash"]
    vault = get_write_vault()
    if item["recipe"] == "csv" and item.get("lesson"):
        failed = record_outcome(vault, goal=goal, action="comma v1", result="Inconsistent table",
                                verdict="failure", failure_mode="Delimiter mismatch",
                                verification="verified", event_id=event+"-baseline", source_turn=event)
        if not failed.get("ok"):
            raise ValueError("Could not record baseline failure")
    result = record_outcome(vault, goal=goal, action=item["method"],
                            result=item["evidence"] + " " + item.get("lesson", ""),
                            verification="verified", event_id=event, source_turn=event,
                            evidence_refs=["sha256-" + item["output_hash"]])
    if not result.get("ok"):
        raise ValueError("Could not record verification in Brain")
    item["memory"] = result["procedure_id"]


def _eligible(item, now):
    # Reconcile a completed watch once after the worker starts. Do not
    # bypass backoff or resume a stopped, blocked or completed grant.
    return (item["status"] in ACTIVE and now >= item["next"]) or (
        item["status"] == "watching" and item["checked"] < STARTED and not item["failures"])


def due(state, now):
    return any(_eligible(i, now) for i in state.get("objectives", []))


def _select(state, now):
    items = state.get("objectives", [])
    ready = [i for i in items if _eligible(i, now)]
    # Age a deferred item above fresh high-priority checks after five minutes.
    return min(ready, key=lambda i: (i["status"] not in ("staged", "learning"),
                                   now - max(i["next"], i["created"]) < 300,
                                   i["priority"] != "high", i["deadline"] or float("inf"),
                                   i.get("checked", 0), i["created"]), default=None)


def _advance(state, item, now):
    spec, token = _spec(state, json.dumps(item))
    if token != item["token"] or spec["recipe"] != item["recipe"]:
        raise ValueError("Stored scope changed. Request a new approval")
    if item.get("output"):
        expected = f"PULSE-{item['id'][:12]}-{item['input_hash'][:12]}.{RECIPES[item['recipe']][1]}"
        if item["output"] != expected or "/" in expected:
            raise ValueError("Invalid result path")
    if item.get("care"):
        care = state.get("care")
        if not care or care["id"] != item["care"] or item["recipe"] not in care["kinds"]:
            raise ValueError("Folder automation stopped")
    if item["status"] == "learning":
        with _root(state["project"]) as root:
            if (digest(_read(root, item["source"])) != item["input_hash"]
                    or digest(_read(root, item["output"], LIMIT*2)) != item["output_hash"]):
                raise ValueError("Input or output changed before verification")
        _remember(item)
        item["verified"] = now
        item.update(status="watching" if item["repeat"] and item["runs"] < 20 else "verified",
                    reason="Verified on disk", failures=0, next=now + 300)
        work.log(state, f"{item['source']} · {item['evidence']}", now)
        return
    if item["after"] and not any(i["id"] == item["after"] and i["status"] in ("verified", "watching")
                                 and i["runs"] for i in state["objectives"]):
        item.update(status="waiting", next=now+60, reason="Waiting for verified prerequisite")
        return
    if not work._power_ok():
        item.update(next=now+300, reason="Waiting for power or disk space")
        return
    with _root(state["project"]) as root:
        raw = _read(root, item["source"])
        fingerprint = digest(raw)
        if item.get("care") and fingerprint != item.get("observed"):
            item.update(status="stopped", reason="New revision detected · pending recheck")
            state["care"]["seen"].pop(item["source"], None)
            return
        if item["status"] == "watching" and fingerprint == item.get("input_hash"):
            if digest(_read(root, item["output"], LIMIT*2)) != item["output_hash"]:
                raise ValueError("Output changed after verification. Owner edits preserved")
            item.update(next=now + 300)
            return
        if item["status"] == "staged" and fingerprint != item["input_hash"]:
            raise ValueError("Input changed during work. Review and retry")
        if item["status"] == "staged":
            previous, learned = item["previous"], item["learned"]
        else:
            previous = _procedures(item["criteria"]) if item["recipe"] in ("function", "examples") else []
            learned = (item["recipe"] == "csv" and not state.get("csv_frozen")
                       and "strict dialect v2" in _procedures(CSV_GOAL))
        result = transform(item["recipe"], raw, learned, previous)
        if len(result.data) > LIMIT * 2:
            raise ValueError("Result exceeds the output budget")
        if item["status"] != "staged":
            name = f"PULSE-{item['id'][:12]}-{fingerprint[:12]}.{RECIPES[item['recipe']][1]}"
            item.pop("verified", None)
            item.pop("memory", None)
            item.update(status="staged", next=now, input_hash=fingerprint, output_hash=digest(result.data),
                        output=name, evidence=result.evidence, method=result.method, learned=learned,
                        attempts=result.attempts, previous=previous,
                        lesson=("Reused a verified procedure and retested every new example"
                                if result.method in previous else result.lesson), reason="Validated · publication pending")
            return
        if digest(result.data) != item["output_hash"] or _read(root, item["source"]) != raw:
            raise ValueError("Evidence changed since validation")
        _publish(root, item["output"], result.data)
        item.update(status="learning", runs=item["runs"] + 1, reason="Saving verified outcome")


def advance():
    """One responsibility per pass. Release the cross-process lock between checkpoints."""
    now = int(time.time())
    if not due(work.read(), now):
        return
    selected = None
    for _ in range(3):
        with work.edit() as state:
            if not work._allowed() or not state.get("project"):
                return
            item = _select(state, now)
            if not item or (selected and item["id"] != selected):
                return
            selected = item["id"]
            item["checked"] = now
            try:
                _advance(state, item, now)
            except (OSError, subprocess.SubprocessError, ValueError, RecursionError, OverflowError, csv.Error) as exc:
                transient = isinstance(exc, (OSError, subprocess.SubprocessError)) or item["status"] == "learning"
                item["failures"] += 1
                retry = transient and item["failures"] <= 4
                reason = str(exc) if isinstance(exc, ValueError) and type(exc) is ValueError else type(exc).__name__
                if not retry:
                    item["status"] = "blocked"
                elif item["status"] not in ("staged", "learning"):
                    item["status"] = "waiting"
                item.update(next=now + 60 * 2 ** min(4, item["failures"] - 1), reason=reason)
                if item["failures"] == 1 or not retry:
                    work.log(state, f"{item['source']} · {reason}", now)
                return
            if item["status"] not in ("staged", "learning") or item["next"] > now:
                return
