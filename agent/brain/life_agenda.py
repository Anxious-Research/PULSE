"""Daily local Notes plan. Only fixed AppleScript runs, never model-generated code."""
import datetime as dt
import html
import json
import re
import subprocess
import sys
import time
import uuid

from . import life_work as work
from .life_mac import report, script

# Never fall back to a synced Notes account. Never update a user-edited note.
_NOTE = """
on run argv
    set heading to item 1 of argv
    if (count of argv) > 1 then set contentsHTML to read (POSIX file "/dev/stdin") as «class utf8»
    tell application "Notes"
        if not (exists account "On My Mac") then return "no-local-account"
        set localAccount to account "On My Mac"
        if exists (first note of localAccount whose name is heading) then return "existing"
        if (count of argv) = 1 then return "absent"
        set savedNote to make new note at localAccount with properties {body:contentsHTML}
        if (name of savedNote) is heading then return "created"
        return "unknown"
    end tell
end run
"""

# Read only timing information and incomplete reminders due before midnight.
_READ = """
function run(argv) {
    const now = new Date(), end = new Date(Number(argv[0]) * 1000)
    const busy = [], tasks = []
    for (const cal of Application('Calendar').calendars()) {
        const events = cal.events.whose({_and: [
            {startDate: {'<': end}}, {endDate: {'>': now}}, {alldayEvent: false}
        ]})()
        for (const event of events) busy.push([+event.startDate()/1000, +event.endDate()/1000])
    }
    const reminders = Application('Reminders').reminders.whose({_and: [
        {completed: false}, {dueDate: {'<': end}}
    ]})()
    for (const r of reminders) {
        const due = r.dueDate(), name = r.name()
        if (due && name && !name.startsWith('PULSE · '))
            tasks.push([+due/1000, r.priority() || 10, name.slice(0,160)])
    }
    return JSON.stringify({busy, tasks})
}
"""


def configure(text):
    match = re.fullmatch(r"(?:please )?(start|stop|enable|disable) (?:my )?daily plan in (?:apple )?notes(?: at ([01]?\d|2[0-3]):([0-5]\d))?[.!]?", text)
    if not match:
        return None
    start = match[1] in ("start", "enable")
    with work.edit() as state:
        if not start:
            state.pop("agenda", None)
            message = "Daily planning stopped. Existing notes are unchanged."
        elif sys.platform != "darwin" or not work._allowed():
            message = "Daily plans require an active Mac worker."
        else:
            hour, minute = int(match[2] or 8), int(match[3] or 0)
            state["agenda"] = dict(id=uuid.uuid4().hex, next=0, hour=hour, minute=minute)
            message = (f"Daily plan at {hour:02}:{minute:02} from Calendar, due Reminders and PULSE commitments. "
                       "Saved in Notes under On My Mac.")
        report(state, message)
    return {"ok": True, "wake": start}


def plan(data, pending, now, end):
    tasks = list(data["tasks"])
    tasks.extend([i["due"], 5, i["text"][:160]] for i in pending if i["due"] and i["due"] < end)
    cursor = (int(now) // 300 + 1) * 300
    busy = sorted(data["busy"])
    lines, seen = [], set()
    for due, _, text in sorted(tasks):
        name = " ".join(text.split())
        if not name or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        for start, finish in busy:
            if cursor + 1500 <= start:
                break
            if finish > cursor:
                cursor = int(finish + 300)
        slot = "Unscheduled"
        if cursor + 1500 <= end:
            slot = time.strftime("%H:%M", time.localtime(cursor))
            cursor += 1800
        label = "Overdue" if due < now else "Due " + time.strftime("%H:%M", time.localtime(due))
        lines.append(f"<div><b>{slot}</b> · {html.escape(name)} — {label}</div>")
        if len(lines) == 12:
            break
    return lines


def current(key):
    return work._allowed() and work.read().get("agenda", {}).get("id") == key


def run(now):
    if sys.platform != "darwin" or work.read().get("agenda", {}).get("next", float("inf")) > now:
        return
    today = dt.datetime.fromtimestamp(now)
    with work.edit() as state:
        job = state.get("agenda")
        if not job or job["next"] > now or not work._allowed():
            return
        scheduled = today.replace(hour=job["hour"], minute=job["minute"], second=0, microsecond=0)
        if today < scheduled:
            job["next"] = int(scheduled.timestamp())
            return
        key = job["id"]
        job["next"] = now + 180
    heading = f"PULSE · {today:%Y-%m-%d}"
    end = int(dt.datetime.combine(today.date()+dt.timedelta(days=1), dt.time()).timestamp())
    retry = 0
    try:
        result = script(_NOTE, heading)
        if result == "absent" and current(key):
            from .life import _open, _source
            vault, _ = _source()
            raw = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", _READ, str(end)],
                                 text=True, capture_output=True, check=True, timeout=30)
            lines = plan(json.loads(raw.stdout), _open(vault, now), time.time(), end)
            if not current(key) or time.time() >= end:
                return
            if lines:
                body = f"<h1>{heading}</h1><div>Suggested 25-minute focus blocks</div>" + "".join(lines)
                result = subprocess.run(
                    ["/usr/bin/osascript", "-e", _NOTE, heading, "create"], input=body,
                    text=True, capture_output=True, check=True, timeout=25,
                ).stdout.strip()
            else:
                result = "empty"
        if result == "empty":
            message, retry = "No tasks due today. Checking again in 30 minutes.", 1800
        elif result == "no-local-account":
            message, retry = "Enable On My Mac in Notes settings for local daily plans.", 3600
        elif result in ("existing", "created"):
            message = ("Saved daily plan in Notes" if result == "created" else "Today's plan already exists in Notes")
        else:
            raise ValueError
    except Exception:
        message, retry = "Daily plan unavailable. Check Calendar, Reminders and Notes access. Retrying in 15 minutes.", 900
    with work.edit() as state:
        job = state.get("agenda")
        if job and job["id"] == key and work._allowed():
            job["next"] = int(time.time()+retry if retry else (scheduled+dt.timedelta(days=1)).timestamp())
            if message != job.get("last") or not retry:
                report(state, message)
            job["last"] = message
