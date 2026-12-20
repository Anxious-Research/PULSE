"""Choose the next action once per profile for home, chat, speech and notifications."""
from __future__ import annotations

import hashlib
import json


def select(state, now):
    """Return only public metadata. Private text and file paths stay in the detail response."""
    care = state.get("care") or {}
    desktop = state.get("desktop") or {}
    pending = desktop.get("pending") or {}
    request = state.get("request") or {}
    dismissed = state.get("dismissed", [])
    candidates = []

    def add(priority, kind, key, text, section="Today", stamp=0, **extra):
        identity = f"{kind}/{key}/{stamp}"
        if identity not in dismissed or kind == "approval":
            candidates.append((priority, stamp, dict(kind=kind, id=identity, sourceId=key, text=text, section=section, **extra)))

    if pending.get("expires", 0) > now and not pending.get("approved"):
        add(100, "approval", pending["id"], "An app action needs your approval.", stamp=pending["expires"]-600)
    if care.get("issue"):
        add(90, "repair", care.get("id"), "The project folder needs your attention.", "Projects")
    if desktop.get("phase") == "Blocked":
        add(85, "app", desktop.get("id"), "App access needs your attention.", "Controls")
    if request and not care and 0 <= now-request["at"] < 86400:
        add(80, "project", request["id"], "Which project should I work on?", "Projects", folder=True)
    for item in state.get("objectives", []):
        if item["status"] == "blocked":
            add(75, "blocked", item["id"], "A project task needs review.", "Projects", item.get("updated", 0))
        elif item["status"] in ("verified", "watching") and item.get("output") and item.get("verified"):
            if 0 <= now-item["verified"] < 86400:
                add(60, "verified", item["id"], "A verified result is ready.", "Projects",
                    item["verified"], result=item["id"])
    for item in state["items"]:
        if not (item["kind"] == "focus" or item.get("initiative")):
            continue
        stamp = item.get("finished", 0)
        if item["status"] == "review" and not item.get("answered") and 0 <= now-stamp < 86400:
            add(60, "message", item["id"], "I have a check-in for you.", stamp=stamp)
    for name in ("desktop_notice", "calendar_notice"):
        event = state.get(name)
        if event and 0 <= now-event["at"] < 300:
            add(60, "update", event["id"], event["text"], stamp=event["at"])
    if not candidates:
        return None, None
    _, stamp, notice = max(candidates, key=lambda row: row[:2])
    alert = None
    if state.get("alerts") and notice["kind"] in ("message", "verified", "approval"):
        alert = dict(kind=notice["kind"], id=notice["sourceId"], at=stamp)
    return notice, alert


def revision(state, status, notice, tick):
    """Stable change token for the lightweight poll. No model call or second vault read."""
    payload = json.dumps([state, status, notice, tick], sort_keys=True, separators=(",", ":"))
    return hashlib.blake2s(payload.encode(), digest_size=12).hexdigest()


def dismiss(key):
    import time
    from . import life_work as work
    with work.edit() as state:
        current, _ = select(state, time.time())
        if not current or current["id"] != key or current["kind"] == "approval":
            raise ValueError("This action has changed. Refresh activity.")
        state["dismissed"] = [key, *state.get("dismissed", [])[:63]]
        if current.get("folder"):
            state.pop("request", None)
    return {"ok": True}
