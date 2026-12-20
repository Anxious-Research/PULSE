"""Profile-scoped Life briefing. Use Brain and cron as the only sources of truth."""
from __future__ import annotations

import json
import threading
import time

from pulse_constants import get_pulse_home
from utils import atomic_json_write


def _paths():
    root = get_pulse_home() / "life"
    return root / "enabled", root / "reviews.json"


def _review_log():
    _, path = _paths()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _jobs():
    from cron.jobs import list_jobs

    return sorted([
        dict(name=j.get("name") or "Scheduled work", status=j.get("last_status") or "pending",
             enabled=bool(j.get("enabled", True)), last=j.get("last_run_at"), next=j.get("next_run_at"))
        for j in list_jobs(include_disabled=True)
    ], key=lambda j: j["last"] or "", reverse=True)


def _source():
    from .session import get_agent_vault, resolve_settings

    if not resolve_settings().enabled:
        return None, "disabled"
    vault = get_agent_vault()
    return vault, "connected" if vault else "unavailable"


def _open(vault, now):
    from .prospects import open_intentions

    return sorted([dict(id=i.node_id, text=i.text, due=i.due, state=i.due_state(now))
                   for i in open_intentions(vault)] if vault else [],
                  key=lambda item: item["due"] or float("inf"))


def _summary(jobs, intentions):
    return dict(failed=sum(j["status"] in ("error", "delivery_failed") for j in jobs),
                due=sum(i["state"] in ("due", "overdue") for i in intentions),
                pending=len(intentions), scheduled=sum(j["enabled"] for j in jobs))


def review_if_due(now=None):
    """Called only inside an admitted, locked cron tick. Store counts, never memory text."""
    flag, path = _paths()
    if not flag.exists():
        return
    now = int(time.time() if now is None else now)
    log = _review_log()
    if 0 <= now - log.get("checked", -1000) < 900:
        return
    vault, state = _source()
    jobs, intentions = _jobs(), _open(vault, now)
    summary = dict(**_summary(jobs, intentions), brain=state)
    from .life_workspace import review_signals
    review_signals(now, intentions, jobs)
    history = log.get("history", [])
    if not history or history[0]["summary"] != summary:
        history.insert(0, {"at": now, "summary": summary})
    if flag.exists():
        atomic_json_write(path, {"checked": now, "history": history[:60]}, mode=0o600)


def snapshot():
    from .life_work import read
    from .life_journal import health
    from cron.scheduler_ownership import live_gateway_ticking, owns_cron_tick_for
    from .outcomes import list_procedures
    from .user_model import current_model

    vault, state = _source()
    jobs = _jobs()
    intentions = _open(vault, time.time())
    model = current_model(vault) if vault else None
    facts = [dict(id=f.node_id, content=f.content, scope=f.scope, source=f.source,
                  confidence=f.confidence, kind=f.fact_type)
             for f in model.all_facts] if model else []
    procedures = [dict(goal=p.goal, successes=p.success_count, failures=p.failure_count,
                       status=p.status) for p in list_procedures(vault)] if vault else []
    log = _review_log()
    work = read()
    runtime = _runtime(work, log)
    for i in work["items"]:
        i.pop("context", None)
    from .life_workspace import briefing
    home = briefing(work, intentions, jobs, facts)
    import sys
    if sys.platform == "darwin":
        from .life_desktop import APPS
        home["apps"] = APPS
    first_visit = not (_paths()[0].parent / "work.json").exists()
    return dict(**runtime, work=work, home=home, first_visit=first_visit, encoding=health(), brain=state, checked=log.get("checked"),
                history=log.get("history", []), jobs=jobs, intentions=intentions,
                gateway=bool(owns_cron_tick_for() or live_gateway_ticking()),
                facts=facts, projects=[p["title"] for p in model.projects] if model else [],
                procedures=procedures, summary=_summary(jobs, intentions))


def change(action, node_id="", value=""):
    from .prospects import cancel_intention, complete_intention
    from .user_model import facts_for_scope, supersede_user_fact

    from . import life_objectives, life_autonomy
    if action == "latest_result":
        from .life_workspace import latest_result
        return latest_result(node_id)
    if action == "life_route":
        from .life_gateway import select
        return select(node_id, value)
    if action == "desktop_grant":
        from .life_desktop import grant
        return grant(value)
    if action == "desktop_stop":
        from .life_desktop import configure
        return configure("stop computer use")
    if action == "desktop_review":
        from .life_inputs import review
        return review(node_id, value)
    if action == "conversation":
        from .life_workspace import conversation
        return conversation(value)
    if action == "replace_workspace":
        from .life_workspace import connect
        return connect(value, replacing=node_id)
    if action in ("arrive", "workspace"):
        from .life_workspace import arrive, connect
        return arrive() if action == "arrive" else connect(node_id)
    if action in life_autonomy.ACTIONS:
        return life_autonomy.change(action, node_id, value)
    if action in life_objectives.ACTIONS:
        return life_objectives.change(action, node_id, value)
    flag, _ = _paths()
    if action in ("durable", "volatile"):
        path = flag.parent / "durable"
        if action == "durable":
            path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            path.touch(mode=0o600)
        else:
            path.unlink(missing_ok=True)
    elif action in ("enable", "pause", "assign", "watch", "unwatch", "retry",
                    "select_project", "monitor", "forget_project", "watch_continuous", "cancel_work", "clear", "useful", "missed"):
        from .life_work import change as change_work
        change_work(action, node_id, value)
    else:
        vault, _ = _source()
        if not vault:
            raise ValueError("Brain unavailable")
        if action in ("complete", "cancel") and node_id in {i["id"] for i in _open(vault, time.time())}:
            fn = complete_intention if action == "complete" else cancel_intention
            if not fn(vault, node_id).get("ok"):
                raise ValueError("Could not update commitment")
        elif action == "correct" and 0 < len(value.strip()) <= 1000:
            fact = next((f for f in facts_for_scope(vault) if f.node_id == node_id), None)
            if not fact or fact.content.strip().casefold() == value.strip().casefold():
                raise ValueError("Select a current memory and enter a different correction")
            result = supersede_user_fact(vault, node_id, value.strip(), evidence_id="desktop-life")
            if result.get("action") != "superseded":
                raise ValueError("Correction not saved")
        else:
            raise ValueError("Invalid action or stale record")
    return {"ok": True}


