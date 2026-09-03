"""
Autonomous Knowledge Gap Tracker for DECG 2.0 & Continuous Learning Flywheel.

Captures unserved farmer queries, missing crop-disease pairings, and low-confidence
retrievals to systematically feed the Autonomous Daily Data Acquisition Engine.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.lake.atomic import append_jsonl, atomic_write_json, read_jsonl

logger = logging.getLogger("DECG_GapTracker")

# PII patterns scrubbed before any gap query is persisted (phone numbers,
# e-mails, Aadhaar-like 12-digit runs, long digit sequences).
# Lookarounds prevent partial matches inside longer digit runs. The phone
# pattern allows flexible digit grouping (98 765 43210, 98765-43210, +91 ...)
# since farmers rarely type canonical 5+5 blocks.
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9](?:[\s\-]?\d){9}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_LONG_DIGIT_RE = re.compile(r"\d{12,}")
_AADHAAR_SPACED_RE = re.compile(r"(?<!\d)\d{4}[\s\-]+\d{4}[\s\-]+\d{4}(?!\d)")
_AADHAAR_DASHED_RE = re.compile(r"(?<!\d)\d{4}-\d{4}-\d{4}(?!\d)")

RETENTION_DAYS_DEFAULT = 90


def scrub_pii(text: str) -> str:
    """Redact phone numbers, e-mails and long digit runs from farmer queries."""
    if not text:
        return ""
    text = _AADHAAR_SPACED_RE.sub("[REDACTED_ID]", text)
    text = _AADHAAR_DASHED_RE.sub("[REDACTED_ID]", text)
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = _PHONE_RE.sub("[REDACTED_PHONE]", text)
    text = _LONG_DIGIT_RE.sub("[REDACTED_ID]", text)
    return text


def _scrub_obj(o: Any) -> Any:
    """Recursively scrub PII from arbitrary metadata structures."""
    if isinstance(o, str):
        return scrub_pii(o)
    if isinstance(o, dict):
        return {k: _scrub_obj(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_scrub_obj(x) for x in o]
    return o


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

    CAPACITY_THRESHOLD_DEFAULT = 10000

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        retention_days: int = RETENTION_DAYS_DEFAULT,
        capacity_threshold: int = CAPACITY_THRESHOLD_DEFAULT,
        dedup_window_sec: float = 3600.0,
    ):
        if data_dir is None:
            self.data_dir = Path(__file__).resolve().parents[3] / "data"
        else:
            self.data_dir = Path(data_dir)

        self.gaps_dir = self.data_dir / "gaps"
        self.gaps_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.gaps_dir / "unresolved_queries.jsonl"
        self.summary_file = self.gaps_dir / "gap_summary.json"
        self.retention_days = retention_days
        self.capacity_threshold = capacity_threshold
        self.dedup_window_sec = dedup_window_sec
        self._recent_gaps: Dict[Tuple[str, Tuple[str, ...], str], float] = {}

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
        scrubbed = scrub_pii(query).strip()
        norm_entities = tuple(sorted(e for e in (_entity_key(x) for x in (entities or [])) if e))
        dedup_key = (scrubbed.lower(), norm_entities, reason)
        now = time.time()

        # Deduplication check within dedup_window_sec to prevent flooding
        if dedup_key in self._recent_gaps:
            last_time = self._recent_gaps[dedup_key]
            if (now - last_time) < self.dedup_window_sec:
                self._recent_gaps[dedup_key] = now
                return

        # Prune dedup cache if too large
        if len(self._recent_gaps) > 5000:
            cutoff = now - self.dedup_window_sec
            self._recent_gaps = {k: ts for k, ts in self._recent_gaps.items() if ts >= cutoff}
        self._recent_gaps[dedup_key] = now

        record = {
            "timestamp": now,
            "query": scrubbed,
            "entities": list(norm_entities),
            "language": language,
            "reason": reason,
            "retrieval_count": retrieval_count,
            "metadata": _scrub_obj(metadata or {}),
        }
        try:
            append_jsonl(self.log_file, record)
        except Exception as e:
            logger.warning("Failed to record knowledge gap: %s", e)

    def compact(self) -> Dict[str, int]:
        """Permanently drop expired records (retention is enforced on disk,
        not just filtered at read time). Crash-safe via atomic rewrite."""
        from core.lake.atomic import atomic_write_text

        cutoff = time.time() - self.retention_days * 86400.0
        kept: List[str] = []
        dropped = 0
        if self.log_file.exists():
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        rec = json.loads(s)
                        ts = float(rec.get("timestamp", 0) or 0)
                    except (json.JSONDecodeError, TypeError, ValueError):
                        dropped += 1  # corrupt lines are not retained
                        continue
                    if ts and ts < cutoff:
                        dropped += 1
                        continue
                    kept.append(s)
        atomic_write_text(self.log_file, "".join(s + "\n" for s in kept))
        return {"kept": len(kept), "dropped": dropped}

    def analyze_gaps(self, min_count: int = 1) -> Dict[str, Any]:
        """Analyzes accumulated gaps, clustering top missing crops and topics."""
        empty: Dict[str, Any] = {
            "total_gaps": 0,
            "top_missing_entities": [],
            "top_entities": [],  # backward-compat alias
            "top_languages": {},
            "language_breakdown": {},
            "gap_clusters": [],
            "reasons": {},
        }
        if not self.log_file.exists():
            return empty

        records: List[Dict[str, Any]] = []
        cutoff = time.time() - self.retention_days * 86400.0
        for rec in read_jsonl(self.log_file):
            try:
                ts = float(rec.get("timestamp", 0) or 0)
            except (TypeError, ValueError):
                ts = 0.0
            if ts and ts < cutoff:
                continue  # expired under retention policy
            records.append(rec)

        if not records:
            return empty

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
            "top_entities": top_entities,  # backward-compat alias
            "language_breakdown": dict(lang_counter),
            "top_languages": dict(lang_counter),  # backward-compat alias
            "reasons": dict(reason_counter),
            "acquisition_ready": len(top_entities) > 0,
        }

        atomic_write_json(self.summary_file, summary)

        return summary
