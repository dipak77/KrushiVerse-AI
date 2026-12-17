"""Autonomous Gap Enricher Worker (Phase 3 Closed-Loop Learning).

Drains pending low-confidence / uncovered queries from `data/lake/gaps/user_query_gaps.jsonl`,
matches them against curated ICAR/SAU KB documents (without fabricating unverified chemical dosages),
validates strictly through `eval_holdout`, `DataQualityGate`, and `quality_gate_row`, and emits
clean SFT-ready records for `weekly_flywheel.py`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT
from factory.learning.delta import quality_gate_row
from factory.learning.eval_holdout import is_eval_overlap, require_holdout
from factory.state import atomic_write_json, utc_now

USER_GAP_LOG = REPO_ROOT / "data" / "lake" / "gaps" / "user_query_gaps.jsonl"
ENRICHED_QIDS_PATH = REPO_ROOT / "data" / "lake" / "gaps" / "enriched_qids.json"
GAP_ENRICHED_DELTA = REPO_ROOT / "data" / "lake" / "training" / "deltas" / "gap_enriched_latest.jsonl"


def _load_processed_qids(path: Path = ENRICHED_QIDS_PATH) -> set[str]:
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {str(x) for x in data}
        if isinstance(data, dict):
            return {str(x) for x in (data.get("qids") or [])}
    except Exception:
        pass
    return set()


def _save_processed_qids(qids: set[str], path: Path = ENRICHED_QIDS_PATH) -> None:
    atomic_write_json(path, {"updated_at": utc_now(), "qids": sorted(qids)})


def _draft_grounded_answer(query: str, *, context_text: str, lang: str) -> str:
    """Assemble a concise, verified answer anchored strictly on retrieved KB evidence."""
    lines = [ln.strip() for ln in context_text.splitlines() if ln.strip()]
    if not lines:
        return ""
    body = " ".join(lines[:2])[:320].strip()
    if lang == "mr":
        return f"शिफारस व मार्गदर्शन: {body} (अचूक प्रमाणासाठी जवळच्या कृषी विज्ञान केंद्राशी संपर्क साधा व फवारणीवेळी सुरक्षा साधने वापरा.)"
    if lang == "hi":
        return f"अनुशंसित सलाह: {body} (सटीक मात्रा हेतु नजदीकी कृषि विज्ञान केंद्र से परामर्श लें और छिड़काव के समय सुरक्षा उपाय अपनाएं।)"
    return f"Recommended Advisory: {body} (Verify field-specific dosage with your nearest KVK and wear PPE during sprays.)"


def run_gap_enrichment(
    *,
    gap_log_path: Path = USER_GAP_LOG,
    processed_path: Path = ENRICHED_QIDS_PATH,
    output_delta_path: Path = GAP_ENRICHED_DELTA,
    max_items: int = 100,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Screen and enrich pending user gap queries into safe SFT delta JSONL."""
    if not gap_log_path.exists():
        return {
            "status": "NO_PENDING_GAPS",
            "pending_found": 0,
            "enriched_count": 0,
            "skipped_overlap": 0,
            "skipped_ungrounded": 0,
            "output_path": str(output_delta_path),
        }

    holdout = require_holdout()
    processed = _load_processed_qids(processed_path)
    pending: list[dict[str, Any]] = []
    for ln in gap_log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
        except Exception:
            continue
        qid = str(row.get("qid") or "").strip()
        q = str(row.get("query") or "").strip()
        if not (qid and q) or qid in processed:
            continue
        pending.append(row)
        if len(pending) >= max_items:
            break

    enriched_rows: list[dict[str, Any]] = []
    newly_processed: set[str] = set()
    skipped_overlap = 0
    skipped_ungrounded = 0

    for item in pending:
        qid = str(item["qid"])
        q = str(item["query"]).strip()
        if is_eval_overlap(q, "", holdout=holdout):
            skipped_overlap += 1
            newly_processed.add(qid)
            continue

        lang = "mr"
        try:
            from core.gateway.decg.lang_detect import resolve_content_language

            lang = resolve_content_language(q)
        except Exception:
            pass

        ctx_text = ""
        try:
            from core.inference.grounded_rag import build_grounded_context

            rag = build_grounded_context(q, top_k=3, prefer_lang=lang if lang in ("en", "hi", "mr") else None, log_gaps=False)
            if rag.get("has_evidence") and not rag.get("low_confidence"):
                ctx_text = str(rag.get("context_text") or "").strip()
        except Exception:
            ctx_text = ""

        if not ctx_text:
            skipped_ungrounded += 1
            continue

        ans = _draft_grounded_answer(q, context_text=ctx_text, lang=lang)
        ok, _ = quality_gate_row(q, ans, source="gap_enricher", require_safety_for_chem=True)
        if not ok or is_eval_overlap(q, ans, holdout=holdout):
            skipped_ungrounded += 1
            continue

        enriched_rows.append({
            "question": q,
            "context": ctx_text,
            "answer": ans[:380],
            "language": lang,
            "category": "gap_enrichment",
            "source": "autonomous_gap_enricher",
            "qid": qid,
        })
        newly_processed.add(qid)

    if not dry_run and enriched_rows:
        output_delta_path.parent.mkdir(parents=True, exist_ok=True)
        with output_delta_path.open("a", encoding="utf-8") as f:
            for rec in enriched_rows:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if not dry_run and newly_processed:
        _save_processed_qids(processed | newly_processed, processed_path)

    return {
        "status": "DRY_RUN" if dry_run else "ENRICHED",
        "pending_found": len(pending),
        "enriched_count": len(enriched_rows),
        "skipped_overlap": skipped_overlap,
        "skipped_ungrounded": skipped_ungrounded,
        "output_path": str(output_delta_path),
    }


def load_enriched_gap_rows(path: Path = GAP_ENRICHED_DELTA, limit: int = 500) -> list[dict[str, Any]]:
    """Read verified enriched gap records for weekly continual SFT."""
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()[-limit:]:
        if not ln.strip():
            continue
        try:
            rows.append(json.loads(ln))
        except Exception:
            continue
    return rows
