"""Built-in Pulse API v1 methods wrapping existing services without behavior change."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ..profile import ProfileContext
from .registry import EmptyRequest, MethodRegistry


class SystemHealthResponse(BaseModel):
    status: str
    profile: str
    home: str
    version: str
    time: float


class LifeSnapshotResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    enabled: bool = False
    first_visit: bool = False
    gateway: bool = False
    brain: str | None = None
    work: dict[str, Any] = Field(default_factory=dict)
    heartbeat: dict[str, Any] | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    facts: list[dict[str, Any]] = Field(default_factory=list)
    jobs: list[dict[str, Any]] = Field(default_factory=list)
    intentions: list[dict[str, Any]] = Field(default_factory=list)


class AutomationsListResponse(BaseModel):
    jobs: list[dict[str, Any]] = Field(default_factory=list)


def _version() -> str:
    import pulse_cli

    return str(getattr(pulse_cli, "__version__", "unknown"))


def build_registry() -> MethodRegistry:
    registry = MethodRegistry()

    @registry.method(
        "system.health",
        summary="Kernel and profile liveness for transports and diagnostics.",
        request_model=EmptyRequest,
        response_model=SystemHealthResponse,
        auth_scope="local",
    )
    def system_health(ctx: ProfileContext, _request: EmptyRequest) -> SystemHealthResponse:
        return SystemHealthResponse(
            status="ok",
            profile=ctx.profile,
            home=str(ctx.home),
            version=_version(),
            time=ctx.now(),
        )

    @registry.method(
        "life.snapshot",
        summary="Current Life snapshot for a profile (projection; safe to poll).",
        request_model=EmptyRequest,
        response_model=LifeSnapshotResponse,
    )
    def life_snapshot(ctx: ProfileContext, _request: EmptyRequest) -> dict[str, Any]:
        with ctx.bind():
            from agent.brain.life import snapshot

            return snapshot()

    @registry.method(
        "automations.list",
        summary="List scheduled automations (cron jobs) for a profile, including disabled ones.",
        request_model=EmptyRequest,
        response_model=AutomationsListResponse,
    )
    def automations_list(ctx: ProfileContext, _request: EmptyRequest) -> AutomationsListResponse:
        with ctx.bind():
            from cron.jobs import list_jobs

            return AutomationsListResponse(jobs=list_jobs(include_disabled=True))

    return registry
