"""Policy & Consent kernel service: grants, single-use approvals, budgets, audit.

Implements the Phase 1/5 kernel contract from docs/redesign/01-architecture.md
§4.5.5. Every decision is persisted to the profile's ``pulse.db``; single-use
grants are consumed atomically *before* dispatch so a crash can never replay
them. The emergency stop is checked first in every authorization.
"""
from __future__ import annotations

import contextlib
import json
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Iterator

from .errors import ErrorCode, PulseError

DEFAULT_APPROVAL_TTL = 600.0
USAGE_WINDOW_SECONDS = 86_400.0


class ActionClass(str, Enum):
    local_read = "local_read"
    local_write = "local_write"
    network_read = "network_read"
    network_write = "network_write"
    external_send = "external_send"
    os_accessibility = "os_accessibility"
    os_input = "os_input"
    destructive = "destructive"


@dataclass(frozen=True)
class Intent:
    """A requested side effect, authorized against declared policy."""

    profile: str
    feature: str
    action_class: ActionClass
    target: str = ""
    args_hash: str = ""
    summary: str = ""
    risk: str = "medium"


@dataclass(frozen=True)
class Grant:
    id: str
    profile: str
    feature: str
    action_class: ActionClass
    scope: tuple[str, ...]
    constraints: dict[str, Any]
    expires_at: float | None
    max_uses: int | None
    single_use: bool
    uses: int
    created_from: str
    created_at: float
    revoked_at: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "profile": self.profile,
            "feature": self.feature,
            "action_class": self.action_class.value,
            "scope": list(self.scope),
            "constraints": dict(self.constraints),
            "expires_at": self.expires_at,
            "max_uses": self.max_uses,
            "single_use": self.single_use,
            "uses": self.uses,
            "created_from": self.created_from,
            "created_at": self.created_at,
            "revoked_at": self.revoked_at,
        }


@dataclass(frozen=True)
class ApprovalRequest:
    id: str
    profile: str
    feature: str
    action_class: ActionClass
    summary: str
    target: str
    args_hash: str
    risk: str
    expires_at: float | None
    state: str
    created_at: float
    decided_at: float | None = None
    decided_by: str | None = None
    grant_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "profile": self.profile,
            "feature": self.feature,
            "action_class": self.action_class.value,
            "summary": self.summary,
            "target": self.target,
            "args_hash": self.args_hash,
            "risk": self.risk,
            "expires_at": self.expires_at,
            "state": self.state,
            "created_at": self.created_at,
            "decided_at": self.decided_at,
            "decided_by": self.decided_by,
            "grant_id": self.grant_id,
        }


@dataclass(frozen=True)
class Authorization:
    decision: str  # allow | approval_required | denied
    code: ErrorCode | None = None
    reason: str = ""
    grant_id: str | None = None
    request: ApprovalRequest | None = None


@dataclass(frozen=True)
class UsageEntry:
    id: str
    at: float
    profile: str
    feature: str
    route: str
    tokens_in: int
    tokens_out: int
    cost: float
    latency_ms: float | None
    outcome: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "at": self.at,
            "profile": self.profile,
            "feature": self.feature,
            "route": self.route,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cost": self.cost,
            "latency_ms": self.latency_ms,
            "outcome": self.outcome,
        }


@dataclass(frozen=True)
class Budget:
    profile: str
    feature: str
    max_calls: int | None = None
    max_cost: float | None = None


