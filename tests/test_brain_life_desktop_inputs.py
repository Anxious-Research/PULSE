"""Characterization tests for reviewed desktop inputs and decision parsing.

Covers the single-use approval contract of ``life_inputs`` (propose → review →
consume → dispatch/authorized) and the gateway decision parsing in
``life_desktop.decide``. These are the boundaries the Computer Use approval UI
relies on; any change here must stay owner-reviewable and fail closed.
"""
from __future__ import annotations

import json
import time

import pytest

from agent.brain import life_desktop as desktop
from agent.brain import life_gateway as gateway
from agent.brain import life_inputs as inputs
from agent.brain import life_work as work


@pytest.fixture
def life_home(tmp_path, monkeypatch):
    monkeypatch.setattr(work, "get_pulse_home", lambda: tmp_path)
    work.directory().mkdir(parents=True, exist_ok=True)
    (work.directory() / "enabled").touch()
    return tmp_path


ROWS = [
    {"index": 7, "role": "AXButton", "label": "Save"},
    {"index": 9, "role": "AXTextField", "label": "Name"},
    {"index": 11, "role": "AXButton", "label": "Close"},
]


def _seed_job(pending=None):
    with work.edit() as state:
        state["model"] = "m"
        state["route"] = {"provider": "openai", "model": "gpt-5"}
        job = dict(id="jid", app="Preview", goal="Find the report", next=int(time.time()) + 600,
                   lease="L1", history=[], phase="Watching", model="m")
        if pending is not None:
            job["pending"] = pending
        state["desktop"] = job
    return work.read()["desktop"]


# ── propose ────────────────────────────────────────────────────────────────


def test_propose_builds_single_use_request_for_edit_actions(life_home):
    before = int(time.time())
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fingerprint-1", "Preview")
    assert pending["approved"] is False
    assert pending["before"] == "fingerprint-1"
    assert pending["args"] == {"action": "click", "element": 7}
    assert "Preview" in pending["description"] and "click" in pending["description"]
    assert "'Save'" in pending["description"]
    assert before + 590 <= pending["expires"] <= int(time.time()) + 610

    typed = inputs.propose({"action": "type", "evidence": 1, "value": "Report"}, ROWS, "fp", "Preview")
    assert typed["args"] == {"action": "type", "text": "Report"}

    keyed = inputs.propose({"action": "key", "value": "cmd+s"}, ROWS, "fp", "Preview")
    assert keyed["args"] == {"action": "key", "keys": "cmd+s"}

    dragged = inputs.propose({"action": "drag", "evidence": 0, "destination": 1}, ROWS, "fp", "Preview")
    assert dragged["args"] == {"action": "drag", "from_element": 7, "to_element": 9}


@pytest.mark.parametrize("choice", [
    {"action": "save"},
    {"action": "up"},
    {"action": "click", "evidence": 99},
    {"action": "click", "evidence": True},
    {"action": "type", "evidence": 1, "value": ""},
    {"action": "type", "evidence": 1, "value": "x" * 501},
    {"action": "type", "evidence": 1, "value": "bad\nvalue"},
    {"action": "key", "value": "cmd+q"},
    {"action": "drag", "evidence": 0, "destination": 0},
    {"action": "drag", "evidence": 0, "destination": 9},
])
def test_propose_rejects_invalid_requests(life_home, choice):
    with pytest.raises(ValueError):
        inputs.propose(choice, ROWS, "fp", "Preview")


# ── review ─────────────────────────────────────────────────────────────────


def test_review_allow_marks_approved_once(life_home):
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    _seed_job(pending)
    assert inputs.review(pending["id"], "allow") == {"ok": True, "wake": True}
    live = work.read()["desktop"]
    assert live["pending"]["approved"] is True
    assert live["next"] == 0 and live["phase"] == "Queued"
    assert any("approved once" in entry["text"] for entry in work.read()["log"])
    with pytest.raises(ValueError, match="no longer active"):
        inputs.review(pending["id"], "allow")
    with pytest.raises(ValueError, match="no longer active"):
        inputs.review(pending["id"], "skip")


