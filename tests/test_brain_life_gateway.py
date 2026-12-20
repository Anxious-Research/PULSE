"""Characterization tests for Life's profile-scoped gateway routing.

These pin the invariants of ``agent/brain/life_gateway.py`` as shipped with
the gateway-model rollout: selection is explicit or inherited from the
gateway config, credentials are never persisted, and completion refuses
unroutable routes instead of silently falling back.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from agent.brain import life_gateway as gateway
from agent.brain import life_work as work


@pytest.fixture
def life_home(tmp_path, monkeypatch):
    home = tmp_path
    for module in (work, gateway):
        monkeypatch.setattr(module, "get_pulse_home", lambda: home, raising=False)
    monkeypatch.setattr(work, "get_pulse_home", lambda: home)
    work.directory().mkdir(parents=True, exist_ok=True)
    (work.directory() / "enabled").touch()
    return home


def _jobs_state(monkeypatch):
    with work.edit() as state:
        state["desktop"] = dict(id="d1", app="Finder", next=99, model="old",
                                lease="l1", pending={"id": "p"}, cooldown=3000)
        state["focus"] = dict(id="f1", next=99, model="old", seen="view",
                              pending={"id": "q"}, lease="l2", cooldown=3000)
        state["items"] = [
            dict(id="a", status="queued", model="old"),
            dict(id="b", status="blocked", model="old", reason="Check gateway",
                 expires=int(__import__("time").time()) + 100, attempts=3, retry_at=99),
            dict(id="c", status="blocked", model="old", reason="Paused",
                 expires=int(__import__("time").time()) + 100, attempts=3, retry_at=99),
        ]


def test_select_writes_route_and_rearms_jobs(life_home, monkeypatch):
    _jobs_state(monkeypatch)
    assert gateway.select(" openai ", " gpt-5 ") == {"ok": True, "wake": True}

    state = work.read()
    assert state["route"] == {"provider": "openai", "model": "gpt-5"}
    assert state["model"] == "gpt-5"
    for name in ("desktop", "focus"):
        job = state[name]
        assert job["model"] == "gpt-5"
        assert job["next"] == 0 and job["seen"] == "" and job["cooldown"] == 0
        assert "pending" not in job and "lease" not in job
    queued, retryable, paused = state["items"]
    assert queued["model"] == "gpt-5"
    assert retryable["model"] == "gpt-5" and retryable["status"] == "queued"
    assert retryable["attempts"] == 0 and retryable["retry_at"] == 0
    assert paused["status"] == "blocked" and paused["model"] == "old"
    assert any("Life uses openai · gpt-5" in entry.get("text", "")
               for entry in state["log"])


def test_select_inherits_gateway_config_when_arguments_blank(life_home, monkeypatch):
    from pulse_cli import runtime_provider

    calls = []

    def fake_config():
        calls.append(True)
        return {"provider": "anthropic", "default": "claude-sonnet"}

    monkeypatch.setattr(runtime_provider, "_get_model_config", fake_config)
    gateway.select("", "")
    assert calls == [True]
    assert work.read()["route"] == {"provider": "anthropic", "model": "claude-sonnet"}


def test_select_prefers_explicit_values_without_reading_config(life_home, monkeypatch):
    from pulse_cli import runtime_provider

    monkeypatch.setattr(runtime_provider, "_get_model_config",
                        lambda: pytest.fail("explicit selection must not read gateway config"))
    gateway.select("custom", "model-x")
    assert work.read()["route"] == {"provider": "custom", "model": "model-x"}


def test_select_disconnect_clears_route_and_desktop(life_home):
    gateway.select("openai", "gpt-5")
    with work.edit() as state:
        state["desktop"] = dict(id="d1")
    assert gateway.select("", "__disconnect__") == {"ok": True}
    state = work.read()
    assert "route" not in state and "desktop" not in state
    assert state["model"] == "Gateway"


@pytest.mark.parametrize("provider,model", [
    ("openai", ""),
    ("openai", "has space://"),
    ("openai", "line\nbreak"),
    ("openai", "x" * 257),
])
def test_select_rejects_unusable_configuration(life_home, monkeypatch, provider, model):
    from pulse_cli import runtime_provider

    monkeypatch.setattr(runtime_provider, "_get_model_config",
                        lambda: {"provider": "", "default": ""})
    if model == "":
        with pytest.raises(ValueError, match="Select a chat model"):
            gateway.select(provider, model)
    else:
        with pytest.raises(ValueError, match="Select a chat model"):
            gateway.select(provider, model)


def _complete_env(monkeypatch, *, runtime=None, client=None):
    from agent import auxiliary_client
    from pulse_cli import runtime_provider

    seen = {}

    def fake_runtime(requested, target_model):
        seen["runtime_args"] = (requested, target_model)
        return dict(runtime or {"provider": "openai", "base_url": "https://x", "api_key": "k"})

    def fake_client(provider, model=None, **kwargs):
        seen["client_args"] = (provider, model, kwargs)
        return client, model

    monkeypatch.setattr(runtime_provider, "resolve_runtime_provider", fake_runtime)
    monkeypatch.setattr(auxiliary_client, "resolve_provider_client", fake_client)
    return seen


class _FakeCompletions:
    def __init__(self, content, finish_reason="stop", on_call=None):
        self.content = content
        self.finish_reason = finish_reason
        self.on_call = on_call
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.on_call:
            self.on_call()
        choice = SimpleNamespace(
            message=SimpleNamespace(content=self.content),
            finish_reason=self.finish_reason,
        )
        return SimpleNamespace(choices=[choice])


class _FakeClient:
    def __init__(self, completions):
        self.chat = SimpleNamespace(completions=completions)


def test_complete_requires_route_and_active_life(life_home, monkeypatch):
    with pytest.raises(ValueError, match="Select a gateway model"):
        gateway.complete({"messages": [{"role": "system", "content": "x"}], "format": {}})

    gateway.select("openai", "gpt-5")
    (work.directory() / "enabled").unlink()
    with pytest.raises(ValueError, match="Select a gateway model"):
        gateway.complete({"messages": [{"role": "system", "content": "x"}], "format": {}})


def test_complete_refuses_auto_provider(life_home, monkeypatch):
    gateway.select("auto", "some-model")
    seen = _complete_env(monkeypatch, runtime={"provider": "auto"}, client=object())
    with pytest.raises(ValueError, match="Choose a provider"):
        gateway.complete({"messages": [{"role": "system", "content": "x"}], "format": {}})
    assert seen["runtime_args"] == ("auto", "some-model")


def test_complete_rejects_missing_client(life_home, monkeypatch):
    gateway.select("openai", "gpt-5")
    _complete_env(monkeypatch, client=None)
    with pytest.raises(ValueError, match="Gateway unavailable or changed"):
        gateway.complete({"messages": [{"role": "system", "content": "x"}], "format": {}})


def test_complete_appends_schema_and_strips_code_fence(life_home, monkeypatch):
    gateway.select("openai", "gpt-5")
    completions = _FakeCompletions('```json\n{"draft":"a","verify":"b"}\n```', finish_reason="stop")
    client = _FakeClient(completions)
    seen = _complete_env(monkeypatch, client=client)
    body = {
        "format": {"type": "object", "properties": {"draft": {"type": "string"}}, "required": ["draft"]},
        "messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": "brief"}],
    }
    result = gateway.complete(body)

    assert result == {
        "message": {"content": '{"draft":"a","verify":"b"}'},
        "done": True,
        "done_reason": "stop",
    }
    assert seen["runtime_args"] == ("openai", "gpt-5")
    assert seen["client_args"][0] == "openai"
    assert seen["client_args"][1] == "gpt-5"
    assert seen["client_args"][2]["explicit_base_url"] == "https://x"
    assert seen["client_args"][2]["explicit_api_key"] == "k"
    assert len(completions.calls) == 1
    call = completions.calls[0]
    assert call["model"] == "gpt-5"
    assert call["timeout"] == 90
    assert call["messages"][0] == {
        "role": "system",
        "content": "sys\nRespond only with JSON matching this schema: "
                   + __import__("json").dumps(body["format"]),
    }
    # Request body is never mutated.
    assert body["messages"][0]["content"] == "sys"


@pytest.mark.parametrize("content", ["not json", "[]", '"text"', ""])
def test_complete_rejects_non_object_or_invalid_json(life_home, monkeypatch, content):
    gateway.select("openai", "gpt-5")
    completions = _FakeCompletions(content)
    _complete_env(monkeypatch, client=_FakeClient(completions))
    with pytest.raises((ValueError, __import__("json").JSONDecodeError)):
        gateway.complete({"messages": [{"role": "system", "content": "x"}], "format": {}})


def test_complete_rejects_route_change_mid_flight(life_home, monkeypatch):
    gateway.select("openai", "gpt-5")
    completions = _FakeCompletions('{"draft":"a"}')
    _complete_env(monkeypatch, client=_FakeClient(completions))

    original_create = completions.create

    def change_route(**kwargs):
        gateway.select("anthropic", "other-model")
        return original_create(**kwargs)

    completions.create = change_route
    with pytest.raises(ValueError, match="Invalid gateway response"):
        gateway.complete({"messages": [{"role": "system", "content": "x"}], "format": {}})