_SCHEMA = """
CREATE TABLE IF NOT EXISTS policy_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS policy_grants (
    id TEXT PRIMARY KEY,
    profile TEXT NOT NULL,
    feature TEXT NOT NULL,
    action_class TEXT NOT NULL,
    scope TEXT NOT NULL DEFAULT '[]',
    constraints TEXT NOT NULL DEFAULT '{}',
    expires_at REAL,
    max_uses INTEGER,
    single_use INTEGER NOT NULL DEFAULT 0,
    uses INTEGER NOT NULL DEFAULT 0,
    created_from TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    revoked_at REAL
);
CREATE INDEX IF NOT EXISTS idx_policy_grants_lookup
    ON policy_grants(profile, feature, action_class);
CREATE TABLE IF NOT EXISTS policy_approvals (
    id TEXT PRIMARY KEY,
    profile TEXT NOT NULL,
    feature TEXT NOT NULL,
    action_class TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    target TEXT NOT NULL DEFAULT '',
    args_hash TEXT NOT NULL DEFAULT '',
    risk TEXT NOT NULL DEFAULT 'medium',
    expires_at REAL,
    state TEXT NOT NULL,
    created_at REAL NOT NULL,
    decided_at REAL,
    decided_by TEXT,
    grant_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_policy_approvals_state
    ON policy_approvals(profile, state);
CREATE TABLE IF NOT EXISTS policy_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    profile TEXT NOT NULL,
    kind TEXT NOT NULL,
    entity_id TEXT,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS policy_usage (
    id TEXT PRIMARY KEY,
    at REAL NOT NULL,
    profile TEXT NOT NULL,
    feature TEXT NOT NULL,
    route TEXT NOT NULL DEFAULT '',
    tokens_in INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0,
    cost REAL NOT NULL DEFAULT 0,
    latency_ms REAL,
    outcome TEXT NOT NULL DEFAULT 'ok'
);
CREATE INDEX IF NOT EXISTS idx_policy_usage_lookup
    ON policy_usage(profile, feature, at);
CREATE TABLE IF NOT EXISTS policy_budgets (
    profile TEXT NOT NULL,
    feature TEXT NOT NULL,
    max_calls INTEGER,
    max_cost REAL,
    PRIMARY KEY (profile, feature)
);
"""


def _scope_matches(allowed: tuple[str, ...], target: str) -> bool:
    if not allowed:
        return True
    normalized = target.rstrip("/")
    for entry in allowed:
        base = entry.rstrip("/")
        if not base:
            return True
        if normalized == base or normalized.startswith(base + "/"):
            return True
    return False


