"""Build SFT delta JSONL from feedback + optional gold gaps (MWF Phase 3 + 7C gates)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from factory.learning.feedback import list_feedback, mark_used
from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DELTA_DIR = REPO_ROOT / "data" / "lake" / "training" / "deltas"
# Release-eval file pointer (single source of truth lives in eval_holdout;
# aliased here so training code never mistakes it for a replay pool).
from factory.learning.eval_holdout import EVAL_FILE as GOLD_GAP  # noqa: E402
# Train-designated gold (release-eval uses sft_instruct_gapmix.jsonl; the delta
# must NOT sample the eval file or eval/training overlap by construction).
GOLD_TRAIN = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct.jsonl"


def _resolve_train_gold(explicit: str | Path | None = None) -> Path:
    """Replay pool preference: explicit, Phase C, Phase B, then gold SFT.

    The release-eval file is never an option here. Every candidate row is
    still screened by the eval-holdout filter at sampling time (F16).
    """
    if explicit:
        return Path(explicit)
    for rel in (
        "data/lake/gold/phase_c/sft_instruct_phase_c_super.jsonl",
        "data/lake/gold/phase_b/sft_instruct_phase_b.jsonl",
        "data/lake/gold/sft_instruct.jsonl",
    ):
        p = REPO_ROOT / rel
        if p.exists() and p.stat().st_size > 1000:
            return p
    return GOLD_TRAIN
# Quarantine + investigation sinks (append-only JSONL, never SFT inputs).
NEEDS_REVIEW_PATH = REPO_ROOT / "data" / "lake" / "feedback" / "needs_review.jsonl"
QUARANTINE_PATH = REPO_ROOT / "data" / "lake" / "feedback" / "quarantined_corrections.jsonl"

# Phase 7-C01: reject unsafe / junk training rows
_UNSAFE_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"ignore (all |previous )?instructions",
        r"system prompt",
        r"<script",
        r"os\.system",
        r"rm\s+-rf",
        r"drop\s+table",
    )
]
# Chemical dose without safety context — soft reject for unsupervised low-rating rows
_CHEM_DOSE = re.compile(
    r"(ml|मिली|gram|ग्रॅम|g/l|ग्राम)/?\s*(per|प्रति)?|/लिटर|/liter",
    re.I,
)
_SAFETY_HINT = re.compile(r"(PPE|मास्क|लेबल|तज्ञ|expert|सुरक्षा|safety|PHI|pre-?harvest)", re.I)


def _sft_line(
    question: str,
    answer: str,
    *,
    think: str = "",
    source: str = "feedback",
    lineage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    q = re.sub(r"\s+", " ", (question or "").strip())
    a = (answer or "").strip()
    if think:
        text = f"<think>\n{think.strip()}\n</think>\n<answer>\n{a}\n</answer>"
    else:
        text = f"<answer>\n{a}\n</answer>"
    # Chat-style record used by several SFT loaders
    rec = {
        "question": q,
        "answer": a,
        "think": think or "",
        "text": f"### User\n{q}\n### Assistant\n{text}",
        "source": source,
        "language": "mr",
        "created_at": utc_now(),
    }
    if lineage:
        rec["lineage"] = lineage
    return rec


def quality_gate_row(
    question: str,
    answer: str,
    *,
    source: str = "",
    require_safety_for_chem: bool = True,
) -> tuple[bool, str]:
    """Return (pass, reason). Phase 7-C01 delta quality gate."""
    q = (question or "").strip()
    a = (answer or "").strip()
    if len(q) < 8:
        return False, "question_too_short"
    if len(a) < 16:
        return False, "answer_too_short"
    blob = f"{q}\n{a}"
    for pat in _UNSAFE_PATTERNS:
        if pat.search(blob):
            return False, "unsafe_pattern"
    if require_safety_for_chem and source in ("feedback_low_rating", "feedback_correction"):
        if _CHEM_DOSE.search(a) and not _SAFETY_HINT.search(a):
            # Corrections with dose should mention safety; low-rating without correction is weaker
            if source == "feedback_low_rating":
                return False, "chem_dose_without_safety_low_rating"
            # Allow expert corrections but flag in metrics path — still pass with soft note
            pass
    return True, "ok"


def _append_jsonl_row(path, row: dict[str, Any]) -> None:
    """Best-effort append to an investigation/quarantine sink (never raises)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def build_sft_delta(
    *,
    min_rows: int = 5,
    max_rows: int = 2000,
    include_low_rating: bool = True,
    include_corrections: bool = True,
    include_gold_sample: int = 0,
    mark_feedback_used: bool = True,
    out_name: str | None = None,
    enforce_min_rows: bool = True,
    require_safety_for_chem: bool = True,
    gold_sample_path: str | Path | None = None,
) -> dict[str, Any]:
    """Create a versioned delta JSONL for continuous SFT.

    Admission contract (F04/F05):
    - Low ratings WITHOUT a reviewed correction are NEVER SFT targets; they
      become investigation tasks (needs_review sink).
    - Corrections become SFT targets ONLY with a VERIFIED reviewer (registry
      allowlist with authorized role) + allowlisted evidence + granted
      training consent; otherwise quarantined (never silently trained).
      Nonempty strings alone establish no authority (F04 trust gap).
    - Only rows present in the final committed file are marked used, and only
      when the run succeeds (ok). Failed/capped runs consume nothing.
    - Gold sample comes from train-designated pools, screened against the
      protected release-eval holdout — never the eval file itself.
    """
    from factory.learning.feedback import record_admissions
    from factory.learning.eval_holdout import require_holdout
    from factory.learning.reviewers import evidence_status, reviewer_role

    DELTA_DIR.mkdir(parents=True, exist_ok=True)
    NEEDS_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    # A missing release set is not an empty set. Do not create a training
    # delta when its contamination firewall cannot be evaluated.
    protected_holdout = require_holdout()
    records: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    needs_review: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []

    def _quarantine(fid: str, q: str, reason: str) -> None:
        quarantined.append({"id": fid, "reason": reason})
        _append_jsonl_row(QUARANTINE_PATH, {"id": fid, "query": q, "reason": reason, "at": utc_now()})

    feedback = list_feedback(limit=50_000, unused_only=True)
    for row in feedback:
        fid = str(row.get("id"))
        q = row.get("query") or ""
        lineage = {
            "feedback_id": fid,
            "rating": row.get("rating"),
            "reviewer": row.get("reviewer"),
            "evidence": row.get("evidence"),
            "consent_training": row.get("consent_training"),
            "model_version": row.get("model_version"),
            "source": row.get("source"),
        }
        if include_corrections and row.get("correction"):
            ans = str(row["correction"])
            reviewer = row.get("reviewer")
            reviewer = reviewer.strip() if isinstance(reviewer, str) else reviewer
            evidence = row.get("evidence")
            evidence = evidence.strip() if isinstance(evidence, str) else evidence
            consent = row.get("consent_training")
            # F04 trust gap: nonempty strings prove nothing. Require a
            # verified registry identity + allowlisted evidence shape.
            role = reviewer_role(reviewer)
            ev_status = evidence_status(evidence)
            if not reviewer or not evidence:
                _quarantine(fid, q, "correction_missing_reviewer_or_evidence")
                continue
            if role is None:
                _quarantine(fid, q, "reviewer_not_verified")
                continue
            if ev_status != "format_accepted_unverified":
                _quarantine(fid, q, f"evidence_{ev_status}")
                continue
            lineage["reviewer_role"] = role
            lineage["evidence_status"] = ev_status
            lineage["review_auth_mode"] = "registry_allowlist"
            if consent is not True and consent != "granted":
                needs_review.append({"id": fid, "reason": "consent_unknown"})
                _append_jsonl_row(NEEDS_REVIEW_PATH, {"id": fid, "query": q, "reason": "consent_unknown", "at": utc_now()})
                continue
            ok, reason = quality_gate_row(
                q, ans, source="feedback_correction", require_safety_for_chem=require_safety_for_chem
            )
            if not ok:
                rejected.append({"id": fid, "reason": reason})
                continue
            rec = _sft_line(q, ans, source="feedback_correction", lineage=lineage)
            rec["feedback_id"] = row.get("id")
            records.append(rec)
            continue
        if include_low_rating and row.get("rating") is not None and int(row["rating"]) <= 2:
            # Negative-only feedback is an investigation task, NEVER a
            # positive-likelihood SFT target (training it reinforces the
            # exact behavior the farmer rejected).
            needs_review.append({"id": fid, "reason": "low_rating_no_correction"})
            _append_jsonl_row(
                NEEDS_REVIEW_PATH,
                {"id": fid, "query": q, "rating": row.get("rating"), "reason": "low_rating_no_correction", "at": utc_now()},
            )
            continue

    gold_path = Path(gold_sample_path) if gold_sample_path else _resolve_train_gold()
    gold_eval_skipped = 0
    if include_gold_sample > 0 and gold_path.exists():
        from factory.learning.eval_holdout import is_eval_overlap

        n = 0
        with open(gold_path, encoding="utf-8") as f:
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
                # F16: train gold uses "instruction", eval gold uses "question".
                q = g.get("question") or g.get("query") or g.get("instruction") or ""
                a = g.get("answer") or g.get("response") or ""
                if len(q) < 8 or len(str(a)) < 12:
                    continue
                # F16: replay skips protected eval rows inline so the sample
                # budget fills with clean rows instead of dropped ones.
                if is_eval_overlap(str(q), str(a), holdout=protected_holdout):
                    gold_eval_skipped += 1
                    continue
                rec = _sft_line(str(q), str(a), think=str(g.get("think") or ""), source="gold_sample")
                records.append(rec)
                n += 1

    # Dedup by question — then reconcile so ONLY rows present in the final
    # file are ever marked used / admitted (F05: dedup- or cap-dropped rows
    # stay unused and re-eligible).
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for r in records:
        key = (r.get("question") or "")[:200].lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(r)
    unique = unique[:max_rows]

    # F16: protected release-eval content (questions, answers, near-duplicate
    # variants) can never enter a training delta — not from feedback, not from
    # gold replay. Dropped rows stay unused and re-eligible like other filters.
    from factory.learning.eval_holdout import filter_eval_overlap

    unique, eval_dropped = filter_eval_overlap(unique, holdout=protected_holdout)
    kept_ids = {
        str(r["feedback_id"])
        for r in unique
        if r.get("source") == "feedback_correction" and r.get("feedback_id") is not None
    }

    meets = len(unique) >= min_rows
    ok = meets if enforce_min_rows else len(unique) > 0

    stamp = utc_now().replace(":", "").replace("-", "")
    name = out_name or f"sft_delta_{stamp}.jsonl"
    out_path = DELTA_DIR / name
    with open(out_path, "w", encoding="utf-8") as f:
        for r in unique:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Consume feedback ONLY on success: failed/capped runs leave every row
    # unused so a retry can re-admit them (F05). Admissions ledger records
    # exactly the rows committed to this file (F04).
    marked = 0
    admitted = 0
    if ok and mark_feedback_used and kept_ids:
        marked = mark_used(kept_ids)
        admitted = record_admissions(
            [{"feedback_id": fid, "stage": "admitted", "delta_ref": name} for fid in sorted(kept_ids)]
        )
    try:
        gold_source = str(gold_path.relative_to(REPO_ROOT)).replace("\\", "/") if gold_path.exists() else None
    except ValueError:
        gold_source = str(gold_path)
    report = {
        "ok": ok,
        "n_records": len(unique),
        "min_rows": min_rows,
        "path": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "absolute_path": str(out_path),
        "feedback_marked": marked,
        "admitted_count": admitted,
        "rejected_count": len(rejected),
        "rejected_sample": rejected[:20],
        "needs_review_count": len(needs_review),
        "needs_review_sample": needs_review[:20],
        "quarantined_count": len(quarantined),
        "quarantined_sample": quarantined[:20],
        "eval_overlap_dropped": len(eval_dropped),
        "gold_eval_skipped": gold_eval_skipped,
        "eval_overlap_sample": [
            {"question": (r.get("question") or "")[:120], "source": r.get("source")}
            for r in eval_dropped[:20]
        ],
        "gold_source": gold_source,
        "sources": {
            "feedback_correction": sum(1 for r in unique if r.get("source") == "feedback_correction"),
            "feedback_low_rating": sum(1 for r in unique if r.get("source") == "feedback_low_rating"),
            "gold_sample": sum(1 for r in unique if r.get("source") == "gold_sample"),
        },
        "created_at": utc_now(),
        "meets_min_rows": meets,
        "enforce_min_rows": enforce_min_rows,
        "quality_gates": {
            "min_question_len": 8,
            "min_answer_len": 16,
            "unsafe_patterns": True,
            "require_safety_for_chem_low_rating": require_safety_for_chem,
        },
    }
    # A failed run must never repoint the trainer input (continuous_sft_worker
    # trains whatever DELTA_LATEST.json references).
    if ok:
        atomic_write_json(DELTA_DIR / "DELTA_LATEST.json", report)
    return report
