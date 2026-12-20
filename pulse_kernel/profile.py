"""Explicit profile context for kernel services.

Kernel code never reads ``os.environ`` or module-level home constants. Every
call receives a :class:`ProfileContext` built at the transport boundary, so one
process can serve several profiles without leaking the launch profile into a
request or worker. See docs/redesign/01-architecture.md §4.3.
"""
from __future__ import annotations

import contextlib
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator


@dataclass(frozen=True)
class ProfileContext:
    """Identity + storage root for one profile-scoped operation."""

    home: Path
    profile: str = "default"
    clock: Callable[[], float] = field(default=time.time, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "home", Path(self.home))
        object.__setattr__(self, "profile", (self.profile or "default").strip() or "default")

    @classmethod
    def for_home(
        cls,
        home: str | Path,
        profile: str = "default",
        clock: Callable[[], float] | None = None,
    ) -> "ProfileContext":
        return cls(Path(home), profile, clock or time.time)

    @classmethod
    def for_current(
        cls,
        profile: str = "default",
        *,
        home: str | Path | None = None,
        clock: Callable[[], float] | None = None,
    ) -> "ProfileContext":
        """Resolve the current profile home at call time (never at import time)."""
        if home is None:
            from pulse_constants import get_pulse_home

            home = get_pulse_home()
        return cls(Path(home), profile, clock or time.time)

    def now(self) -> float:
        return float(self.clock())

    def now_iso(self) -> str:
        return datetime.fromtimestamp(self.now(), timezone.utc).isoformat()

    @property
    def db_path(self) -> Path:
        return self.home / "pulse.db"

    @property
    def life_dir(self) -> Path:
        return self.home / "life"

    @contextlib.contextmanager
    def bind(self) -> Iterator[None]:
        """Bind the context-local PULSE_HOME override for legacy in-process calls.

        Transports bind the full profile scope (home + secret scope) before
        calling kernel methods; this lightweight binding covers direct
        in-process callers and tests that already hold a ProfileContext.
        """
        from pulse_constants import reset_pulse_home_override, set_pulse_home_override

        token = set_pulse_home_override(str(self.home))
        try:
            yield
        finally:
            reset_pulse_home_override(token)
