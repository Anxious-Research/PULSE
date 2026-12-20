"""Mounts Pulse API v1 (``pulse_kernel.api``) on the dashboard FastAPI app.

Transport-only: the method registry owns validation, profile scoping happens
through the same late-bound profile scope every other router uses, and errors
already carry the canonical envelope.
"""
from __future__ import annotations

from fastapi import APIRouter

from pulse_cli.web_routers._common import _config_profile_scope
from pulse_kernel.api.methods import build_registry
from pulse_kernel.api.transports import create_pulse_api_router

_registry = build_registry()

router: APIRouter = create_pulse_api_router(_registry, bind_scope=_config_profile_scope)