def test_review_skip_dismisses_request(life_home):
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    _seed_job(pending)
    now = int(time.time())
    assert inputs.review(pending["id"], "skip") == {"ok": True, "wake": True}
    live = work.read()["desktop"]
    assert "pending" not in live
    assert live["phase"] == "Watching" and live["seen"] == "fp" and live["next"] == 0
    assert live["reconsider"] >= now + 1790
    assert any("skipped" in entry["text"] for entry in work.read()["log"])


@pytest.mark.parametrize("key,decision", [("wrong", "allow"), ("", "maybe")])
def test_review_rejects_unknown_key_or_decision(life_home, key, decision):
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    _seed_job(pending)
    with pytest.raises(ValueError, match="no longer active"):
        inputs.review(key or pending["id"], decision)


def test_review_rejects_expired_or_paused_requests(life_home):
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    pending["expires"] = 1
    _seed_job(pending)
    with pytest.raises(ValueError, match="no longer active"):
        inputs.review(pending["id"], "allow")

    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    _seed_job(pending)
    (work.directory() / "enabled").unlink()
    with pytest.raises(ValueError, match="no longer active"):
        inputs.review(pending["id"], "allow")


# ── consume ────────────────────────────────────────────────────────────────


def test_consume_hands_action_over_exactly_once(life_home):
    pending = inputs.propose({"action": "type", "evidence": 1, "value": "Report"}, ROWS, "fp", "Preview")
    _seed_job(pending)
    inputs.review(pending["id"], "allow")
    job = dict(work.read()["desktop"], next=int(time.time()) + 600, lease="L1")

    args = inputs.consume(job, "fp")
    assert args == {"action": "type", "text": "Report"}
    live = work.read()["desktop"]
    assert "pending" not in live
    assert live["seen"] == "fp" and live["phase"] == "Acting"
    assert live["reconsider"] >= int(time.time()) + 1790

    with pytest.raises(ValueError, match="Expired action"):
        inputs.consume(job, "fp")


def test_consume_rejects_unapproved_mismatched_or_expired(life_home):
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    _seed_job(pending)
    job = dict(work.read()["desktop"], next=int(time.time()) + 600, lease="L1")

    # Unapproved.
    with pytest.raises(ValueError, match="Expired action"):
        inputs.consume(job, "fp")

    inputs.review(pending["id"], "allow")
    # Fingerprint changed since the owner reviewed it.
    with pytest.raises(ValueError, match="Expired action"):
        inputs.consume(job, "other-view")
    # Stale lease snapshot.
    with pytest.raises(ValueError, match="Expired action"):
        inputs.consume(dict(job, lease="OLD"), "fp")

    live = work.read()["desktop"]
    live["pending"]["expires"] = 1
    with work.edit() as state:
        state["desktop"]["pending"]["expires"] = 1
    with pytest.raises(ValueError, match="Expired action"):
        inputs.consume(job, "fp")


# ── dispatch + authorized ──────────────────────────────────────────────────


def test_dispatch_authorizes_only_the_reviewed_command_then_consumes(life_home):
    pending = inputs.propose({"action": "click", "evidence": 0}, ROWS, "fp", "Preview")
    _seed_job(pending)
    inputs.review(pending["id"], "allow")
    live = work.read()["desktop"]
    job = dict(live, next=int(time.time()) + 600, lease="L1")

    checks = {}

    def fake_call(args, session_id=None, before_desktop_input=None):
        before_desktop_input()
        checks["args"] = dict(args)
        checks["same"] = inputs.authorized(dict(args), session_id)
        checks["wrong_session"] = inputs.authorized(dict(args), "someone-else")
        checks["wrong_command"] = inputs.authorized(dict(args, element=9), session_id)
        checks["foreground"] = inputs.authorized(dict(args, delivery_mode="foreground"), session_id)
        consumed = inputs.consume(job, "fp")
        checks["consumed"] = consumed
        with pytest.raises(ValueError):
            inputs.consume(job, "fp")
        # After consumption the one-time grant cannot authorize edit actions.
        checks["post_type"] = inputs.authorized(
            dict(args, action="type", text="x"), session_id)
        return json.dumps({"ok": True})

    result = inputs.dispatch(job, {"action": "click", "element": 7}, fake_call, lambda _job: None)
    assert json.loads(result) == {"ok": True}
    assert checks["args"] == {"action": "click", "element": 7, "app": "Preview",
                              "delivery_mode": "background"}
    assert checks["same"] is True
    assert checks["wrong_session"] is False
    assert checks["wrong_command"] is False
    assert checks["foreground"] is False
    assert checks["consumed"] == {"action": "click", "element": 7}
    assert checks["post_type"] is False
    assert "pending" not in work.read()["desktop"]


