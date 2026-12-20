"""Behavior tests for the Phase 1 kernel spine: profile context, errors, events,
method registry, HTTP transport, and generated TS contract parity.

Everything runs against real temp profiles and real SQLite; no source-reading.
"""
from __future__ import annotations

import contextlib
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict

from pulse_kernel.api.methods import build_registry
from pulse_kernel.api.registry import EmptyRequest, MethodRegistry, MethodSpec
from pulse_kernel.api.transports import create_pulse_api_router
from pulse_kernel.errors import ErrorCode, PulseError
from pulse_kernel.events import EventBus
from pulse_kernel.profile import ProfileContext


# ── ProfileContext ───────────────────────────────────────────────────────────


def test_profile_context_binds_pulse_home_only_inside_block(tmp_path):
    from pulse_constants import get_pulse_home

    before = get_pulse_home()
    ctx = ProfileContext.for_home(tmp_path / "profile-a", profile="work")
    assert ctx.profile == "work"
    assert ctx.db_path == tmp_path / "profile-a" / "pulse.db"
    with ctx.bind():
        assert get_pulse_home() == tmp_path / "profile-a"
    assert get_pulse_home() == before


def test_profile_context_normalizes_blank_profile_and_uses_clock(tmp_path):
    ctx = ProfileContext(tmp_path, "  ", clock=lambda: 1234.5)
    assert ctx.profile == "default"
    assert ctx.now() == 1234.5
    assert ctx.now_iso().startswith("1970-01-01T00:20:34.5")


def test_profile_context_for_current_reads_live_home(tmp_path, monkeypatch):
    monkeypatch.setenv("PULSE_HOME", str(tmp_path / "live"))
    ctx = ProfileContext.for_current()
    assert ctx.home == tmp_path / "live"


# ── Errors ───────────────────────────────────────────────────────────────────


def test_pulse_error_envelope_and_retryability():
    err = PulseError(ErrorCode.rate_limited, "slow down", hint="wait")
    env = err.to_envelope()
    assert env == {
        "error": {
            "code": "rate_limited",
            "message": "slow down",
            "retryable": True,
            "hint": "wait",
        }
    }
    denied = PulseError(ErrorCode.policy_denied, "no")
    assert denied.to_envelope()["error"]["retryable"] is False
    with pytest.raises(ValueError):
        PulseError("not_a_code", "boom")


# ── EventBus ─────────────────────────────────────────────────────────────────


def test_event_bus_replays_and_filters_from_cursor():
    now = [100.0]
    bus = EventBus(profile="work", clock=lambda: now[0])
    first = bus.publish("life.item.created", {"id": "1"})
    now[0] = 101.0
    second = bus.publish("automations.job.finished", {"id": "j1"})
    assert first.seq == 1 and second.seq == 2
    assert bus.last_seq == 2
    assert [e.seq for e in bus.history()] == [1, 2]
    assert [e.seq for e in bus.history(after_seq=1)] == [2]
    assert [e.seq for e in bus.history(event_types=["life.item.created"])] == [1]
    assert bus.history(limit=1)[0].payload == {"id": "1"}
    assert first.to_dict()["profile"] == "work"
    assert first.to_dict()["at"] == 100.0


def test_event_bus_subscribe_delivers_backlog_then_live_and_unsubscribes():
    bus = EventBus()
    bus.publish("life.item.created", {"n": 1})
    stream = bus.subscribe(after_seq=0)
    assert next(stream).payload == {"n": 1}

    received: list[int] = []

    def reader():
        received.append(next(stream).payload["n"])

    t = threading.Thread(target=reader)
    t.start()
    bus.publish("life.item.created", {"n": 2})
    t.join(timeout=5)
    assert received == [2]
    stream.close()
    bus.close()


def test_event_bus_validates_event_type_and_bounds_history():
    bus = EventBus(max_events=2)
    with pytest.raises(ValueError):
        bus.publish("no_dots", {})
    for n in range(3):
        bus.publish("life.item.created", {"n": n})
    assert [e.payload["n"] for e in bus.history()] == [1, 2]


# ── MethodRegistry ───────────────────────────────────────────────────────────


class _EchoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str


class _EchoResponse(BaseModel):
    upper: str


def test_registry_invokes_with_validation_and_canonical_errors(tmp_path):
    reg = MethodRegistry()

    @reg.method("demo.echo", summary="Echo", request_model=_EchoRequest, response_model=_EchoResponse)
    def echo(ctx: ProfileContext, req: _EchoRequest):
        return {"upper": req.text.upper(), "profile": ctx.profile}

    ctx = ProfileContext.for_home(tmp_path, "work")
    out = reg.invoke("demo.echo", {"text": "hi"}, ctx)
    assert out == {"upper": "HI"}

    with pytest.raises(PulseError) as missing:
        reg.invoke("demo.nope", {}, ctx)
    assert missing.value.code is ErrorCode.not_found

    with pytest.raises(PulseError) as bad:
        reg.invoke("demo.echo", {"text": 1}, ctx)
    assert bad.value.code is ErrorCode.invalid_request
    assert bad.value.details["errors"]

    with pytest.raises(ValueError):
        reg.register(MethodSpec("demo.echo", "dup", _EchoRequest, _EchoResponse, echo))
    with pytest.raises(ValueError):
        reg.register(MethodSpec("nodot", "bad", _EchoRequest, _EchoResponse, echo))

    described = reg.describe()
    spec = described["methods"][0]
    assert described["version"] == "v1"
    assert spec["http_path"] == "/api/v1/demo/echo"
    assert spec["request_schema"]["properties"]["text"]["type"] == "string"


