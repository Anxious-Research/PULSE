"""Opt-in, short-lived, profile-local spool for unfinished memory encoding."""
from __future__ import annotations

import json
import os
from pathlib import Path
import time
import uuid

from pulse_constants import get_pulse_home
from utils import atomic_json_write


def root():
    return get_pulse_home() / "life" / "encoding"


def stage(user, assistant, session):
    folder = root()
    if not (folder.parent / "durable").is_file():
        return None
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    name = f"{time.time_ns()}-{uuid.uuid4().hex}"
    file = folder / (name + ".pending")
    atomic_json_write(file, dict(user=user, assistant=assistant, session=session),
                      mode=0o600, fsync_dir=True)
    return file


def consume(path, operation):
    active = path.with_suffix(".active")
    try:
        os.rename(path, active)
    except FileNotFoundError:
        return
    try:
        content = json.loads(active.read_text(encoding="utf8"))
        operation(content)
    except Exception:
        active.rename(path.with_suffix(".failed"))
        raise
    active.unlink()


def recover():
    from .session import brain_encode_turn, resolve_settings
    folder = root()
    if not folder.is_dir():
        return
    settings = resolve_settings()
    enabled = (folder.parent / "durable").is_file() and settings.enabled and settings.encode_enabled
    now = time.time()

    def encode(data):
        report = brain_encode_turn(None, data["user"], data["assistant"], session_id=data["session"])
        if report.get("encode") in ("failed", "no vault", "disabled"):
            raise RuntimeError("Brain recovery unavailable")

    for file in sorted(folder.iterdir())[:100]:
        if file.suffix not in (".pending", ".active", ".failed"):
            continue
        try:
            age = now - file.stat().st_mtime
            if age > 86400:
                file.unlink()
            elif enabled and file.suffix == ".pending" and age > 120:
                consume(file, encode)
        except FileNotFoundError:
            continue


def health():
    folder = root()
    return dict(durable=(folder.parent / "durable").is_file(),
                pending=sum(1 for _ in folder.glob("*.pending")),
                uncertain=sum(1 for f in folder.glob("*") if f.suffix in (".active", ".failed")))
