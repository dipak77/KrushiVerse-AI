"""Farmer / expert feedback store for continuous learning (MWF Phase 3).

Storage: data/lake/feedback/feedback.jsonl (append-only)
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from factory.state import utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FEEDBACK_DIR = REPO_ROOT / "data" / "lake" / "feedback"
FEEDBACK_PATH = FEEDBACK_DIR / "feedback.jsonl"
STATS_PATH = FEEDBACK_DIR / "FEEDBACK_STATS.json"


def _ensure_dir() -> None:
    FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)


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
) -> dict[str, Any]:
    """Append one feedback record. rating: 1–5 or None; correction overrides answer for SFT."""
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
        "used_in_delta": False,
    }
    with open(FEEDBACK_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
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
    """Rewrite file marking used_in_delta for given ids. Returns count marked."""
    if not FEEDBACK_PATH.exists() or not ids:
        return 0
    lines = FEEDBACK_PATH.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    n = 0
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            out.append(line)
            continue
        if row.get("id") in ids and not row.get("used_in_delta"):
            row["used_in_delta"] = True
            row["delta_marked_at"] = utc_now()
            n += 1
        out.append(json.dumps(row, ensure_ascii=False))
    FEEDBACK_PATH.write_text("\n".join(out) + ("\n" if out else ""), encoding="utf-8")
    return n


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
