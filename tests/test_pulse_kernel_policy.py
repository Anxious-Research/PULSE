"""Behavior tests for the kernel Policy & Consent service (real SQLite)."""
from __future__ import annotations

import threading

import pytest

from pulse_kernel.errors import ErrorCode, PulseError
from pulse_kernel.policy import ActionClass, Intent, PolicyEngine


def _intent(feature="life", action=ActionClass.local_write, target="/projects/atlas", **kw):
    return Intent(profile="work", feature=feature, action_class=action, target=target, **kw)


def test_grant_authorize_consumes_scope_and_audits(tmp_path):
    clock = [1000.0]
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: clock[0])
    grant = engine.grant(
        "work", "life", ActionClass.local_write, scope=("/projects/atlas",),
        max_uses=2, created_from="test", now=1000.0,
    )
    assert grant.single_use is False

    inside = engine.authorize(_intent(target="/projects/atlas/docs/a.md"), now=1000.0)
    assert inside.decision == "allow" and inside.grant_id == grant.id
    second = engine.authorize(_intent(target="/projects/atlas"), now=1000.0)
    assert second.decision == "allow"

    # max_uses exhausted → needs approval instead of allow
    third = engine.authorize(_intent(target="/projects/atlas/x"), now=1000.0)
    assert third.decision == "approval_required"
    assert third.request is not None and third.request.state == "pending"
    assert third.request.expires_at == 1000.0 + engine.approval_ttl

    # outside declared scope → approval, never allow
    other = engine.authorize(_intent(feature="notes", target="/etc/passwd"), now=1000.0)
    assert other.decision == "approval_required"
    assert other.code is ErrorCode.permission_required

    # another profile is isolated
    assert engine.authorize(Intent("personal", "life", ActionClass.local_write, "/projects/atlas"), now=1000.0).decision == "approval_required"

    kinds = [e["kind"] for e in engine.audit_events("work")]
    assert kinds.count("policy.grant.created") == 1
    assert kinds.count("policy.allowed") == 2
    assert kinds.count("policy.approval.created") == 2
    assert sum(1 for e in engine.audit_events() if e["kind"] == "policy.approval.created") == 3


def test_single_use_grant_has_exactly_one_winner(tmp_path):
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: 50.0)
    grant = engine.grant("work", "life", "local_write", single_use=True, now=50.0)
    assert grant.max_uses == 1
    assert engine.consume(grant.id, profile="work", now=50.0) is True
    assert engine.consume(grant.id, profile="work", now=50.0) is False
    assert engine.consume(grant.id, profile="personal", now=50.0) is False
    assert engine.get_grant(grant.id).uses == 1

    # race: many threads, one winner
    race = engine.grant("work", "life", "external_send", single_use=True, now=50.0)
    results: list[bool] = []
    lock = threading.Lock()

    def worker():
        ok = engine.consume(race.id, profile="work", now=50.0)
        with lock:
            results.append(ok)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert results.count(True) == 1


def test_approval_decision_creates_single_use_grant_and_handles_expiry(tmp_path):
    clock = [500.0]
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: clock[0], approval_ttl=600.0)
    pending = engine.authorize(_intent(target="/projects/atlas"), now=500.0).request
    assert pending is not None

    # approval expires at 1100; after that deciding fails and marks expired
    clock[0] = 1100.0
    with pytest.raises(PulseError) as expired:
        engine.decide(pending.id, True, now=1100.0)
    assert expired.value.code is ErrorCode.expired
    assert engine.get_approval(pending.id).state == "expired"

    clock[0] = 2000.0
    fresh = engine.authorize(_intent(target="/projects/atlas"), now=2000.0).request
    allowed = engine.decide(fresh.id, True, by="tester", now=2000.0)
    assert allowed.state == "allowed" and allowed.grant_id
    grant = engine.get_grant(allowed.grant_id)
    assert grant.single_use is True and grant.scope == ("/projects/atlas",)
    assert grant.expires_at == 2600.0

    # decided request cannot be decided again
    with pytest.raises(PulseError) as conflict:
        engine.decide(fresh.id, False, now=2001.0)
    assert conflict.value.code is ErrorCode.conflict
    with pytest.raises(PulseError) as missing:
        engine.decide("nope", True, now=2001.0)
    assert missing.value.code is ErrorCode.not_found

    denied_req = engine.authorize(_intent(feature="messages", target="chat"), now=2000.0).request
    denied = engine.decide(denied_req.id, False, now=2000.0)
    assert denied.state == "denied" and denied.grant_id is None


