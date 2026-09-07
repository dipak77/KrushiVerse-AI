"""Farmer / expert feedback store for continuous learning (MWF Phase 3).

Storage: data/lake/feedback/feedback.jsonl (append-only)
"""

from __future__ import annotations

import json
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from factory.state import utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FEEDBACK_DIR = REPO_ROOT / "data" / "lake" / "feedback"
FEEDBACK_PATH = FEEDBACK_DIR / "feedback.jsonl"
STATS_PATH = FEEDBACK_DIR / "FEEDBACK_STATS.json"
# Append-only admission ledger: one record per (feedback_id, stage) transition.
# Stages: admitted -> trained -> evaluated -> released. Never rewritten in place.
ADMISSIONS_PATH = FEEDBACK_DIR / "admissions.jsonl"


def _ensure_dir() -> None:
    FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)


@contextmanager
def _exclusive_file_lock(path: Path, timeout: float = 10) -> Iterator[None]:
    """Process-safe exclusive lock shared by EVERY writer/rewriter of `path`.

    R5: the rewrite path locked a sidecar while appends wrote unlocked, so an
    append landing between read and replace was erased. All mutations must go
    through this one protocol: filelock on `<path>.lock` when available, else
    an OS lock on a separate `.lock` file (never the data file itself, so the
    atomic replace is safe on Windows too).
    """
    _ensure_dir()
    try:
        import filelock

        with filelock.FileLock(str(path) + ".lock", timeout=timeout):
            yield
        return
    except ImportError:
        pass
    lock_path = path.with_name(path.name + ".lock")
    with open(lock_path, "a+b") as lf:
        _flock_exclusive(lf)
        try:
            yield
        finally:
            _flock_release(lf)


def _locked_rewrite_jsonl(path: Path, transform) -> int:
    """Read-modify-write a JSONL file without losing concurrent appends.

    The whole read-transform-replace runs under the shared exclusive lock, so
    a concurrent locked append is serialized before or after — never erased.
    Callers should retry on lock-timeout/RuntimeError.
    """
    _ensure_dir()
    if not path.exists():
        return 0
    with _exclusive_file_lock(path):
        return _rewrite_jsonl_now(path, transform)


def _transform_lines(content: str, transform) -> tuple[str, int]:
    out: list[str] = []
    n = 0
    for line in content.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            out.append(line)
            continue
        new_row, changed = transform(row)
        if changed:
            n += 1
        out.append(json.dumps(new_row, ensure_ascii=False))
    return "\n".join(out) + ("\n" if out else ""), n


def _rewrite_jsonl_now(path: Path, transform) -> int:
    import os as _os

    with open(path, "r", encoding="utf-8") as f:
        before = f.read()
    out, n = _transform_lines(before, transform)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(out)
        f.flush()
        try:
            _os.fsync(f.fileno())
        except OSError:
            pass
    _os.replace(tmp, path)
    return n


def _flock_exclusive(fh) -> None:
    try:
        import fcntl

        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
    except ImportError:
        try:
            import msvcrt

            # Windows: lock first byte (file is non-empty here by construction
            # of the append path; best-effort otherwise).
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except Exception:
            pass


def _flock_release(fh) -> None:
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


