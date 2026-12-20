"""FastAPI transport for Pulse API v1.

Thin adapter only: validates the method name, binds the caller's profile scope,
invokes the registry, and maps :class:`PulseError` to the canonical error
envelope. No product logic lives here.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any, Callable, ContextManager

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..errors import ErrorCode, PulseError
from ..profile import ProfileContext
from .registry import MethodRegistry

_log = logging.getLogger("pulse_kernel.api")

_STATUS_BY_CODE: dict[ErrorCode, int] = {
    ErrorCode.invalid_request: 400,
    ErrorCode.not_found: 404,
    ErrorCode.conflict: 409,
    ErrorCode.permission_required: 403,
    ErrorCode.policy_denied: 403,
    ErrorCode.expired: 410,
    ErrorCode.provider_unavailable: 503,
    ErrorCode.invalid_model_output: 502,
    ErrorCode.rate_limited: 429,
    ErrorCode.cancelled: 409,
    ErrorCode.internal: 500,
}


def create_pulse_api_router(
    registry: MethodRegistry,
    *,
    bind_scope: Callable[[str | None], ContextManager[Any]] | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["pulse-api-v1"])

    @router.post("/{namespace}/{method}")
    async def invoke(namespace: str, method: str, request: Request) -> JSONResponse:
        name = f"{namespace}.{method}"
        try:
            spec = registry.get(name)
            payload = await _read_payload(request)
            profile = (request.query_params.get("profile") or "").strip() or None
            if not spec.accepts_profile:
                profile = None

            def run() -> dict[str, Any]:
                if bind_scope is not None:
                    with bind_scope(profile):
                        ctx = ProfileContext.for_current(profile=profile or "default")
                        return registry.invoke(name, payload, ctx)
                ctx = ProfileContext.for_current(profile=profile or "default")
                return registry.invoke(name, payload, ctx)

            result = await asyncio.to_thread(run)
            return JSONResponse({"ok": True, "result": result})
        except PulseError as exc:
            return JSONResponse(
                status_code=_STATUS_BY_CODE.get(exc.code, 500),
                content=exc.to_envelope(),
            )
        except Exception as exc:  # noqa: BLE001 - transport boundary
            _log.exception("Pulse API method failed: %s", name)
            error = PulseError(ErrorCode.internal, "Internal API error")
            return JSONResponse(status_code=500, content=error.to_envelope())

    return router


async def _read_payload(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if not raw:
        return {}
    try:
        payload = await request.json()
    except Exception as exc:  # noqa: BLE001 - malformed JSON boundary
        raise PulseError(ErrorCode.invalid_request, "Request body must be valid JSON") from exc
    if not isinstance(payload, dict):
        raise PulseError(ErrorCode.invalid_request, "Request body must be a JSON object")
    return payload


@contextlib.contextmanager
def null_scope(_profile: str | None):  # pragma: no cover - test helper
    yield None