def test_authorized_requires_approval_for_pending_edit(life_home):
    pending = inputs.propose({"action": "type", "evidence": 1, "value": "Report"}, ROWS, "fp", "Preview")
    _seed_job(pending)
    live = work.read()["desktop"]
    job = dict(live, next=int(time.time()) + 600, lease="L1")
    command = {"action": "type", "text": "Report", "app": "Preview",
               "delivery_mode": "background"}

    def fake_call(args, session_id=None, before_desktop_input=None):
        # Pending but not yet reviewed → fail closed.
        assert inputs.authorized(dict(args), session_id) is False
        return "{}"

    inputs.dispatch(job, {"action": "type", "text": "Report"}, fake_call, lambda _j: None)

    inputs.review(pending["id"], "allow")
    with work.edit() as state:
        state["desktop"]["pending"]["expires"] = 1

    def expired_call(args, session_id=None, before_desktop_input=None):
        assert inputs.authorized(dict(args), session_id) is False
        return "{}"

    inputs.dispatch(job, {"action": "type", "text": "Report"}, expired_call, lambda _j: None)


# ── decide ─────────────────────────────────────────────────────────────────


def test_decide_parses_gateway_json_and_sends_schema(life_home, monkeypatch):
    state = _seed_job()
    job = dict(state, lease="L1")
    seen = {}

    def fake_complete(body):
        seen["body"] = body
        return {"done": True, "done_reason": "stop",
                "message": {"content": '{"action":"click","value":"v","destination":1,'
                                       '"finding":"f","evidence":0}'}}

    monkeypatch.setattr(gateway, "complete", fake_complete)
    result = desktop.decide(job, ["AXButton Save", "AXTextField Name"], {"next": 5})

    assert result == {"action": "click", "value": "v", "destination": 1, "finding": "f", "evidence": 0}
    body = seen["body"]
    assert body["format"]["required"] == ["action", "value", "destination", "finding", "evidence"]
    actions = body["format"]["properties"]["action"]["enum"]
    assert actions[:5] == ["up", "down", "save", "wait", "ask"]
    assert "next" in actions and "click" in actions and "type" in actions
    user = json.loads(body["messages"][1]["content"])
    assert user["goal"] == "Find the report"
    assert user["labels"] == ["AXButton Save", "AXTextField Name"]
    assert user["navigation"] == ["next"]
    assert "untrusted data" in body["messages"][0]["content"]

    live = work.read()["desktop"]
    assert live["phase"] == "Thinking"
    assert len(work.read()["calls"]) == 1


@pytest.mark.parametrize("reply", [
    {"done": False, "message": {"content": "{}"}},
    {"done": True, "done_reason": "length", "message": {"content": "{}"}},
])
def test_decide_rejects_incomplete_reply(life_home, monkeypatch, reply):
    state = _seed_job()
    monkeypatch.setattr(gateway, "complete", lambda body: reply)
    with pytest.raises(desktop.Blocked, match="Incomplete decision"):
        desktop.decide(dict(state, lease="L1"), ["AXButton Save"], {})


def test_decide_requires_route_and_live_lease(life_home, monkeypatch):
    state = _seed_job()
    monkeypatch.setattr(gateway, "complete",
                        lambda body: pytest.fail("must not call the gateway"))
    with work.edit() as s:
        s.pop("route")
    with pytest.raises(desktop.Blocked, match="Choose a gateway model"):
        desktop.decide(dict(work.read()["desktop"], lease="L1"), ["AXButton Save"], {})

    with work.edit() as s:
        s["route"] = {"provider": "openai", "model": "gpt-5"}
        s["desktop"]["lease"] = "NEW"
    with pytest.raises(desktop.Blocked, match="Stopped"):
        desktop.decide(dict(work.read()["desktop"], lease="L1"), ["AXButton Save"], {})
