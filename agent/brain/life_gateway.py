"""Profile-scoped desktop model selection. Never store credentials or silently fall back."""
import json
import time

from . import life_work as work


def select(provider, model):
    from pulse_cli.runtime_provider import _get_model_config
    if provider == "" and model == "__disconnect__":
        with work.edit() as state:
            state.pop("route", None)
            state.pop("desktop", None)
            state["model"] = "Gateway"
        return {"ok": True}
    cfg = {} if provider.strip() and model.strip() else _get_model_config()
    provider = provider.strip() or cfg.get("provider") or "auto"
    model = model.strip() or cfg.get("default")
    if not model or any(len(v) > 256 or not v.isprintable() or "://" in v for v in (model, provider)):
        raise ValueError("Select a chat model in this gateway first")
    with work.edit() as state:
        state["route"] = dict(provider=provider, model=model)
        state["model"] = model
        for name in ("desktop", "focus"):
            job = state.get(name)
            if job:
                job.update(model=model, next=0, seen="", cooldown=0)
                job.pop("pending", None)
                job.pop("lease", None)
        for item in state["items"]:
            if item["status"] == "queued":
                item["model"] = model
            elif item["status"] == "blocked" and item.get("reason","").startswith(("Check Ollama", "Check gateway")) and item["expires"] > time.time():
                item.update(model=model, status="queued", attempts=0, retry_at=0)
        work.log(state, f"PULSE uses {provider} · {model}", int(time.time()))
    return {"ok": True, "wake": True}


def complete(body):
    from agent.auxiliary_client import resolve_provider_client
    from pulse_cli.runtime_provider import resolve_runtime_provider
    route = work.read().get("route")
    if not route or not work._allowed():
        raise ValueError("Choose a model under Access → Work")
    runtime = resolve_runtime_provider(requested=route["provider"], target_model=route["model"])
    provider = runtime.get("provider") or route["provider"]
    if provider == "auto":
        raise ValueError("Choose a provider")
    client, model = resolve_provider_client(provider, model=route["model"],
        explicit_base_url=runtime.get("base_url"), explicit_api_key=runtime.get("api_key"),
        api_mode=runtime.get("api_mode"), main_runtime=runtime)
    if not client or not work._allowed() or work.read().get("route") != route:
        raise ValueError("Gateway unavailable or changed")
    messages = [dict(m) for m in body["messages"]]
    messages[0]["content"] += "\nRespond only with JSON matching this schema: " + json.dumps(body["format"])
    response = client.chat.completions.create(model=model or route["model"], messages=messages, timeout=90)
    choice = response.choices[0]
    content = (choice.message.content or "").strip()
    if content.startswith("```") and content.endswith("```"):
        content = content.split("\n", 1)[-1][:-3].strip()
    if not isinstance(json.loads(content), dict) or work.read().get("route") != route:
        raise ValueError("Invalid gateway response")
    return {"message": {"content": content}, "done": True, "done_reason": choice.finish_reason}
