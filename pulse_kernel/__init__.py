"""PULSE kernel: feature-agnostic runtime mechanisms.

Kernel packages must not import product domains. They may consume infrastructure
primitives (``pulse_constants``, ``pulse_platform``, logging). Product meaning
lives in ``pulse_domains``; surfaces talk to the kernel through the Pulse API.
"""
from __future__ import annotations

from .errors import ErrorCode, PulseError
from .events import Event, EventBus
from .profile import ProfileContext

__all__ = ["ErrorCode", "Event", "EventBus", "ProfileContext", "PulseError"]