def test_registry_rejects_invalid_response_shape(tmp_path):
    reg = MethodRegistry()

    @reg.method("demo.bad", summary="Bad", request_model=EmptyRequest, response_model=_EchoResponse)
    def bad(_ctx, _req):
        return {"wrong": True}

    with pytest.raises(PulseError) as exc:
        reg.invoke("demo.bad", {}, ProfileContext.for_home(tmp_path))
    assert exc.value.code is ErrorCode.internal


def test_default_registry_wraps_life_and_automations_for_profile(tmp_path):
    reg = build_registry()
    assert {"system.health", "life.snapshot", "automations.list"} <= set(reg.names())
    home = tmp_path / "home"
    home.mkdir()
    ctx = ProfileContext.for_home(home, "work")

    health = reg.invoke("system.health", {}, ctx)
    assert health["status"] == "ok" and health["profile"] == "work"
    assert health["home"] == str(home)

    snap = reg.invoke("life.snapshot", {}, ctx)
    assert snap["enabled"] is False
    assert "work" in snap

    jobs = reg.invoke("automations.list", {}, ctx)
    assert jobs == {"jobs": []}


# ── HTTP transport ───────────────────────────────────────────────────────────


def _client(bound: list[str] | None = None) -> TestClient:
    reg = build_registry()

    @contextlib.contextmanager
    def bind(profile: str | None):
        if bound is not None:
            bound.append(profile or "")
        yield

    app = FastAPI()
    app.include_router(create_pulse_api_router(reg, bind_scope=bind))
    return TestClient(app)


def test_http_transport_success_error_and_profile_binding(tmp_path, monkeypatch):
    monkeypatch.setenv("PULSE_HOME", str(tmp_path / "profile-home"))
    bound: list[str] = []
    client = _client(bound)

    ok = client.post("/api/v1/system/health", json={})
    assert ok.status_code == 200
    body = ok.json()
    assert body["ok"] is True
    assert body["result"]["home"] == str(tmp_path / "profile-home")
    assert bound == [""]

    scoped = client.post("/api/v1/system/health?profile=work", json={})
    assert scoped.status_code == 200
    assert scoped.json()["result"]["profile"] == "work"
    assert bound[-1] == "work"

    unknown = client.post("/api/v1/nope/missing", json={})
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "not_found"

    bad_json = client.post(
        "/api/v1/system/health",
        content=b"{not json",
        headers={"content-type": "application/json"},
    )
    assert bad_json.status_code == 400
    assert bad_json.json()["error"]["code"] == "invalid_request"

    not_object = client.post("/api/v1/system/health", json=["x"])
    assert not_object.status_code == 400
    assert not_object.json()["error"]["code"] == "invalid_request"

    invalid = client.post("/api/v1/life/snapshot", json={"unexpected": 1})
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "invalid_request"


def test_http_transport_maps_pulse_error_status(tmp_path):
    reg = MethodRegistry()

    @reg.method("demo.conflict", summary="c", request_model=EmptyRequest, response_model=EmptyRequest)
    def conflict(_ctx, _req):
        raise PulseError(ErrorCode.conflict, "already done")

    app = FastAPI()
    app.include_router(create_pulse_api_router(reg))
    client = TestClient(app)
    resp = client.post("/api/v1/demo/conflict", json={})
    assert resp.status_code == 409
    assert resp.json()["error"] == {
        "code": "conflict",
        "message": "already done",
        "retryable": False,
    }


def test_dashboard_router_mounts_pulse_api_v1():
    from pulse_cli.web_routers import pulse_api

    paths = {route.path for route in pulse_api.router.routes}
    assert "/api/v1/{namespace}/{method}" in paths


# ── Generated TypeScript contract parity ─────────────────────────────────────


def test_generated_ts_contract_matches_registry():
    root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "gen_api_contracts.py"), "--check"],
        capture_output=True,
        text=True,
        cwd=root,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout

    ts = (root / "apps" / "shared" / "src" / "api" / "pulse-api-v1.ts").read_text(encoding="utf-8")
    reg = build_registry()
    for name in reg.names():
        spec = reg.get(name)
        assert json.dumps(spec.name) in ts
        assert json.dumps(spec.http_path) in ts
        assert f"export interface {spec.response_model.__name__}" in ts or f"export type {spec.response_model.__name__}" in ts
