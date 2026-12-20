"""Closed error taxonomy shared by kernel services and Pulse API v1.

Every failure that crosses an API or service boundary carries one of these
codes so surfaces can map it to localized copy and a recovery action instead
of guessing from a free-form message. See docs/redesign/01-architecture.md §4.4.
"""
from __future__ import annotations

from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    invalid_request = "invalid_request"
    not_found = "not_found"
    conflict = "conflict"
    permission_required = "permission_required"
    policy_denied = "policy_denied"
    expired = "expired"
    provider_unavailable = "provider_unavailable"
    invalid_model_output = "invalid_model_output"
    rate_limited = "rate_limited"
    cancelled = "cancelled"
    internal = "internal"


_RETRYABLE = frozenset({
    ErrorCode.provider_unavailable,
    ErrorCode.rate_limited,
    ErrorCode.cancelled,
})


class PulseError(Exception):
    """A typed kernel/API failure with a stable envelope."""

    def __init__(
        self,
        code: ErrorCode | str,
        message: str,
        *,
        hint: str | None = None,
        retryable: bool | None = None,
        trace_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        resolved = ErrorCode(code)
        super().__init__(message)
        self.code = resolved
        self.message = message
        self.hint = hint
        self.retryable = resolved in _RETRYABLE if retryable is None else bool(retryable)
        self.trace_id = trace_id
        self.details = dict(details or {})

    def to_envelope(self) -> dict[str, Any]:
        error: dict[str, Any] = {
            "code": self.code.value,
            "message": self.message,
            "retryable": self.retryable,
        }
        if self.hint:
            error["hint"] = self.hint
        if self.trace_id:
            error["trace_id"] = self.trace_id
        if self.details:
            error["details"] = self.details
        return {"error": error}

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message