def schedule_pass():
    """Run short local checks on the tick. Inference never holds the cron lock."""
    import logging
    from .life_journal import recover

    root = get_pulse_home() / "life"
    if not root.is_dir():
        return
    logger = logging.getLogger(__name__)
    try:
        recover()
    except Exception:
        logger.warning("Memory recovery incomplete", exc_info=True)
    if not (root / "enabled").exists():
        return
    now = int(time.time())
    try:
        review_if_due(now)
    except Exception:
        logger.warning("Life review unavailable", exc_info=True)
    log = _review_log()
    if not 0 <= now - log.get("tick", 0) < 30:
        atomic_json_write(_paths()[1], dict(log, tick=now), mode=0o600)
    from .life_work import read
    state = read()
    project = state.get("project")
    from .life_objectives import due
    if (due(state, now) or any(state.get(k) and state[k]["next"] <= now for k in ("care", "focus", "desktop", "calendar", "agenda"))):
        start_work()
        return
    if (project and project.get("metadata", True) and not 0 <= time.time() - project["checked"] < 300) or state.get("continuous"):
        start_work()
        return
    if state.get("watch", 0) <= time.time() and not any(
            i["status"] in ("queued", "working") for i in state["items"]):
        return

    start_work()


_worker_lock = threading.Lock()
_workers: dict[str, bool] = {}


def start_work():
    """Coalesce chat, voice and scheduler wakes per profile without dropping a trailing wake."""
    import contextvars
    import logging
    from .life_work import work_once

    profile = str(get_pulse_home())
    with _worker_lock:
        if profile in _workers:
            _workers[profile] = True
            return
        _workers[profile] = False

    def run():
        while True:
            try:
                work_once()
            except Exception:
                logging.getLogger(__name__).warning("PULSE work pass interrupted", exc_info=True)
            with _worker_lock:
                if not _workers[profile]:
                    del _workers[profile]
                    return
                _workers[profile] = False

    try:
        threading.Thread(target=contextvars.copy_context().run, args=(run,), name="pulse-worker", daemon=True).start()
    except Exception:
        with _worker_lock:
            _workers.pop(profile, None)
        raise


def presence():
    """Cheap home/menu read. No vault scans or conversation data."""
    from .life_work import read

    if not _paths()[0].exists():
        return {"enabled": False}
    return _runtime(read(), _review_log())


def _runtime(state, log):
    """One profile projection for voice, desktop, sidebar, alerts and chat."""
    from agent.estop import is_engaged
    from .life_autonomy import tick_status

    now = time.time()
    enabled = _paths()[0].exists()
    stopped = is_engaged()
    paused = stopped or not enabled
    heartbeat = tick_status(state, log, now)
    if paused:
        heartbeat.update(status="Stopped" if stopped else "Paused", fresh=False)
    desktop = state.get("desktop") or {}
    pending = desktop.get("pending") or {}
    approval = not paused and pending.get("expires", 0) > now and not pending.get("approved")
    issue = (state.get("care") or {}).get("issue")
    if not paused:
        if approval:
            heartbeat["status"] = "Needs approval"
        elif issue:
            heartbeat["status"] = "Project needs attention"
        elif desktop.get("phase") == "Blocked":
            heartbeat["status"] = "App needs attention"
        elif not state.get("route") and (desktop or state.get("focus") or any(
                item["status"] in ("queued", "blocked") for item in state["items"])):
            heartbeat["status"] = "Choose a model"
    active = not paused and heartbeat["status"] in ("Thinking", "Verifying", "Observing", "Acting", "Continuing")
    history = log.get("history", [])
    states = [item["status"] for item in state["items"]]
    objectives = state.get("objectives", [])
    alerts = [dict(id=i["id"], at=i["finished"], kind="message")
              for i in state["items"] if (i["kind"] == "focus" or i.get("initiative")) and i["status"] == "review"]
    alerts.extend(dict(id=i["id"], at=i["verified"], kind="verified")
                  for i in objectives if i.get("verified") and i["status"] in ("verified", "watching"))
    if approval:
        alerts.append(dict(id=pending["id"], at=pending["expires"] - 600, kind="approval"))
    alert = max(alerts, key=lambda a: a["at"], default=None)
    from .life_workspace import notice
    return dict(enabled=enabled, notice=None if paused else notice(state), checkIn=any(a["kind"] == "message" for a in alerts),
                alert=alert if not paused and state.get("alerts") else None, heartbeat=heartbeat, objectiveIssues=sum(i["status"] == "blocked" for i in objectives),
                verified=sum(bool(i.get("verified")) for i in objectives), paused=paused, ready=states.count("review"),
                working=active, queued=states.count("queued"),
                blocked=states.count("blocked"), watching=not paused and bool(desktop or state.get("care") or state.get("focus") or (state.get("project") and state["project"].get("metadata", True))
                              or any(i["status"] == "watching" for i in objectives)
                              or state.get("continuous") or state["watch"] > now),
                projectIssue=bool(issue or (state.get("project") and not state["project"].get("ok", True))),
                last=history[0]["summary"] if history else None)
