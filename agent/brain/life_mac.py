"""Owner-enabled calendar preparation. No event names or descriptions leave Calendar."""
import re
import subprocess
import sys
import time
import uuid

from . import life_work as work

_EVENTS = """
set t to current date
set horizon to t + 2 * hours
set rows to ""
tell application "Calendar"
    repeat with cal in calendars
        set upcoming to (every event of cal whose start date > t and start date < horizon and allday event is false)
        repeat with ev in upcoming
            set firstTime to start date of ev
            set lastTime to end date of ev
            set rows to rows & ((firstTime - t) as text) & "," & ((lastTime - t) as text) & linefeed
        end repeat
    end repeat
end tell
return rows
"""

_CREATE = """
on run args
    set titleText to item 1 of args
    set delaySeconds to (item 2 of args) as integer
    set alertTime to (current date) + delaySeconds
    tell application "Reminders"
        set dest to default list
        tell dest
            if exists (first reminder whose name is titleText) then return "existing"
            set createdItem to make new reminder with properties {name:titleText, remind me date:alertTime, due date:alertTime}
            if (name of createdItem) is titleText then return "created"
        end tell
    end tell
    return "unknown"
end run
"""


def configure(text):
    match = re.fullmatch(r"(?:please )?(start|stop|enable|disable) (?:apple )?calendar (?:prep )?reminders[.!]?", text)
    if not match:
        return
    enabled = match[1] in ("start", "enable")
    with work.edit() as state:
        if enabled and sys.platform != "darwin":
            message = "Calendar reminders require a Mac."
        elif enabled and work._allowed():
            state["calendar"] = dict(id=uuid.uuid4().hex, next=0)
            message = "Checking Calendar for the next two hours. Prep alerts go to your default Reminders list."
        else:
            state.pop("calendar", None)
            message = "Calendar checks stopped. Existing reminders are unchanged."
        report(state, message)
    return {"ok": True, "wake": enabled}


def report(state, message):
    now = int(time.time())
    work.log(state, message, now)
    state["calendar_notice"] = dict(at=now, id=uuid.uuid4().hex, text=message)


def script(source, *args):
    return subprocess.run(["/usr/bin/osascript", "-e", source, *args], capture_output=True,
                          text=True, check=True, timeout=25).stdout.strip()


def prepare(now):
    if sys.platform != "darwin" or work.read().get("calendar", {}).get("next", float("inf")) > now:
        return
    with work.edit() as state:
        job = state.get("calendar")
        if not job or job["next"] > now or not work._allowed():
            return
        job["next"] = now + 120
        key = job["id"]
    failed = False
    message = ""
    try:
        started = time.time()
        rows = script(_EVENTS)
        events = sorted(tuple(map(int, row.split(","))) for row in rows.splitlines() if row)
        for index, (start, end) in enumerate(events):
            remaining = int(started + start - time.time())
            if remaining < 90 or end <= start:
                continue
            conflict = any(i != index and a < end and b > start for i, (a, b) in enumerate(events))
            stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(started + start))
            action = "Review calendar overlap" if conflict else "Prepare for event"
            title = f"PULSE · {action} · {stamp}"
            if not work._allowed() or work.read().get("calendar", {}).get("id") != key:
                return
            result = script(_CREATE, title, str(max(5, remaining - (1800 if conflict else 600))))
            if result == "created":
                message = f"Added to Reminders · {action} · {stamp}"
                break
            if result != "existing" or time.time() - started > 25:
                raise ValueError
    except (OSError, subprocess.SubprocessError, ValueError):
        failed = True
        message = "Calendar check incomplete. Check macOS Automation access for Calendar and Reminders. Retrying in 15 minutes."
    with work.edit() as state:
        job = state.get("calendar")
        if job and job["id"] == key and work._allowed():
            if failed and job.get("failed"):
                message = ""
            if not failed and not message and (job.get("failed") or "failed" not in job):
                message = "Checked Calendar. No new prep reminders needed."
            job.update(failed=failed, next=int(time.time()) + (900 if failed else 120))
            if message:
                report(state, message)
