"""
Dual-Engine Context Gateway (DECG 2.0) — Reciprocal Rank Fusion (RRF) & Priority De-Duper
Fuses multi-channel candidate lists with authority weighting and semantic deduplication.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Optional, Set

from core.gateway.decg.types import RetrievedDocument

logger = logging.getLogger("DECG_Fusion")


class ReciprocalRankFusionEngine:
    """
    Combines retrieved documents from Deterministic OKF, Hybrid RAG, and Live Feeds
    using an authority-biased RRF equation and near-duplicate text suppression.
    """

    DEFAULT_WEIGHTS = {
        "okf_graph": 2.5,   # Deterministic canonical authority boost
        "live_feed": 3.0,   # Live temporal priority
        "hybrid_rag": 1.0   # Baseline probabilistic retrieval
    }

    def __init__(self, rrf_k: int = 60, weights: Optional[Dict[str, float]] = None):
        self.rrf_k = rrf_k
        self.weights = weights or self.DEFAULT_WEIGHTS

    def _get_shingle_set(self, text: str, k: int = 3) -> Set[str]:
        """Creates word k-shingles for near-duplicate Jaccard similarity estimation."""
        words = re.findall(r"[\w\u0900-\u097F]+", text.lower())
        if len(words) < k:
            return set(words)
        return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}

    def _is_duplicate(self, candidate_shingles: Set[str], existing_shingles_list: List[Set[str]], threshold: float = 0.75) -> bool:
        """Checks if a candidate is a near-duplicate of an already selected document."""
        if not candidate_shingles:
            return False
        for ex in existing_shingles_list:
            inter = len(candidate_shingles.intersection(ex))
            union = len(candidate_shingles.union(ex))
            if union > 0 and (inter / union) >= threshold:
                return True
        return False

    def fuse(
        self,
        candidate_groups: List[List[RetrievedDocument]],
        top_n: int = 10,
        preferred_lang: Optional[str] = None,
    ) -> List[RetrievedDocument]:
        """
        Applies Authority-Biased RRF across candidate groups and suppresses near-duplicates.
        """
        doc_registry: Dict[str, RetrievedDocument] = {}
        rrf_scores: Dict[str, float] = {}

        for group in candidate_groups:
            for rank, doc in enumerate(group):
                doc_registry[doc.id] = doc
                weight = self.weights.get(doc.source_type, 1.0)
                increment = weight * (1.0 / (self.rrf_k + rank + 1))
                if preferred_lang and (doc.metadata or {}).get("language") == preferred_lang:
                    increment *= 1.15
                rrf_scores[doc.id] = rrf_scores.get(doc.id, 0.0) + increment

        # Sort candidate IDs by total RRF score descending
        sorted_doc_ids = sorted(rrf_scores.keys(), key=lambda did: rrf_scores[did], reverse=True)

        fused_results: List[RetrievedDocument] = []
        selected_shingles: List[Set[str]] = []

        for doc_id in sorted_doc_ids:
            doc = doc_registry[doc_id]
            doc_shingles = self._get_shingle_set(doc.content)

            # Skip near-duplicate text
            if self._is_duplicate(doc_shingles, selected_shingles):
                continue

            doc.score = float(rrf_scores[doc_id])
            doc.rank = len(fused_results) + 1
            fused_results.append(doc)
            selected_shingles.append(doc_shingles)

            if len(fused_results) >= top_n:
                break

        return fused_results
