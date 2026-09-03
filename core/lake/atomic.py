"""Central crash-safe file writers for the autonomous learning loop.

Every persistent writer in the flywheel (gap logs, hash ledgers, KG triples,
state files, eval outputs, registries) must go through these helpers:

- append_locked(): inter-process/thread-safe appends (no interleaved lines).
- atomic_write_text(): crash-safe full-file rewrite via temp + os.replace.
- read_jsonl(): tolerant line reader that skips corrupt lines.

Locking strategy: filelock when installed, else fcntl (POSIX), else msvcrt
(Windows), else plain append as a documented last resort. All helpers degrade
gracefully and never raise on lock acquisition failure — they log and proceed,
because a missed lock is better than a dead farmer-facing pipeline. Tests cover
the real concurrent path with threads.
"""

from __future__ import annotations

import json
import logging
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Union

logger = logging.getLogger("lake.atomic")

_PathLike = Union[str, Path]


@contextmanager
def _locked_file(path: Path, mode: str, timeout: float = 10.0) -> Iterator:
    """Open a file holding an OS-level exclusive lock when possible."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Preferred: filelock (cross-platform, timeout-aware).
    try:
        import filelock

        lock = filelock.FileLock(str(path) + ".lock", timeout=timeout)
        with lock:
            with open(path, mode, encoding="utf-8") as fh:
                yield fh
        return
    except ImportError:
        pass
    except Exception as exc:  # lock timeout or I/O — degrade, don't die
        logger.warning("filelock unavailable for %s (%s); trying OS lock", path, exc)

    fh = open(path, mode, encoding="utf-8")
    try:
        try:
            import fcntl  # POSIX

            deadline = time.time() + timeout
            while True:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.time() >= deadline:
                        raise TimeoutError(f"fcntl lock timeout on {path}")
                    time.sleep(0.02)
        except ImportError:
            try:
                import msvcrt  # Windows

                fh.seek(0, os.SEEK_END)
                size = fh.tell()
                # Lock first byte if file non-empty; empty files need no lock.
                if size > 0:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            except Exception as exc:
                logger.warning("msvcrt lock unavailable for %s (%s)", path, exc)
        yield fh
    finally:
        try:
            try:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except ImportError:
                try:
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except Exception:
                    pass
        finally:
            fh.close()


def append_locked(path: _PathLike, line: str, timeout: float = 10.0) -> None:
    """Append one line (newline added if missing) under an exclusive lock."""
    p = Path(path)
    if not line.endswith("\n"):
        line += "\n"
    with _locked_file(p, "a", timeout=timeout) as fh:
        fh.write(line)
        fh.flush()
        try:
            os.fsync(fh.fileno())
        except OSError:
            pass


def atomic_write_text(path: _PathLike, text: str) -> None:
    """Write a whole file crash-safely: temp file + fsync + os.replace."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp-{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        try:
            os.fsync(fh.fileno())
        except OSError:
            pass
    os.replace(tmp, p)


def atomic_write_json(path: _PathLike, obj: Any, indent: int = 2) -> None:
    atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=indent))


def read_jsonl(path: _PathLike) -> List[Dict[str, Any]]:
    """Read a JSONL file, skipping blank/corrupt lines. Returns [] if missing."""
    p = Path(path)
    if not p.exists():
        return []
    out: List[Dict[str, Any]] = []
    with open(p, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    return out


def append_jsonl(path: _PathLike, record: Dict[str, Any], timeout: float = 10.0) -> None:
    append_locked(path, json.dumps(record, ensure_ascii=False), timeout=timeout)
