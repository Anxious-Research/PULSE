"""Durable-style event envelope and in-process bus with resume tokens.

State mutations and their events are committed together by repositories; the
bus fans committed events out to subscribers (SSE/WS transports, automations,
UI stores). Delivery is at-least-once, so clients reduce idempotently by
``seq`` and resume with ``subscribe(after_seq=last_seen)``.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator, Mapping


@dataclass(frozen=True)
class Event:
    seq: int
    type: str
    at: float
    profile: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    version: int = 1
    session_id: str | None = None
    trace_id: str | None = None
    correlation: Mapping[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "seq": self.seq,
            "type": self.type,
            "version": self.version,
            "at": self.at,
            "profile": self.profile,
            "payload": dict(self.payload),
        }
        if self.session_id:
            data["session_id"] = self.session_id
        if self.trace_id:
            data["trace_id"] = self.trace_id
        if self.correlation:
            data["correlation"] = dict(self.correlation)
        return data


_STOP = object()


class EventBus:
    """Thread-safe fan-out bus with replay/resume over a bounded event log."""

    def __init__(
        self,
        profile: str = "default",
        *,
        clock: Callable[[], float] | None = None,
        max_events: int | None = 10_000,
    ) -> None:
        self.profile = profile
        self._clock = clock or time.time
        self._max_events = max_events
        self._lock = threading.Lock()
        self._events: list[Event] = []
        self._subscribers: list[tuple[queue.Queue[Any], frozenset[str] | None]] = []
        self._seq = 0

    @property
    def last_seq(self) -> int:
        with self._lock:
            return self._seq

    def publish(
        self,
        event_type: str,
        payload: Mapping[str, Any] | None = None,
        *,
        session_id: str | None = None,
        trace_id: str | None = None,
        correlation: Mapping[str, str] | None = None,
    ) -> Event:
        if not event_type or "." not in event_type:
            raise ValueError("event type must be '<domain>.<entity>.<verb>'")
        with self._lock:
            self._seq += 1
            event = Event(
                seq=self._seq,
                type=event_type,
                at=float(self._clock()),
                profile=self.profile,
                payload=dict(payload or {}),
                session_id=session_id,
                trace_id=trace_id,
                correlation=dict(correlation or {}),
            )
            self._events.append(event)
            if self._max_events is not None and len(self._events) > self._max_events:
                del self._events[: len(self._events) - self._max_events]
            subscribers = list(self._subscribers)
        for q, _ in subscribers:
            q.put(event)
        return event

    def history(
        self,
        *,
        after_seq: int = 0,
        limit: int | None = None,
        event_types: Iterable[str] | None = None,
    ) -> list[Event]:
        allowed = frozenset(event_types) if event_types is not None else None
        with self._lock:
            events = [
                e for e in self._events
                if e.seq > after_seq and (allowed is None or e.type in allowed)
            ]
        return events[:limit] if limit is not None else events

    def subscribe(
        self,
        *,
        after_seq: int = 0,
        event_types: Iterable[str] | None = None,
    ) -> Iterator[Event]:
        """Yield replay (``seq > after_seq``) then live matching events.

        The caller closes the iterator to unsubscribe; no events are silently
        dropped while subscribed (bounded only by the caller's consumption).
        """
        allowed = frozenset(event_types) if event_types is not None else None
        q: queue.Queue[Any] = queue.Queue()
        entry = (q, allowed)
        with self._lock:
            backlog = [
                e for e in self._events
                if e.seq > after_seq and (allowed is None or e.type in allowed)
            ]
            self._subscribers.append(entry)

        def _stream() -> Iterator[Event]:
            try:
                for event in backlog:
                    yield event
                while True:
                    item = q.get()
                    if item is _STOP:
                        return
                    yield item
            finally:
                with self._lock:
                    try:
                        self._subscribers.remove(entry)
                    except ValueError:
                        pass
                q.put(_STOP)

        return _stream()

    def close(self) -> None:
        with self._lock:
            subscribers = list(self._subscribers)
            self._subscribers.clear()
        for q, _ in subscribers:
            q.put(_STOP)
