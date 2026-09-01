"""
Dual-Engine Context Gateway (DECG 2.0) — Query Planner & Guardrail Layer
Handles prompt injection defense, multi-intent classification, and sub-task decomposition.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from core.gateway.decg.types import RouteType, SafetyViolation, SubTask, entity_as_dict, entity_get
from core.gateway.decg.vernacular_trie import VernacularAgriTrie

logger = logging.getLogger("DECG_QueryPlanner")


class QueryPlannerAndGuardrails:
    """
    Evaluates incoming queries for security threats, classifies semantic intent,
    and decomposes complex agricultural inquiries into an asynchronous subtask DAG.
    """

    INJECTION_PATTERNS = [
        re.compile(r"ignore\s+(?:all|previous|the\s+above)\s+instructions", re.IGNORECASE),
        re.compile(r"system\s*:\s*", re.IGNORECASE),
        re.compile(r"<\|im_start\|>", re.IGNORECASE),
        re.compile(r"you\s+are\s+now\s+(?:in\s+)?dan\s+mode", re.IGNORECASE),
        re.compile(r"(?:drop|delete|update)\s+table", re.IGNORECASE),
        re.compile(r"jailbreak", re.IGNORECASE),
    ]

    def __init__(self, trie: Optional[VernacularAgriTrie] = None):
        self.trie = trie or VernacularAgriTrie()

    def sanitize_input(self, user_query: str) -> Tuple[str, List[SafetyViolation]]:
        """Scans for prompt injection and security violations."""
        clean_text = user_query.strip()
        violations = []

        for pattern in self.INJECTION_PATTERNS:
            match = pattern.search(clean_text)
            if match:
                violation = SafetyViolation(
                    code="P0_PROMPT_INJECTION",
                    description=f"Adversarial prompt injection pattern detected: '{match.group(0)}'",
                    severity="CRITICAL",
                    flagged_token=match.group(0),
                    action_taken="SANITIZED"
                )
                violations.append(violation)
                clean_text = pattern.sub("[REDACTED_SECURITY_THREAT]", clean_text)

        return clean_text, violations

    def decompose_query(self, user_query: str) -> Tuple[str, List[SubTask], List[Dict[str, Any]]]:
        """
        Decomposes query into targeted atomic subtasks and normalizes vernacular terms.
        """
        normalized_query, raw_entities = self.trie.normalize_and_expand_query(user_query)
        entities = [entity_as_dict(e) for e in raw_entities]
        q_lower = user_query.lower()

        crops = [entity_get(e, "canonical_name") for e in entities if entity_get(e, "entity_type") == "crop"]
        primary_crop = crops[0] if crops else None

        has_pest_disease = any(entity_get(e, "entity_type") in ["pest", "disease", "disorder"] for e in entities)
        has_volatile_signals = any(tok in q_lower for tok in [
            "भाव", "बाजारभाव", "मंडी भाव", "market", "mandi", "price", "हवामान", "मौसम", "weather", "पाऊस", "बारिश", "rain", "forecast", "कीमत", "दाम"
        ])
        has_canonical_signals = has_pest_disease or any(tok in q_lower for tok in [
            "dosage", "dose", "औषध", "फवारणी", "खत", "प्रमाण", "नियोजन", "अंतर", "बियाणे", "spacing", "seed rate",
            "उपाय", "नियंत्रण", "रोकथाम", "इलाज", "छिड़काव", "दवाई", "दवा", "खाद", "सुंडी", "इल्ली", "मोजेक", "करपा", "झुलसा",
            "management", "control", "spray", "ipm", "pest", "disease", "treatment", "solution", "कैसे", "करावे"
        ])
        has_exploratory_signals = any(tok in q_lower for tok in [
            "why", "क्यों", "तुलना", "compare", "फायदे", "benefits", "history", "माहिती", "drone", "ड्रोन", "intercropping"
        ])

        subtasks: List[SubTask] = []

        # Compound query decomposition
        if has_volatile_signals and has_canonical_signals:
            # Task A: Volatile real-time data fetch
            subtasks.append(
                SubTask(
                    sub_query=user_query,
                    route=RouteType.VOLATILE,
                    target_crop=primary_crop,
                    intent_tag="mandi_or_weather"
                )
            )
            # Task B: Canonical agronomy lookup
            subtasks.append(
                SubTask(
                    sub_query=user_query,
                    route=RouteType.CANONICAL,
                    target_crop=primary_crop,
                    intent_tag="sop_agronomy"
                )
            )
        elif has_volatile_signals:
            subtasks.append(
                SubTask(
                    sub_query=user_query,
                    route=RouteType.VOLATILE,
                    target_crop=primary_crop,
                    intent_tag="live_feed"
                )
            )
        elif has_canonical_signals and not has_exploratory_signals:
            subtasks.append(
                SubTask(
                    sub_query=user_query,
                    route=RouteType.CANONICAL,
                    target_crop=primary_crop,
                    intent_tag="canonical_sop"
                )
            )
        elif has_exploratory_signals and not has_canonical_signals:
            subtasks.append(
                SubTask(
                    sub_query=user_query,
                    route=RouteType.EXPLORATORY,
                    target_crop=primary_crop,
                    intent_tag="exploratory_rag"
                )
            )
        else:
            # Composite Hybrid route
            subtasks.append(
                SubTask(
                    sub_query=user_query,
                    route=RouteType.HYBRID,
                    target_crop=primary_crop,
                    intent_tag="hybrid_composite"
                )
            )

        return normalized_query, subtasks, entities
