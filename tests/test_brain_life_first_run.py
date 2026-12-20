"""U7: Life first-run requires an explicit enable; opening Life never auto-starts it.

Uses a real temp PULSE_HOME so the enabled flag, work.json, and snapshot are the
actual files the desktop reads.
"""
from __future__ import annotations

import pytest

from agent.brain import life, life_workspace


@pytest.fixture
def fresh_home(tmp_path, monkeypatch):
    for module in (life, life_workspace):
        if hasattr(module, "get_pulse_home"):
            monkeypatch.setattr(module, "get_pulse_home", lambda: tmp_path)
    monkeypatch.setattr(life_workspace.work, "get_pulse_home", lambda: tmp_path)
    return tmp_path


def test_fresh_profile_stays_disabled_after_arrive_and_snapshot(fresh_home):
    snap = life.snapshot()
    assert snap["enabled"] is False
    assert snap["first_visit"] is True

    result = life.change("arrive")
    assert result["ok"] is True
    assert result["enabled"] is False

    assert not (fresh_home / "life" / "enabled").exists()
    assert not (fresh_home / "life" / "work.json").exists()

    again = life.snapshot()
    assert again["enabled"] is False
    assert again["first_visit"] is True


def test_explicit_enable_starts_life_and_arrive_does_not_restart_paused(fresh_home):
    life.change("enable")
    assert (fresh_home / "life" / "enabled").exists()
    assert life.snapshot()["enabled"] is True

    # Arriving on an enabled profile keeps it enabled and backfills proactive.
    assert life.change("arrive")["enabled"] is True
    assert (fresh_home / "life" / "work.json").exists()

    life.change("pause")
    assert not (fresh_home / "life" / "enabled").exists()
    assert life.snapshot()["enabled"] is False

    # Opening Life again never resumes a paused profile.
    assert life.change("arrive")["enabled"] is False
    assert life.snapshot()["enabled"] is False


def test_arrive_respects_emergency_stop(fresh_home, monkeypatch):
    from agent import estop

    life.change("enable")
    monkeypatch.setattr(estop, "is_engaged", lambda: True)
    assert life.change("arrive") == {"ok": True, "enabled": False}


def test_emergency_stop_action_stops_life_and_is_reported(fresh_home):
    life.change("enable")
    assert life.snapshot()["estop"] is False
    assert life.change("emergency_stop") == {"ok": True, "estop": True}
    assert life.snapshot()["estop"] is True
    assert life.snapshot()["heartbeat"]["status"] == "Stopped"
    assert life.change("clear_emergency_stop") == {"ok": True, "estop": False}
    assert life.snapshot()["estop"] is False