class PolicyEngine:
    """SQLite-backed grants/approvals/budgets/audit for one or many profiles."""

    def __init__(
        self,
        db_path: str | Path,
        *,
        clock: Callable[[], float] | None = None,
        approval_ttl: float = DEFAULT_APPROVAL_TTL,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock or time.time
        self.approval_ttl = float(approval_ttl)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _now(self, now: float | None) -> float:
        return float(self._clock() if now is None else now)

    def _audit(
        self,
        conn: sqlite3.Connection,
        *,
        at: float,
        profile: str,
        kind: str,
        entity_id: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> None:
        conn.execute(
            "INSERT INTO policy_audit (at, profile, kind, entity_id, detail) VALUES (?, ?, ?, ?, ?)",
            (at, profile, kind, entity_id, json.dumps(detail or {}, separators=(",", ":"))),
        )

    # ── emergency stop ──────────────────────────────────────────────────────

    def stop_all(self, *, by: str = "user", now: float | None = None) -> None:
        at = self._now(now)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO policy_meta (key, value) VALUES ('estop', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps({"by": by, "at": at}),),
            )
            self._audit(conn, at=at, profile="*", kind="policy.estop.engaged", detail={"by": by})
            conn.execute("COMMIT")

    def clear_stop(self, *, by: str = "user", now: float | None = None) -> None:
        at = self._now(now)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM policy_meta WHERE key = 'estop'")
            self._audit(conn, at=at, profile="*", kind="policy.estop.cleared", detail={"by": by})
            conn.execute("COMMIT")

    def is_stopped(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM policy_meta WHERE key = 'estop'").fetchone()
        return row is not None

    # ── grants ──────────────────────────────────────────────────────────────

    def grant(
        self,
        profile: str,
        feature: str,
        action_class: ActionClass | str,
        scope: tuple[str, ...] | list[str] = (),
        *,
        constraints: dict[str, Any] | None = None,
        expires_at: float | None = None,
        max_uses: int | None = None,
        single_use: bool = False,
        created_from: str = "",
        now: float | None = None,
    ) -> Grant:
        action = ActionClass(action_class)
        at = self._now(now)
        if single_use:
            max_uses = 1
        if max_uses is not None and max_uses < 1:
            raise PulseError(ErrorCode.invalid_request, "max_uses must be >= 1")
        grant_id = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO policy_grants (id, profile, feature, action_class, scope, constraints, "
                "expires_at, max_uses, single_use, uses, created_from, created_at, revoked_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, NULL)",
                (
                    grant_id,
                    profile,
                    feature,
                    action.value,
                    json.dumps(list(scope)),
                    json.dumps(constraints or {}),
                    expires_at,
                    max_uses,
                    1 if single_use else 0,
                    created_from,
                    at,
                ),
            )
            self._audit(
                conn,
                at=at,
                profile=profile,
                kind="policy.grant.created",
                entity_id=grant_id,
                detail={"feature": feature, "action_class": action.value, "single_use": single_use},
            )
            conn.execute("COMMIT")
        return self.get_grant(grant_id)  # type: ignore[return-value]

    def _grant_from_row(self, row: sqlite3.Row) -> Grant:
        return Grant(
            id=row["id"],
            profile=row["profile"],
            feature=row["feature"],
            action_class=ActionClass(row["action_class"]),
            scope=tuple(json.loads(row["scope"] or "[]")),
            constraints=dict(json.loads(row["constraints"] or "{}")),
            expires_at=row["expires_at"],
            max_uses=row["max_uses"],
            single_use=bool(row["single_use"]),
            uses=row["uses"],
            created_from=row["created_from"],
            created_at=row["created_at"],
            revoked_at=row["revoked_at"],
        )

    def get_grant(self, grant_id: str) -> Grant | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM policy_grants WHERE id = ?", (grant_id,)).fetchone()
        return self._grant_from_row(row) if row else None

    def revoke(self, grant_id: str, *, now: float | None = None) -> bool:
        at = self._now(now)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT profile, revoked_at FROM policy_grants WHERE id = ?", (grant_id,)).fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                return False
            conn.execute("UPDATE policy_grants SET revoked_at = COALESCE(revoked_at, ?) WHERE id = ?", (at, grant_id))
            self._audit(
                conn, at=at, profile=row["profile"], kind="policy.grant.revoked", entity_id=grant_id
            )
            conn.execute("COMMIT")
        return True

    def consume(
        self,
        grant_id: str,
        *,
        profile: str | None = None,
        now: float | None = None,
    ) -> bool:
        """Atomically spend one use. Single-use grants have exactly one winner."""
        at = self._now(now)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM policy_grants WHERE id = ?", (grant_id,)).fetchone()
            if row is None or (profile is not None and row["profile"] != profile):
                conn.execute("ROLLBACK")
                return False
            grant = self._grant_from_row(row)
            usable = (
                grant.revoked_at is None
                and (grant.expires_at is None or grant.expires_at > at)
                and (grant.max_uses is None or grant.uses < grant.max_uses)
            )
            if not usable:
                conn.execute("ROLLBACK")
                return False
            updated = conn.execute(
                "UPDATE policy_grants SET uses = uses + 1 WHERE id = ? AND revoked_at IS NULL "
                "AND (max_uses IS NULL OR uses < max_uses)",
                (grant_id,),
            )
            if updated.rowcount != 1:
                conn.execute("ROLLBACK")
                return False
            self._audit(
                conn,
                at=at,
                profile=grant.profile,
                kind="policy.grant.consumed",
                entity_id=grant_id,
                detail={"uses": grant.uses + 1, "single_use": grant.single_use},
            )
            conn.execute("COMMIT")
        return True

    # ── approvals ───────────────────────────────────────────────────────────

    def _approval_from_row(self, row: sqlite3.Row) -> ApprovalRequest:
        return ApprovalRequest(
            id=row["id"],
            profile=row["profile"],
            feature=row["feature"],
            action_class=ActionClass(row["action_class"]),
            summary=row["summary"],
            target=row["target"],
            args_hash=row["args_hash"],
            risk=row["risk"],
            expires_at=row["expires_at"],
            state=row["state"],
            created_at=row["created_at"],
            decided_at=row["decided_at"],
            decided_by=row["decided_by"],
            grant_id=row["grant_id"],
        )

    def get_approval(self, request_id: str) -> ApprovalRequest | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM policy_approvals WHERE id = ?", (request_id,)).fetchone()
        return self._approval_from_row(row) if row else None

    def list_approvals(self, profile: str, *, state: str | None = None) -> list[ApprovalRequest]:
        query = "SELECT * FROM policy_approvals WHERE profile = ?"
        params: list[Any] = [profile]
        if state:
            query += " AND state = ?"
            params.append(state)
        query += " ORDER BY created_at DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._approval_from_row(row) for row in rows]

    def authorize(self, intent: Intent, *, now: float | None = None) -> Authorization:
        """Allow with a matching grant, ask for approval, or deny on estop."""
        at = self._now(now)
        action = ActionClass(intent.action_class)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM policy_meta WHERE key = 'estop'").fetchone():
                self._audit(
                    conn,
                    at=at,
                    profile=intent.profile,
                    kind="policy.denied",
                    detail={"feature": intent.feature, "reason": "emergency_stop"},
                )
                conn.execute("COMMIT")
                return Authorization(decision="denied", code=ErrorCode.policy_denied, reason="emergency_stop")

            rows = conn.execute(
                "SELECT * FROM policy_grants WHERE profile = ? AND feature = ? AND action_class = ? "
                "AND revoked_at IS NULL ORDER BY created_at ASC",
                (intent.profile, intent.feature, action.value),
            ).fetchall()
            for row in rows:
                grant = self._grant_from_row(row)
                if grant.expires_at is not None and grant.expires_at <= at:
                    continue
                if grant.max_uses is not None and grant.uses >= grant.max_uses:
                    continue
                if not _scope_matches(grant.scope, intent.target):
                    continue
                updated = conn.execute(
                    "UPDATE policy_grants SET uses = uses + 1 WHERE id = ? AND revoked_at IS NULL "
                    "AND (max_uses IS NULL OR uses < max_uses)",
                    (grant.id,),
                )
                if updated.rowcount != 1:
                    continue
                self._audit(
                    conn,
                    at=at,
                    profile=intent.profile,
                    kind="policy.allowed",
                    entity_id=grant.id,
                    detail={"feature": intent.feature, "target": intent.target, "single_use": grant.single_use},
                )
                conn.execute("COMMIT")
                return Authorization(decision="allow", grant_id=grant.id, reason="grant")

            request_id = uuid.uuid4().hex
            expires_at = at + self.approval_ttl if self.approval_ttl > 0 else None
            conn.execute(
                "INSERT INTO policy_approvals (id, profile, feature, action_class, summary, target, "
                "args_hash, risk, expires_at, state, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
                (
                    request_id,
                    intent.profile,
                    intent.feature,
                    action.value,
                    intent.summary or f"{intent.feature}: {action.value}",
                    intent.target,
                    intent.args_hash,
                    intent.risk,
                    expires_at,
                    at,
                ),
            )
            self._audit(
                conn,
                at=at,
                profile=intent.profile,
                kind="policy.approval.created",
                entity_id=request_id,
                detail={"feature": intent.feature, "target": intent.target, "expires_at": expires_at},
            )
            conn.execute("COMMIT")
        request = self.get_approval(request_id)
        return Authorization(
            decision="approval_required",
            code=ErrorCode.permission_required,
            reason="approval_required",
            request=request,
        )

    def decide(
        self,
        request_id: str,
        allow: bool,
        *,
        by: str = "user",
        now: float | None = None,
    ) -> ApprovalRequest:
        at = self._now(now)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM policy_approvals WHERE id = ?", (request_id,)).fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                raise PulseError(ErrorCode.not_found, "Approval request not found")
            request = self._approval_from_row(row)
            if request.state != "pending":
                conn.execute("ROLLBACK")
                raise PulseError(ErrorCode.conflict, f"Approval request is already {request.state}")
            if request.expires_at is not None and request.expires_at <= at:
                conn.execute(
                    "UPDATE policy_approvals SET state = 'expired', decided_at = ? WHERE id = ?",
                    (at, request_id),
                )
                self._audit(
                    conn, at=at, profile=request.profile, kind="policy.approval.expired", entity_id=request_id
                )
                conn.execute("COMMIT")
                raise PulseError(ErrorCode.expired, "Approval request has expired", retryable=False)

            grant_id: str | None = None
            if allow:
                grant_id = uuid.uuid4().hex
                conn.execute(
                    "INSERT INTO policy_grants (id, profile, feature, action_class, scope, constraints, "
                    "expires_at, max_uses, single_use, uses, created_from, created_at, revoked_at) "
                    "VALUES (?, ?, ?, ?, ?, '{}', ?, 1, 1, 0, ?, ?, NULL)",
                    (
                        grant_id,
                        request.profile,
                        request.feature,
                        request.action_class.value,
                        json.dumps([request.target] if request.target else []),
                        request.expires_at,
                        f"approval:{request_id}",
                        at,
                    ),
                )
            conn.execute(
                "UPDATE policy_approvals SET state = ?, decided_at = ?, decided_by = ?, grant_id = ? WHERE id = ?",
                ("allowed" if allow else "denied", at, by, grant_id, request_id),
            )
            self._audit(
                conn,
                at=at,
                profile=request.profile,
                kind="policy.approval.allowed" if allow else "policy.approval.denied",
                entity_id=request_id,
                detail={"by": by, "grant_id": grant_id},
            )
            conn.execute("COMMIT")
        decided = self.get_approval(request_id)
        assert decided is not None
        return decided

    def expire(self, *, now: float | None = None) -> list[ApprovalRequest]:
        at = self._now(now)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            rows = conn.execute(
                "SELECT * FROM policy_approvals WHERE state = 'pending' AND expires_at IS NOT NULL AND expires_at <= ?",
                (at,),
            ).fetchall()
            expired: list[ApprovalRequest] = []
            for row in rows:
                conn.execute(
                    "UPDATE policy_approvals SET state = 'expired', decided_at = ? WHERE id = ?",
                    (at, row["id"]),
                )
                self._audit(
                    conn, at=at, profile=row["profile"], kind="policy.approval.expired", entity_id=row["id"]
                )
                updated = conn.execute("SELECT * FROM policy_approvals WHERE id = ?", (row["id"],)).fetchone()
                if updated is not None:
                    expired.append(self._approval_from_row(updated))
            conn.execute("COMMIT")
        return expired

    # ── usage ledger & budgets ──────────────────────────────────────────────

    def set_budget(
        self,
        profile: str,
        feature: str,
        *,
        max_calls: int | None = None,
        max_cost: float | None = None,
    ) -> Budget:
        if max_calls is None and max_cost is None:
            with self._connect() as conn:
                conn.execute(
                    "DELETE FROM policy_budgets WHERE profile = ? AND feature = ?", (profile, feature)
                )
            return Budget(profile, feature)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO policy_budgets (profile, feature, max_calls, max_cost) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(profile, feature) DO UPDATE SET max_calls = excluded.max_calls, "
                "max_cost = excluded.max_cost",
                (profile, feature, max_calls, max_cost),
            )
        return Budget(profile, feature, max_calls, max_cost)

    def get_budget(self, profile: str, feature: str) -> Budget | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM policy_budgets WHERE profile = ? AND feature = ?", (profile, feature)
            ).fetchone()
        if row is None:
            return None
        return Budget(profile, feature, row["max_calls"], row["max_cost"])

    def usage_today(self, profile: str, feature: str, *, now: float | None = None) -> dict[str, float]:
        at = self._now(now)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS calls, COALESCE(SUM(cost), 0) AS cost FROM policy_usage "
                "WHERE profile = ? AND feature = ? AND at > ?",
                (profile, feature, at - USAGE_WINDOW_SECONDS),
            ).fetchone()
        return {"calls": float(row["calls"]), "cost": float(row["cost"])}

    def reserve_usage(
        self,
        profile: str,
        feature: str,
        *,
        cost: float = 0.0,
        now: float | None = None,
    ) -> dict[str, float]:
        """Check the feature's rolling 24h budget before a model call is made."""
        at = self._now(now)
        budget = self.get_budget(profile, feature)
        if budget is None:
            return self.usage_today(profile, feature, now=at)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT COUNT(*) AS calls, COALESCE(SUM(cost), 0) AS cost FROM policy_usage "
                "WHERE profile = ? AND feature = ? AND at > ?",
                (profile, feature, at - USAGE_WINDOW_SECONDS),
            ).fetchone()
            calls = int(row["calls"])
            spent = float(row["cost"])
            exceeded_calls = budget.max_calls is not None and calls >= budget.max_calls
            exceeded_cost = budget.max_cost is not None and spent + cost > budget.max_cost
            if exceeded_calls or exceeded_cost:
                self._audit(
                    conn,
                    at=at,
                    profile=profile,
                    kind="policy.budget.denied",
                    detail={"feature": feature, "calls": calls, "spent": spent, "cost": cost},
                )
                conn.execute("COMMIT")
                hint = (
                    f"Usage limit reached for {feature} ({calls} of {budget.max_calls} calls today)."
                    if exceeded_calls
                    else f"Usage limit reached for {feature} (${spent:.2f} of ${budget.max_cost:.2f} today)."
                )
                raise PulseError(ErrorCode.rate_limited, hint, hint="Adjust the usage limit in Settings.")
            conn.execute("COMMIT")
        return {"calls": float(calls), "cost": spent}

    def record_usage(
        self,
        profile: str,
        feature: str,
        *,
        route: str = "",
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost: float = 0.0,
        latency_ms: float | None = None,
        outcome: str = "ok",
        now: float | None = None,
    ) -> UsageEntry:
        at = self._now(now)
        entry = UsageEntry(
            id=uuid.uuid4().hex,
            at=at,
            profile=profile,
            feature=feature,
            route=route,
            tokens_in=int(tokens_in),
            tokens_out=int(tokens_out),
            cost=float(cost),
            latency_ms=latency_ms,
            outcome=outcome,
        )
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO policy_usage (id, at, profile, feature, route, tokens_in, tokens_out, cost, "
                "latency_ms, outcome) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    entry.id,
                    entry.at,
                    entry.profile,
                    entry.feature,
                    entry.route,
                    entry.tokens_in,
                    entry.tokens_out,
                    entry.cost,
                    entry.latency_ms,
                    entry.outcome,
                ),
            )
        return entry

    def list_usage(self, profile: str, *, feature: str | None = None, limit: int = 200) -> list[UsageEntry]:
        query = "SELECT * FROM policy_usage WHERE profile = ?"
        params: list[Any] = [profile]
        if feature:
            query += " AND feature = ?"
            params.append(feature)
        query += " ORDER BY at DESC LIMIT ?"
        params.append(int(limit))
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            UsageEntry(
                id=row["id"],
                at=row["at"],
                profile=row["profile"],
                feature=row["feature"],
                route=row["route"],
                tokens_in=row["tokens_in"],
                tokens_out=row["tokens_out"],
                cost=row["cost"],
                latency_ms=row["latency_ms"],
                outcome=row["outcome"],
            )
            for row in rows
        ]

    # ── audit ───────────────────────────────────────────────────────────────

    def audit_events(self, profile: str | None = None, *, limit: int = 200) -> list[dict[str, Any]]:
        query = "SELECT * FROM policy_audit"
        params: list[Any] = []
        if profile is not None:
            query += " WHERE profile = ? OR profile = '*'"
            params.append(profile)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(int(limit))
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": row["id"],
                "at": row["at"],
                "profile": row["profile"],
                "kind": row["kind"],
                "entity_id": row["entity_id"],
                "detail": json.loads(row["detail"] or "{}"),
            }
            for row in rows
        ]
