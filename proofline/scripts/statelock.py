#!/usr/bin/env python3
"""One lock per state store, so parallel developers cannot lose each other's updates.

The lock is an atomic `mkdir <dir>/.lock` (atomic on every OS and file system we
run on). It is re-entrant inside one process, so a command that holds it can still
log an incident. A lock older than STALE_SECONDS is treated as left behind by a
crashed process and reclaimed; staleness is judged by age only, never by PID,
because a PID check on Windows can kill the process (os.kill(pid, 0)).
Hold it only around read-modify-write, never around a test run.

Standard library only.
"""
from __future__ import annotations

import contextlib
import json
import os
import time

STALE_SECONDS = 120
WAIT_SECONDS = 60
_held: dict[str, int] = {}


def _lockdir(store: str) -> str:
    return os.path.join(os.path.abspath(store), ".lock")


@contextlib.contextmanager
def lock(store: str, wait: float = WAIT_SECONDS):
    """Hold the lock of a state folder (.factory/ or the factory home)."""
    path = _lockdir(store)
    if _held.get(path):
        _held[path] += 1
        try:
            yield
        finally:
            _held[path] -= 1
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    deadline = time.monotonic() + wait
    while True:
        try:
            os.mkdir(path)
            break
        except FileExistsError:
            try:
                age = time.time() - os.path.getmtime(path)
            except OSError:
                continue  # released between our calls; try again
            if age > STALE_SECONDS:
                _force_release(path)
                continue
            if time.monotonic() > deadline:
                raise TimeoutError(f"{path} is held by another factory command (age {age:.0f}s); "
                                   f"try again, or remove it if no factory command is running")
            time.sleep(0.05)
    try:
        with open(os.path.join(path, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "at": time.time()}, f)
    except OSError:
        pass
    _held[path] = 1
    try:
        yield
    finally:
        _held.pop(path, None)
        _force_release(path)


def _force_release(path: str) -> None:
    for name in ("meta.json",):
        try:
            os.remove(os.path.join(path, name))
        except OSError:
            pass
    try:
        os.rmdir(path)
    except OSError:
        pass


def replace_with_retry(tmp: str, path: str, tries: int = 40) -> None:
    """os.replace, retried: on Windows a reader (antivirus, indexer, another
    process) can hold the target for a moment and the replace fails with WinError 5."""
    for i in range(tries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(0.05 * (1 + i // 5))
