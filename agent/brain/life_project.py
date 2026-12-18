"""One revocable, metadata-only project check. No directory listing or file reads."""
from __future__ import annotations

import os
import stat
from pathlib import Path


def _open_root(path):
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ValueError("Project checks require a local POSIX folder")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in Path(path).parts[1:]:
            if part == "..":
                raise ValueError("Invalid folder")
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def approve(path):
    if not os.path.isabs(path) or len(path) > 4096:
        raise ValueError("Choose a local folder")
    try:
        resolved = str(Path(path).resolve(strict=True))
        if resolved == "/":
            raise ValueError("Choose a project folder")
        fd = _open_root(resolved)
        try:
            root = os.fstat(fd)
            return dict(path=resolved, device=root.st_dev, inode=root.st_ino, checked=0)
        finally:
            os.close(fd)
    except (OSError, RuntimeError) as exc:
        raise ValueError("Folder unavailable") from exc


def _inspect(project):
    fd = _open_root(project["path"])
    try:
        root = os.fstat(fd)
        if (root.st_dev, root.st_ino) != (project["device"], project["inode"]):
            return False, "Folder replaced. Stop checks and choose the folder again."
        issues = []
        for name in ("README.md", "TESTPLAN.md"):
            try:
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                issues.append("Add " + name)
                continue
            if not stat.S_ISREG(info.st_mode):
                issues.append("Use a regular file for " + name)
            elif info.st_size == 0:
                issues.append("Add content to " + name)
        if issues:
            return False, "Check failed · " + " · ".join(issues)
        return True, "Check passed · README.md and TESTPLAN.md are present and nonempty."
    finally:
        os.close(fd)


def check(state, now):
    from .life_work import log
    project = state["project"]
    try:
        ok, report = _inspect(project)
    except OSError:
        ok, report = False, "Folder unavailable. Check the path and permissions."
    if project.get("report") != report:
        log(state, report, now)
    project.update(checked=now, report=report, ok=ok)
