"""
Autonomous Knowledge Gap Tracker for DECG 2.0 & Continuous Learning Flywheel.

Captures unserved farmer queries, missing crop-disease pairings, and low-confidence
retrievals to systematically feed the Autonomous Daily Data Acquisition Engine.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("DECG_GapTracker")

# PII patterns scrubbed before any gap query is persisted (phone numbers,
# e-mails, Aadhaar-like 12-digit runs, long digit sequences).
_PHONE_RE = re.compile(r"(?:\+?91[\s\-]?)?[6-9]\d{9}")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_LONG_DIGIT_RE = re.compile(r"\d{12,}")
_AADHAAR_SPACED_RE = re.compile(r"\d{4}\s+\d{4}\s+\d{4}")

RETENTION_DAYS_DEFAULT = 90


def scrub_pii(text: str) -> str:
    """Redact phone numbers, e-mails and long digit runs from farmer queries."""
    if not text:
        return ""
    text = _AADHAAR_SPACED_RE.sub("[REDACTED_ID]", text)
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = _PHONE_RE.sub("[REDACTED_PHONE]", text)
    text = _LONG_DIGIT_RE.sub("[REDACTED_ID]", text)
    return text


def _entity_key(ent: Any) -> Optional[str]:
    """Normalize entity references (dicts from entity_as_dict, objects, or strings)."""
    if ent is None:
        return None
    if isinstance(ent, dict):
        for k in ("entity_id", "canonical_name", "matched_term", "id", "name"):
            v = ent.get(k)
            if v:
                return str(v).lower()
        return None
    if isinstance(ent, str):
        v = ent.strip()
        return v.lower() if v else None
    for attr in ("entity_id", "canonical_name", "name"):
        v = getattr(ent, attr, None)
        if v:
            return str(v).lower()
    return None


class KnowledgeGapTracker:
    """Logs, clusters, and reports gaps in agronomic domain knowledge."""

    def __init__(self, data_dir: Optional[Path] = None, retention_days: int = RETENTION_DAYS_DEFAULT):
        if data_dir is None:
            self.data_dir = Path(__file__).resolve().parents[3] / "data"
        else:
            self.data_dir = Path(data_dir)

        self.gaps_dir = self.data_dir / "gaps"
        self.gaps_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.gaps_dir / "unresolved_queries.jsonl"
        self.summary_file = self.gaps_dir / "gap_summary.json"
        self.retention_days = retention_days

    def record_gap(
        self,
        query: str,
        entities: Optional[List[str]] = None,
        language: str = "en",
        reason: str = "ungrounded",
        retrieval_count: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Records a missing knowledge incident for autonomous acquisition."""
        record = {
            "timestamp": time.time(),
            "query": scrub_pii(query),
            "entities": [e for e in (_entity_key(x) for x in (entities or [])) if e],
            "language": language,
            "reason": reason,
            "retrieval_count": retrieval_count,
            "metadata": metadata or {},
        }
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning("Failed to record knowledge gap: %s", e)

    def analyze_gaps(self, min_count: int = 1) -> Dict[str, Any]:
        """Analyzes accumulated gaps, clustering top missing crops and topics."""
        if not self.log_file.exists():
            return {"total_gaps": 0, "top_entities": [], "top_languages": {}, "gap_clusters": []}

        records: List[Dict[str, Any]] = []
        cutoff = time.time() - self.retention_days * 86400.0
        with open(self.log_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    try:
                        ts = float(rec.get("timestamp", 0) or 0)
                    except (TypeError, ValueError):
                        ts = 0.0
                    if ts and ts < cutoff:
                        continue  # expired under retention policy
                    records.append(rec)

        if not records:
            return {"total_gaps": 0, "top_entities": [], "top_languages": {}, "gap_clusters": []}

        entity_counter = Counter()
        lang_counter = Counter()
        reason_counter = Counter()

        for r in records:
            for ent in r.get("entities", []):
                key = _entity_key(ent)  # tolerant of legacy dict-shaped entries
                if key:
                    entity_counter[key] += 1
            lang_counter[r.get("language", "unknown")] += 1
            reason_counter[r.get("reason", "unknown")] += 1

        top_entities = [
            {"entity": ent, "frequency": cnt}
            for ent, cnt in entity_counter.most_common(20)
            if cnt >= min_count
        ]

        summary = {
            "total_gaps": len(records),
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()),
            "top_missing_entities": top_entities,
            "language_breakdown": dict(lang_counter),
            "reasons": dict(reason_counter),
            "acquisition_ready": len(top_entities) > 0,
        }

        with open(self.summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        return summary
