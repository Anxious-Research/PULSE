"""Single-use desktop actions bound to an observed window and owner decision."""
import time
import uuid

from . import life_work as work

EDIT = ("click", "double_click", "right_click", "type", "set_value", "key", "drag")
KEYS = {"tab", "return", "escape", "space", "left", "right", "down", "up", "cmd+s", "cmd+f", "cmd+z"}


def propose(choice, rows, fingerprint, window):
    action = choice["action"]
    if action not in EDIT:
        raise ValueError("Unsupported action")
    args = dict(action=action)
    target = ""
    if action not in ("key", "type"):
        index = choice["evidence"]
        if type(index) is not int or not 0 <= index < len(rows):
            raise ValueError("Invalid element")
        row = rows[index]
        target = f'{row["role"]} #{row["index"]} {row["label"]!r}'
        if action == "drag":
            end = choice["destination"]
            if type(end) is not int or not 0 <= end < len(rows) or end == index:
                raise ValueError("Invalid destination")
            dest = rows[end]
            args.update(from_element=row["index"], to_element=dest["index"])
            target += f' → {dest["role"]} #{dest["index"]} {dest["label"]!r}'
        else:
            args["element"] = row["index"]
    if action in ("type", "set_value", "key"):
        value = choice["value"]
        if not isinstance(value, str) or not value.isprintable() or not 1 <= len(value) <= 500:
            raise ValueError("Invalid value")
        if action == "key" and value not in KEYS:
            raise ValueError("Unsupported key")
        args[{"key": "keys", "type": "text", "set_value": "value"}[action]] = value
        target += f" {value!r}"
    now = int(time.time())
    return dict(id=uuid.uuid4().hex, expires=now+600, before=fingerprint, args=args,
                description=f"{window!r} · {action} {target}", approved=False)


def review(key, decision):
    with work.edit() as state:
        job = state.get("desktop", {})
        pending = job.get("pending") or {}
        if (not work._allowed() or pending.get("id") != key or pending.get("approved")
                or pending.get("expires", 0) <= time.time() or decision not in ("allow", "skip")):
            raise ValueError("This request is no longer active")
        if decision == "allow":
            pending["approved"] = True
            job.update(next=0, phase="Queued")
        else:
            job.pop("pending")
            job.update(next=0, phase="Watching", seen=pending["before"], reconsider=int(time.time()) + 1800)
        work.log(state, "Desktop action " + ("approved once" if decision == "allow" else "skipped"), int(time.time()))
    return {"ok": True, "wake": True}


def consume(job, fingerprint):
    # Consume before dispatch. A crash or lost response must never replay input.
    with work.edit() as state:
        live = state.get("desktop", {})
        request = live.get("pending") or {}
        if (live.get("lease") != job["lease"] or not work._allowed()
                or request.get("id") != job["pending"]["id"] or not request.get("approved")
                or request["before"] != fingerprint or request["expires"] <= time.time()):
            raise ValueError("Expired action")
        live.pop("pending")
        live.update(seen=fingerprint, phase="Acting", reconsider=int(time.time()) + 1800)
        return request["args"]
