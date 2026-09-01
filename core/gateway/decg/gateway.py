"""
Dual-Engine Context Gateway (DECG 2.0) — Master Orchestration Gateway
Unifies Deterministic Knowledge Graph, Hybrid Neural RAG, Live Feeds, RRF Fusion, and Safety Firewalls.
"""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.gateway.decg.compactor import ExtractiveContextCompactor
from core.gateway.decg.fusion import ReciprocalRankFusionEngine
from core.gateway.decg.hybrid_rag import HybridRAGEngine
from core.gateway.decg.live_adapter import LiveFeedEngine
from core.gateway.decg.okf_router import OKFGraphRouter
from core.gateway.decg.query_planner import QueryPlannerAndGuardrails
from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
from core.gateway.decg.types import GatewayResult, RetrievedDocument, RouteType, SafetyViolation
from core.gateway.decg.vernacular_trie import VernacularAgriTrie

logger = logging.getLogger("DECG_Gateway")


class DualEngineContextGateway:
    """
    Production-ready asynchronous orchestrator implementing the Dual-Engine Context Gateway (DECG 2.0).
    """

    def __init__(
        self,
        trie: Optional[VernacularAgriTrie] = None,
        okf_router: Optional[OKFGraphRouter] = None,
        rag_engine: Optional[HybridRAGEngine] = None,
        live_engine: Optional[LiveFeedEngine] = None,
        planner: Optional[QueryPlannerAndGuardrails] = None,
        fusion_engine: Optional[ReciprocalRankFusionEngine] = None,
        safety_firewall: Optional[AgronomicSafetyFirewall] = None,
        compactor: Optional[ExtractiveContextCompactor] = None,
        data_dir: Optional[Path] = None,
    ):
        self.trie = trie or VernacularAgriTrie()
        self.okf = okf_router or OKFGraphRouter(data_dir=data_dir, trie=self.trie)
        self.rag = rag_engine or HybridRAGEngine()
        self.live = live_engine or LiveFeedEngine()
        self.planner = planner or QueryPlannerAndGuardrails(trie=self.trie)
        self.fusion = fusion_engine or ReciprocalRankFusionEngine()
        self.safety = safety_firewall or AgronomicSafetyFirewall()
        self.compactor = compactor or ExtractiveContextCompactor()

    async def route_and_retrieve(
        self,
        user_query: str,
        session_context: Optional[Dict[str, Any]] = None,
        token_budget: int = 1500
    ) -> GatewayResult:
        """
        Executes the full asynchronous DECG 2.0 pipeline:
        1. Sanitize & guardrail check
        2. Vernacular entity expansion & subtask decomposition
        3. Parallel execution across Engine Alpha (OKF), Engine Beta (RAG), and Engine Gamma (Live)
        4. Priority Reciprocal Rank Fusion
        5. Agronomic Safety & Chemical Label Verification
        6. Context Compaction & Citation Assembly
        """
        t_start = time.perf_counter()
        session_context = session_context or {}

        # 1. P0 Security Guardrails
        sanitized_query, p0_violations = self.planner.sanitize_input(user_query)

        # 2. Decompose query into multi-intent task DAG
        normalized_query, subtasks, entities = self.planner.decompose_query(sanitized_query)
        routing_paths = [task.route for task in subtasks]
        from core.gateway.decg.lang_detect import detect_query_language
        query_lang = detect_query_language(sanitized_query).value

        # 3. Concurrent Dispatch to Execution Engines
        dispatch_tasks = []
        for task in subtasks:
            if task.route in [RouteType.CANONICAL, RouteType.HYBRID]:
                dispatch_tasks.append(self.okf.fetch_canonical(task.sub_query, entities=entities, lang=query_lang))
            if task.route in [RouteType.EXPLORATORY, RouteType.HYBRID]:
                dispatch_tasks.append(self.rag.hybrid_search(task.sub_query, limit=5))
            if task.route in [RouteType.VOLATILE, RouteType.HYBRID]:
                dispatch_tasks.append(self.live.fetch_live_data(task.sub_query))

        # Execute all retrieval branches in parallel
        results = await asyncio.gather(*dispatch_tasks, return_exceptions=True)

        candidate_groups: List[List[RetrievedDocument]] = []
        for res in results:
            if isinstance(res, Exception):
                logger.error(f"Error during parallel engine dispatch: {res}", exc_info=True)
            elif isinstance(res, list):
                candidate_groups.append(res)

        # 4. Authority-Biased Reciprocal Rank Fusion & Deduplication
        fused_docs = self.fusion.fuse(candidate_groups, top_n=10)

        # 5. Agronomic Safety Firewall (CIBRC / Dosages / Restrictions)
        safe_docs, safety_violations = self.safety.filter_documents(fused_docs)
        all_violations = p0_violations + safety_violations

        # 6. Extractive Context Compaction & Citation Generation
        self.compactor.max_token_budget = token_budget
        final_payload, citations, tokens_used = self.compactor.compact(safe_docs)

        latency_ms = (time.perf_counter() - t_start) * 1000.0

        is_grounded = len(final_payload) > 0 and not any(v.severity == "CRITICAL" for v in p0_violations)

        return GatewayResult(
            query=sanitized_query,
            normalized_query=normalized_query,
            routing_paths=routing_paths,
            latency_ms=latency_ms,
            context_payload=final_payload,
            safety_violations=all_violations,
            citations=citations,
            tokens_used=tokens_used,
            is_fully_grounded=is_grounded
        )
