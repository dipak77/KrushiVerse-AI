"""Build SFT delta JSONL from feedback + optional gold gaps (MWF Phase 3)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from factory.learning.feedback import list_feedback, mark_used
from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DELTA_DIR = REPO_ROOT / "data" / "lake" / "training" / "deltas"
GOLD_GAP = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"


def _sft_line(question: str, answer: str, *, think: str = "", source: str = "feedback") -> dict[str, Any]:
    q = re.sub(r"\s+", " ", (question or "").strip())
    a = (answer or "").strip()
    if think:
        text = f"<think>\n{think.strip()}\n</think>\n<answer>\n{a}\n</answer>"
    else:
        text = f"<answer>\n{a}\n</answer>"
    # Chat-style record used by several SFT loaders
    return {
        "question": q,
        "answer": a,
        "think": think or "",
        "text": f"### User\n{q}\n### Assistant\n{text}",
        "source": source,
        "language": "mr",
        "created_at": utc_now(),
    }


def build_sft_delta(
    *,
    min_rows: int = 5,
    max_rows: int = 2000,
    include_low_rating: bool = True,
    include_corrections: bool = True,
    include_gold_sample: int = 0,
    mark_feedback_used: bool = True,
    out_name: str | None = None,
) -> dict[str, Any]:
    """Create a versioned delta JSONL for continuous SFT."""
    DELTA_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    used_ids: set[str] = set()

    feedback = list_feedback(limit=50_000, unused_only=True)
    for row in feedback:
        q = row.get("query") or ""
        if include_corrections and row.get("correction"):
            rec = _sft_line(q, str(row["correction"]), source="feedback_correction")
            rec["feedback_id"] = row.get("id")
            records.append(rec)
            used_ids.add(str(row.get("id")))
            continue
        if include_low_rating and row.get("rating") is not None and int(row["rating"]) <= 2:
            # Keep query + original answer only if correction missing — weak signal
            ans = row.get("answer") or ""
            if len(ans) >= 20:
                rec = _sft_line(q, ans, source="feedback_low_rating")
                rec["feedback_id"] = row.get("id")
                rec["rating"] = row.get("rating")
                records.append(rec)
                used_ids.add(str(row.get("id")))

    if include_gold_sample > 0 and GOLD_GAP.exists():
        n = 0
        with open(GOLD_GAP, encoding="utf-8") as f:
            for line in f:
                if n >= include_gold_sample:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    g = json.loads(line)
                except Exception:
                    continue
                q = g.get("question") or g.get("query") or ""
                a = g.get("answer") or g.get("response") or ""
                if len(q) < 8 or len(str(a)) < 12:
                    continue
                rec = _sft_line(str(q), str(a), think=str(g.get("think") or ""), source="gold_sample")
                records.append(rec)
                n += 1

    # Dedup by question
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for r in records:
        key = (r.get("question") or "")[:200].lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(r)
    unique = unique[:max_rows]

    stamp = utc_now().replace(":", "").replace("-", "")
    name = out_name or f"sft_delta_{stamp}.jsonl"
    out_path = DELTA_DIR / name
    with open(out_path, "w", encoding="utf-8") as f:
        for r in unique:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    marked = mark_used(used_ids) if mark_feedback_used and used_ids else 0
    report = {
        "ok": len(unique) >= min_rows or len(unique) > 0,
        "n_records": len(unique),
        "min_rows": min_rows,
        "path": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "absolute_path": str(out_path),
        "feedback_marked": marked,
        "sources": {
            "feedback_correction": sum(1 for r in unique if r.get("source") == "feedback_correction"),
            "feedback_low_rating": sum(1 for r in unique if r.get("source") == "feedback_low_rating"),
            "gold_sample": sum(1 for r in unique if r.get("source") == "gold_sample"),
        },
        "created_at": utc_now(),
        "meets_min_rows": len(unique) >= min_rows,
    }
    atomic_write_json(DELTA_DIR / "DELTA_LATEST.json", report)
    return report
