"""Life's schedule pass runs inside every admitted cron tick.

The tick must invoke ``agent.brain.life.schedule_pass`` before due-job
dispatch, once per tick, on both idle and busy ticks, and a failure in Life
must never block scheduled jobs. This pins that boundary.
"""
from __future__ import annotations

import contextlib
import logging
import pytest

import cron.scheduler as scheduler_mod
from cron import scheduler_tick


class _AdmittedRetirement:
    @contextlib.contextmanager
    def work(self):
        yield True


@pytest.fixture
def tick_env(tmp_path, monkeypatch):
    """Wire tick() to fake lock/drain/life collaborators and record events."""
    import cron.bot_chat_delivery as delivery
    from agent import estop
    from agent.brain import life
    from pulse_cli import backend_retirement

    events = []

    monkeypatch.setattr(backend_retirement, "retirement", _AdmittedRetirement())
    monkeypatch.setattr(scheduler_mod, "_should_yield_tick_to_fresh_gateway", lambda: None)
    monkeypatch.setattr(scheduler_mod, "_get_lock_paths",
                        lambda: (tmp_path / "locks", tmp_path / "locks" / "tick.lock"))
    monkeypatch.setattr(scheduler_mod, "_ensure_cron_dir", lambda _p: None)
    monkeypatch.setattr(scheduler_mod, "_acquire_tick_lock", lambda _f: "lock-fd")
    monkeypatch.setattr(scheduler_mod, "_release_tick_lock",
                        lambda fd: events.append(("unlock", fd)))
    monkeypatch.setattr(estop, "check_paused", lambda component, logger: False)
    monkeypatch.setattr(delivery, "drain", lambda: events.append(("drain",)))
    monkeypatch.setattr(delivery, "drain_in_background", lambda: events.append(("drain-bg",)))
    monkeypatch.setattr(scheduler_mod, "_maybe_reap_dead_owners",
                        lambda: events.append(("reap",)))
    monkeypatch.setattr(scheduler_mod, "_maybe_run_worktree_maintenance", lambda: None)
    monkeypatch.setattr(scheduler_mod, "_sweep_mcp_orphans",
                        lambda: events.append(("sweep-orphans",)))
    monkeypatch.setattr(scheduler_mod, "_sweep_stale_inflight_for_tick",
                        lambda jobs: events.append(("sweep-stale", len(jobs))))
    monkeypatch.setattr(scheduler_mod, "get_due_jobs",
                        lambda: events.append(("due-jobs",)) or [])
    monkeypatch.setattr(life, "schedule_pass",
                        lambda: events.append(("life",)))
    return events


def test_tick_runs_life_schedule_pass_once_on_idle_tick(tick_env):
    assert scheduler_tick.tick(verbose=False) == 0
    assert tick_env.count(("life",)) == 1
    assert tick_env.index(("life",)) < tick_env.index(("due-jobs",))
    assert ("sweep-orphans",) in tick_env
    assert tick_env[-1] == ("unlock", "lock-fd")
    # Drain and ownership reap happen before Life's pass.
    assert tick_env.index(("drain",)) < tick_env.index(("life",))
    assert tick_env.index(("reap",)) < tick_env.index(("life",))


def test_tick_logs_life_failure_and_continues(tick_env, monkeypatch, caplog):
    from agent.brain import life

    def broken():
        raise RuntimeError("life pass exploded")

    monkeypatch.setattr(life, "schedule_pass", broken)
    with caplog.at_level(logging.WARNING, logger="cron.scheduler"):
        assert scheduler_tick.tick(verbose=False) == 0

    assert any("Life review unavailable" in record.getMessage()
               for record in caplog.records if record.levelno == logging.WARNING)
    assert ("due-jobs",) in tick_env
    assert ("sweep-orphans",) in tick_env
    assert tick_env[-1] == ("unlock", "lock-fd")


def test_tick_skips_life_when_emergency_stop_engages(tick_env, monkeypatch):
    from agent import estop

    monkeypatch.setattr(estop, "check_paused", lambda component, logger: True)
    assert scheduler_tick.tick(verbose=False) == 0
    assert ("life",) not in tick_env
    assert ("due-jobs",) not in tick_env
    assert tick_env[-1] == ("unlock", "lock-fd")


def test_tick_skips_life_when_lock_is_held(tick_env, monkeypatch):
    monkeypatch.setattr(scheduler_mod, "_acquire_tick_lock", lambda _f: None)
    assert scheduler_tick.tick(verbose=False) == 0
    assert ("life",) not in tick_env
    assert tick_env == []
