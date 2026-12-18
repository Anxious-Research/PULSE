"""Profile-scoped Life briefing. Use Brain and cron as the only sources of truth."""
from __future__ import annotations

import json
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
    summary = dict(**_summary(_jobs(), _open(vault, now)), brain=state)
    history = log.get("history", [])
    if not history or history[0]["summary"] != summary:
        history.insert(0, {"at": now, "summary": summary})
    if flag.exists():
        atomic_json_write(path, {"checked": now, "history": history[:60]}, mode=0o600)


def snapshot():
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
    return dict(brain=state, enabled=_paths()[0].exists(), checked=log.get("checked"),
                history=log.get("history", []), jobs=jobs, intentions=intentions,
                gateway=bool(owns_cron_tick_for() or live_gateway_ticking()),
                facts=facts, projects=[p["title"] for p in model.projects] if model else [],
                procedures=procedures, summary=_summary(jobs, intentions))


def change(action, node_id="", value=""):
    from .prospects import cancel_intention, complete_intention
    from .user_model import facts_for_scope, supersede_user_fact

    flag, _ = _paths()
    if action == "enable":
        flag.parent.mkdir(mode=0o700, exist_ok=True)
        flag.touch(mode=0o600)
    elif action == "pause":
        flag.unlink(missing_ok=True)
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