def append_feedback(
    *,
    query: str,
    answer: str = "",
    rating: int | None = None,
    correction: str | None = None,
    labels: list[str] | None = None,
    language: str = "mr",
    farm_id: str | None = None,
    model_version: str | None = None,
    source: str = "api",
    meta: dict[str, Any] | None = None,
    reviewer: str | None = None,
    evidence: str | None = None,
    consent_training: bool | None = None,
) -> dict[str, Any]:
    """Append one feedback record.

    rating: 1–5 or None; correction overrides answer for SFT (only when
    reviewed — see delta.build_sft_delta).
    reviewer: authenticated reviewer identity for corrections (None = farmer).
    evidence: source URL/reference backing a correction (None = none given).
    consent_training: explicit training-use consent (True/False/None=unknown).
      Training consent is distinct from submitting feedback; unknown consent
      never becomes a positive SFT target (quarantined for review instead).
    """
    _ensure_dir()
    q = (query or "").strip()
    if not q:
        raise ValueError("query is required")
    if rating is not None and not (1 <= int(rating) <= 5):
        raise ValueError("rating must be 1–5")

    row = {
        "id": uuid.uuid4().hex[:12],
        "ts": utc_now(),
        "query": q,
        "answer": (answer or "").strip(),
        "rating": int(rating) if rating is not None else None,
        "correction": (correction or "").strip() or None,
        "labels": labels or [],
        "language": language or "mr",
        "farm_id": farm_id,
        "model_version": model_version or "production",
        "source": source,
        "meta": meta or {},
        "reviewer": (reviewer or "").strip() or None,
        "evidence": (evidence or "").strip() or None,
        "consent_training": consent_training,
        "used_in_delta": False,
    }
    # R5: appends participate in the same exclusive-lock protocol as rewrites;
    # an append racing mark_used() is serialized, never erased.
    with _exclusive_file_lock(FEEDBACK_PATH):
        with open(FEEDBACK_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            try:
                import os as _os

                _os.fsync(f.fileno())
            except OSError:
                pass
    return row


def list_feedback(
    *,
    limit: int = 100,
    unused_only: bool = False,
    min_rating: int | None = None,
    max_rating: int | None = None,
    require_correction: bool = False,
) -> list[dict[str, Any]]:
    _ensure_dir()
    if not FEEDBACK_PATH.exists():
        return []
    rows: list[dict[str, Any]] = []
    with open(FEEDBACK_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if unused_only and row.get("used_in_delta"):
                continue
            r = row.get("rating")
            if min_rating is not None and (r is None or int(r) < min_rating):
                continue
            if max_rating is not None and (r is None or int(r) > max_rating):
                continue
            if require_correction and not row.get("correction"):
                continue
            rows.append(row)
    return rows[-limit:]


def mark_used(ids: set[str]) -> int:
    """Mark feedback rows used — crash-safe rewrite under an exclusive lock.

    Only IDs passed in are touched; callers must pass ONLY admitted row IDs
    after a successful dataset commit (see delta.build_sft_delta).
    Returns count marked.
    """
    if not FEEDBACK_PATH.exists() or not ids:
        return 0

    def _mark(row: dict[str, Any]):
        if row.get("id") in ids and not row.get("used_in_delta"):
            row["used_in_delta"] = True
            row["delta_marked_at"] = utc_now()
            return row, True
        return row, False

    return _locked_rewrite_jsonl(FEEDBACK_PATH, _mark)


def record_admissions(entries: list[dict[str, Any]]) -> int:
    """Append admission-ledger records (append-only, never rewritten).

    Each entry: {feedback_id, stage, delta_ref, ...}. Stages flow
    admitted -> trained -> evaluated -> released; admission_status() folds
    to the latest stage per ID.
    """
    if not entries:
        return 0
    _ensure_dir()
    n = 0
    with _exclusive_file_lock(ADMISSIONS_PATH):
        with open(ADMISSIONS_PATH, "a", encoding="utf-8") as f:
            for e in entries:
                rec = dict(e)
                rec.setdefault("admitted_at", utc_now())
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n += 1
            f.flush()
    return n


def admission_status(feedback_id: str) -> str | None:
    """Latest admission stage for a feedback ID, or None if never admitted."""
    if not ADMISSIONS_PATH.exists():
        return None
    stage: str | None = None
    with open(ADMISSIONS_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get("feedback_id") == feedback_id and row.get("stage"):
                stage = str(row["stage"])
    return stage


def feedback_stats() -> dict[str, Any]:
    rows = list_feedback(limit=100_000)
    n = len(rows)
    with_corr = sum(1 for r in rows if r.get("correction"))
    unused = sum(1 for r in rows if not r.get("used_in_delta"))
    ratings = [int(r["rating"]) for r in rows if r.get("rating") is not None]
    avg = round(sum(ratings) / len(ratings), 3) if ratings else None
    low = sum(1 for r in ratings if r <= 2)
    stats = {
        "total": n,
        "unused": unused,
        "with_correction": with_corr,
        "avg_rating": avg,
        "low_rating_count": low,
        "path": str(FEEDBACK_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "updated_at": utc_now(),
    }
    _ensure_dir()
    STATS_PATH.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats
