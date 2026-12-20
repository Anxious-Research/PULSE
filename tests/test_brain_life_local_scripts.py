"""Characterization tests for Life's local Calendar and Notes scripts.

``life_mac`` prepares Calendar reminders through fixed osascript payloads;
``life_agenda`` builds the daily Notes plan from Calendar, Reminders and PULSE
commitments. These tests pin the fixed-script boundary, the persisted job state
and the retry/notice contract without touching the real Calendar or Notes.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import time
import types

import pytest

from agent.brain import life, life_agenda as agenda, life_mac as mac, life_work as work

FIXED = 1767254400  # 2026-01-01 08:00:00 UTC


@pytest.fixture
def life_home(tmp_path, monkeypatch):
    monkeypatch.setattr(work, "get_pulse_home", lambda: tmp_path)
    work.directory().mkdir(parents=True, exist_ok=True)
    (work.directory() / "enabled").touch()
    return tmp_path


def _clock(monkeypatch, module, initial=FIXED):
    clock = {"now": initial}
    monkeypatch.setattr(module, "time", types.SimpleNamespace(
        time=lambda: clock["now"], strftime=time.strftime, localtime=time.localtime))
    return clock


# ── Calendar reminders ─────────────────────────────────────────────────────


def test_calendar_configure_enables_and_disables(life_home, monkeypatch):
    monkeypatch.setattr(mac.sys, "platform", "darwin")

    assert mac.configure("hello") is None
    assert mac.configure("start calendar reminders") == {"ok": True, "wake": True}
    state = work.read()
    assert state["calendar"]["next"] == 0 and state["calendar"]["id"]
    assert state["calendar_notice"]["text"].startswith("Checking Calendar for the next two hours.")
    assert any("Checking Calendar" in entry["text"] for entry in state["log"])

    assert mac.configure("stop apple calendar prep reminders.") == {"ok": True, "wake": False}
    state = work.read()
    assert "calendar" not in state
    assert state["calendar_notice"]["text"] == "Calendar checks stopped. Existing reminders are unchanged."


def test_calendar_configure_requires_mac_and_active_life(life_home, monkeypatch):
    monkeypatch.setattr(mac.sys, "platform", "linux")
    assert mac.configure("enable calendar reminders") == {"ok": True, "wake": True}
    assert "calendar" not in work.read()
    assert "require a Mac" in work.read()["calendar_notice"]["text"]

    monkeypatch.setattr(mac.sys, "platform", "darwin")
    (work.directory() / "enabled").unlink()
    assert mac.configure("enable calendar reminders")["ok"] is True
    assert "calendar" not in work.read()
    assert work.read()["calendar_notice"]["text"] == "Calendar checks stopped. Existing reminders are unchanged."


def _calendar_job(monkeypatch, **extra):
    with work.edit() as state:
        state["calendar"] = dict(id="c1", next=0, **extra)
    return work.read()["calendar"]


def test_calendar_prepare_creates_prep_reminder_for_upcoming_event(life_home, monkeypatch):
    monkeypatch.setattr(mac.sys, "platform", "darwin")
    _clock(monkeypatch, mac)
    _calendar_job(monkeypatch)
    calls = []

    def fake_script(source, *args):
        calls.append((source, args))
        return "1200,2400" if len(calls) == 1 else "created"

    monkeypatch.setattr(mac, "script", fake_script)
    mac.prepare(FIXED)

    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(FIXED + 1200))
    assert calls[0] == (mac._EVENTS, ())
    assert calls[1] == (mac._CREATE, (f"PULSE · Prepare for event · {stamp}", "600"))
    state = work.read()
    assert state["calendar"]["failed"] is False
    assert state["calendar"]["next"] == FIXED + 120
    assert any(stamp in e["text"] for e in state["log"])
    assert state["calendar_notice"]["text"] == f"Added to Reminders · Prepare for event · {stamp}"


def test_calendar_prepare_flags_overlap_and_dedupes(life_home, monkeypatch):
    monkeypatch.setattr(mac.sys, "platform", "darwin")
    _clock(monkeypatch, mac)
    _calendar_job(monkeypatch)
    calls = []

    def fake_script(source, *args):
        calls.append((source, args))
        return "1200,3000\n1500,2100" if len(calls) == 1 else "created"

    monkeypatch.setattr(mac, "script", fake_script)
    mac.prepare(FIXED)

    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(FIXED + 1200))
    assert calls[1][1] == (f"PULSE · Review calendar overlap · {stamp}", "5")


@pytest.mark.parametrize("rows", ["", "30,120\n40,400", "120,400\n200,500"])
def test_calendar_prepare_skips_imminent_and_invalid_rows(life_home, monkeypatch, rows):
    monkeypatch.setattr(mac.sys, "platform", "darwin")
    _clock(monkeypatch, mac)
    _calendar_job(monkeypatch)
    calls = []

    def fake_script(source, *args):
        calls.append((source, args))
        return rows if len(calls) == 1 else "created"

    monkeypatch.setattr(mac, "script", fake_script)
    mac.prepare(FIXED)

    if rows == "120,400\n200,500":
        assert len(calls) == 2 and calls[1][1][0].startswith("PULSE · Review calendar overlap")
    else:
        assert len(calls) == 1
        state = work.read()
        assert state["calendar"]["failed"] is False
        assert state["calendar_notice"]["text"] == "Checked Calendar. No new prep reminders needed."
        assert state["calendar"]["next"] == FIXED + 120


def test_calendar_prepare_existing_reminder_reports_checked(life_home, monkeypatch):
    monkeypatch.setattr(mac.sys, "platform", "darwin")
    _clock(monkeypatch, mac)
    _calendar_job(monkeypatch)
    calls = []

    def fake_script(source, *args):
        calls.append((source, args))
        return "1200,2400" if len(calls) == 1 else "existing"

    monkeypatch.setattr(mac, "script", fake_script)
    mac.prepare(FIXED)

    state = work.read()
    assert len(calls) == 2
    assert state["calendar"]["failed"] is False
    assert state["calendar_notice"]["text"] == "Checked Calendar. No new prep reminders needed."


def test_calendar_prepare_failure_retries_and_suppresses_repeat_notice(life_home, monkeypatch):
    monkeypatch.setattr(mac.sys, "platform", "darwin")
    _clock(monkeypatch, mac)
    _calendar_job(monkeypatch)

    def failing(source, *args):
        raise subprocess.SubprocessError("not authorized")

    monkeypatch.setattr(mac, "script", failing)
    mac.prepare(FIXED)
    state = work.read()
    assert state["calendar"]["failed"] is True
    assert state["calendar"]["next"] == FIXED + 900
    assert state["calendar_notice"]["text"] == (
        "Calendar check incomplete. Check macOS Automation access for Calendar and Reminders. "
        "Retrying in 15 minutes."
    )
    first_notice = state["calendar_notice"]["id"]

    with work.edit() as s:
        s["calendar"]["next"] = 0
    clock_time = FIXED + 100
    monkeypatch.setattr(mac.time, "time", lambda: clock_time)
    mac.prepare(clock_time)
    state = work.read()
    assert state["calendar"]["failed"] is True
    assert state["calendar"]["next"] == clock_time + 900
    assert state["calendar_notice"]["id"] == first_notice


def test_calendar_prepare_gates_on_platform_window_and_enabled(life_home, monkeypatch):
    monkeypatch.setattr(mac, "script", lambda *a: pytest.fail("must not run"))
    monkeypatch.setattr(mac.sys, "platform", "linux")
    _calendar_job(monkeypatch)
    mac.prepare(FIXED)
    monkeypatch.setattr(mac.sys, "platform", "darwin")
    with work.edit() as s:
        s["calendar"]["next"] = FIXED + 1
    mac.prepare(FIXED)
    with work.edit() as s:
        s["calendar"]["next"] = 0
    (work.directory() / "enabled").unlink()
    mac.prepare(FIXED)
    assert work.read()["calendar"].get("next") == 0


# ── Daily Notes plan ───────────────────────────────────────────────────────


def test_agenda_configure_parses_time_and_defaults(life_home, monkeypatch):
    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    assert agenda.configure("nonsense") is None

    assert agenda.configure("please start my daily plan in apple notes at 9:30.") == {
        "ok": True, "wake": True}
    state = work.read()
    assert state["agenda"]["hour"] == 9 and state["agenda"]["minute"] == 30
    assert state["agenda"]["next"] == 0
    assert "Daily plan at 09:30" in state["calendar_notice"]["text"]
    assert "On My Mac" in state["calendar_notice"]["text"]

    assert agenda.configure("enable my daily plan in notes") == {"ok": True, "wake": True}
    assert work.read()["agenda"]["hour"] == 8 and work.read()["agenda"]["minute"] == 0

    assert agenda.configure("stop daily plan in notes") == {"ok": True, "wake": False}
    assert "agenda" not in work.read()
    assert work.read()["calendar_notice"]["text"] == "Daily planning stopped. Existing notes are unchanged."


def test_agenda_configure_requires_mac_and_active_life(life_home, monkeypatch):
    monkeypatch.setattr(agenda.sys, "platform", "linux")
    assert agenda.configure("start daily plan in notes") == {"ok": True, "wake": True}
    assert "agenda" not in work.read()
    assert work.read()["calendar_notice"]["text"] == "Daily plans require an active Mac worker."

    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    (work.directory() / "enabled").unlink()
    agenda.configure("start daily plan in notes")
    assert "agenda" not in work.read()


def test_agenda_plan_orders_slots_around_busy_blocks_and_dedupes():
    now = FIXED
    end = now + 6 * 3600
    data = {
        "busy": [[now + 1800, now + 3600]],  # 08:30–09:00
        "tasks": [
            [now - 600, 5, "  Fix   the   report "],
            [now + 900, 1, "Call Sam"],
            [now + 900, 5, "call sam"],
            [now + 1400, 5, "<b> & x"],
        ],
    }
    pending = [
        {"id": "i1", "text": "PULSE task", "due": now + 300},
        {"id": "i2", "text": "No due", "due": None},
        {"id": "i3", "text": "Past end", "due": end + 10},
    ]
    lines = agenda.plan(data, pending, now, end)
    slot = lambda ts: time.strftime("%H:%M", time.localtime(ts))
    due = lambda ts: time.strftime("%H:%M", time.localtime(ts))
    assert lines == [
        f"<div><b>{slot(now + 300 + 0)}</b> · Fix the report — Overdue</div>",
        f"<div><b>{slot(now + 3600 + 300)}</b> · PULSE task — Due {due(now + 300)}</div>",
        f"<div><b>{slot(now + 3600 + 300 + 1800)}</b> · Call Sam — Due {due(now + 900)}</div>",
        f"<div><b>{slot(now + 3600 + 300 + 3600)}</b> · &lt;b&gt; &amp; x — Due {due(now + 1400)}</div>",
    ]


def test_agenda_plan_unscheduled_cap_and_empty():
    now = FIXED
    # Only 10 minutes remain before midnight-ish end: no 25-minute slot fits.
    lines = agenda.plan({"busy": [], "tasks": [[now, 5, f"Task {i}"] for i in range(15)]},
                        [], now, now + 600)
    assert len(lines) == 12
    assert all(line.startswith("<div><b>Unscheduled</b> · Task ") for line in lines)
    assert agenda.plan({"busy": [], "tasks": []}, [], now, now + 600) == []


def _agenda_job(hour=9, minute=0, next_at=0):
    with work.edit() as state:
        state["agenda"] = dict(id="a1", next=next_at, hour=hour, minute=minute)
    return work.read()["agenda"]


def test_agenda_run_waits_for_scheduled_time(life_home, monkeypatch):
    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    clock = _clock(monkeypatch, agenda)
    _agenda_job(hour=9, minute=0)
    monkeypatch.setattr(agenda, "script", lambda *a: pytest.fail("must not run before schedule"))

    agenda.run(FIXED)
    today = dt.datetime.fromtimestamp(FIXED)
    scheduled = today.replace(hour=9, minute=0, second=0, microsecond=0)
    assert work.read()["agenda"]["next"] == int(scheduled.timestamp())
    assert clock["now"] == FIXED


def test_agenda_run_creates_note_from_calendar_reminders_and_intentions(life_home, monkeypatch):
    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    clock = _clock(monkeypatch, agenda, initial=FIXED + 7200)
    now = clock["now"]
    _agenda_job(hour=9, minute=0)

    script_calls = []
    monkeypatch.setattr(agenda, "script", lambda source, *args: script_calls.append((source, args)) or "absent")
    monkeypatch.setattr(life, "_source", lambda: (object(), "connected"))
    monkeypatch.setattr(life, "_open", lambda vault, at: [
        {"id": "i1", "text": "Pay bill", "due": at + 600, "state": "due"}])

    runs = []

    def fake_run(cmd, **kwargs):
        runs.append((cmd, kwargs))
        if "-l" in cmd:
            payload = {"busy": [], "tasks": [[now + 300, 5, "Send invoice"]]}
            return types.SimpleNamespace(stdout=json.dumps(payload))
        return types.SimpleNamespace(stdout="created\n")

    monkeypatch.setattr(agenda, "subprocess", types.SimpleNamespace(run=fake_run))
    agenda.run(now)

    today = dt.datetime.fromtimestamp(now)
    heading = f"PULSE · {today:%Y-%m-%d}"
    end = int(dt.datetime.combine(today.date() + dt.timedelta(days=1), dt.time()).timestamp())
    assert script_calls == [(agenda._NOTE, (heading,))]
    assert len(runs) == 2
    read_cmd, read_kwargs = runs[0]
    assert read_cmd[:4] == ["/usr/bin/osascript", "-l", "JavaScript", "-e"]
    assert read_cmd[4] == agenda._READ and read_cmd[5] == str(end)
    assert read_kwargs["text"] is True and read_kwargs["capture_output"] is True
    create_cmd, create_kwargs = runs[1]
    assert create_cmd == ["/usr/bin/osascript", "-e", agenda._NOTE, heading, "create"]
    body = create_kwargs["input"]
    assert body.startswith(f"<h1>{heading}</h1><div>Suggested 25-minute focus blocks</div>")
    assert "Send invoice" in body and "Pay bill" in body

    state = work.read()
    scheduled = today.replace(hour=9, minute=0, second=0, microsecond=0)
    assert state["agenda"]["next"] == int(scheduled.timestamp()) + 86400
    assert state["agenda"]["last"] == "Saved daily plan in Notes"
    assert state["calendar_notice"]["text"] == "Saved daily plan in Notes"


@pytest.mark.parametrize("result,expected_message,expected_next", [
    ("existing", "Today's plan already exists in Notes", None),
    ("no-local-account", "Enable On My Mac in Notes settings for local daily plans.", FIXED + 7200 + 3600),
])
def test_agenda_run_reports_existing_or_missing_local_account(
        life_home, monkeypatch, result, expected_message, expected_next):
    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    now = FIXED + 7200
    _clock(monkeypatch, agenda, initial=now)
    _agenda_job(hour=9, minute=0)
    monkeypatch.setattr(agenda, "script", lambda *a: result)
    monkeypatch.setattr(agenda, "subprocess", types.SimpleNamespace(
        run=lambda *a, **k: pytest.fail("must not read or create when Notes says " + result)))
    agenda.run(now)

    state = work.read()
    assert state["calendar_notice"]["text"] == expected_message
    today = dt.datetime.fromtimestamp(now)
    if expected_next is None:
        scheduled = today.replace(hour=9, minute=0, second=0, microsecond=0)
        assert state["agenda"]["next"] == int(scheduled.timestamp()) + 86400
    else:
        assert state["agenda"]["next"] == expected_next


def test_agenda_run_empty_plan_and_failure(life_home, monkeypatch):
    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    now = FIXED + 7200
    clock = _clock(monkeypatch, agenda, initial=now)
    _agenda_job(hour=9, minute=0)
    monkeypatch.setattr(agenda, "script", lambda *a: "absent")
    monkeypatch.setattr(life, "_source", lambda: (object(), "connected"))
    monkeypatch.setattr(life, "_open", lambda vault, at: [])
    monkeypatch.setattr(agenda, "subprocess", types.SimpleNamespace(
        run=lambda *a, **k: types.SimpleNamespace(stdout=json.dumps({"busy": [], "tasks": []}))))
    agenda.run(now)
    state = work.read()
    assert state["calendar_notice"]["text"] == "No tasks due today. Checking again in 30 minutes."
    assert state["agenda"]["next"] == now + 1800

    with work.edit() as s:
        s["agenda"]["next"] = 0
    monkeypatch.setattr(agenda, "script", lambda *a: (_ for _ in ()).throw(RuntimeError("denied")))
    agenda.run(now)
    state = work.read()
    assert state["calendar_notice"]["text"] == (
        "Daily plan unavailable. Check Calendar, Reminders and Notes access. Retrying in 15 minutes.")
    assert state["agenda"]["next"] == now + 900


def test_agenda_current_requires_enabled_matching_job(life_home):
    _agenda_job(hour=9, minute=0)
    assert agenda.current("a1") is True
    assert agenda.current("other") is False
    (work.directory() / "enabled").unlink()
    assert agenda.current("a1") is False


def test_agenda_run_gates_on_platform_window_and_enabled(life_home, monkeypatch):
    monkeypatch.setattr(agenda, "script", lambda *a: pytest.fail("must not run"))
    monkeypatch.setattr(agenda.sys, "platform", "linux")
    _agenda_job(hour=9, minute=0)
    agenda.run(FIXED + 7200)
    monkeypatch.setattr(agenda.sys, "platform", "darwin")
    with work.edit() as s:
        s["agenda"]["next"] = FIXED + 7200 + 1
    agenda.run(FIXED + 7200)
    assert work.read()["agenda"]["next"] == FIXED + 7200 + 1