def test_expire_sweeps_only_pending_past_deadline(tmp_path):
    clock = [10.0]
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: clock[0], approval_ttl=60.0)
    old = engine.authorize(_intent(target="/a"), now=10.0).request
    clock[0] = 50.0
    keep = engine.authorize(_intent(target="/b"), now=50.0).request
    clock[0] = 100.0
    expired = engine.expire(now=100.0)
    assert [e.id for e in expired] == [old.id]
    assert engine.get_approval(keep.id).state == "pending"
    assert engine.list_approvals("work", state="expired")[0].id == old.id


def test_revoke_blocks_future_authorization(tmp_path):
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: 10.0)
    grant = engine.grant("work", "life", "local_read", scope=("/a",), now=10.0)
    assert engine.revoke(grant.id, now=11.0) is True
    assert engine.revoke("missing", now=11.0) is False
    decision = engine.authorize(_intent(action=ActionClass.local_read, target="/a"), now=12.0)
    assert decision.decision == "approval_required"
    assert engine.consume(grant.id, profile="work", now=12.0) is False


def test_expired_grant_is_skipped(tmp_path):
    clock = [10.0]
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: clock[0])
    engine.grant("work", "life", "local_write", scope=("/a",), expires_at=20.0, now=10.0)
    assert engine.authorize(_intent(target="/a"), now=19.0).decision == "allow"
    assert engine.authorize(_intent(target="/a"), now=20.0).decision == "approval_required"


def test_emergency_stop_denies_everything_until_cleared(tmp_path):
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: 10.0)
    engine.grant("work", "life", "local_write", scope=("/a",), now=10.0)
    engine.stop_all(by="user", now=10.0)
    assert engine.is_stopped() is True
    denied = engine.authorize(_intent(target="/a"), now=10.0)
    assert denied.decision == "denied"
    assert denied.code is ErrorCode.policy_denied
    assert denied.reason == "emergency_stop"
    assert any(e["kind"] == "policy.denied" for e in engine.audit_events())
    engine.clear_stop(by="user", now=11.0)
    assert engine.is_stopped() is False
    assert engine.authorize(_intent(target="/a"), now=11.0).decision == "allow"


def test_usage_ledger_and_rolling_budget(tmp_path):
    clock = [100.0]
    engine = PolicyEngine(tmp_path / "pulse.db", clock=lambda: clock[0])
    engine.set_budget("work", "life", max_calls=2, max_cost=1.0)
    assert engine.get_budget("work", "life").max_calls == 2

    engine.record_usage("work", "life", route="gateway:fast", tokens_in=10, tokens_out=5, cost=0.25, latency_ms=12.0, now=100.0)
    engine.record_usage("work", "life", route="gateway:fast", cost=0.25, now=110.0)
    assert engine.usage_today("work", "life", now=120.0) == {"calls": 2.0, "cost": 0.5}
    with pytest.raises(PulseError) as limited:
        engine.reserve_usage("work", "life", now=120.0)
    assert limited.value.code is ErrorCode.rate_limited
    assert "2 of 2 calls" in limited.value.message

    # next day window rolls over
    engine.reserve_usage("work", "life", now=100.0 + 86_400.0 + 1)
    entries = engine.list_usage("work", feature="life", limit=10)
    assert len(entries) == 2 and entries[0].to_dict()["outcome"] == "ok"

    # cost budget trips before call budget
    engine.set_budget("work", "life", max_calls=10, max_cost=1.0)
    engine.record_usage("work", "life", cost=0.9, now=200_000.0)
    with pytest.raises(PulseError) as cost_limited:
        engine.reserve_usage("work", "life", cost=0.2, now=200_001.0)
    assert "$0.90 of $1.00" in cost_limited.value.message
    assert any(e["kind"] == "policy.budget.denied" for e in engine.audit_events("work"))

    # clearing the budget removes enforcement
    assert engine.set_budget("work", "life").max_calls is None
    assert engine.get_budget("work", "life") is None
    engine.reserve_usage("work", "life", cost=99.0, now=200_002.0)


def test_grant_validation_and_unknown_feature_budget(tmp_path):
    engine = PolicyEngine(tmp_path / "pulse.db")
    with pytest.raises(PulseError) as bad:
        engine.grant("work", "life", "local_write", max_uses=0)
    assert bad.value.code is ErrorCode.invalid_request
    assert engine.get_budget("work", "unset") is None
    assert engine.reserve_usage("work", "unset") == {"calls": 0.0, "cost": 0.0}
