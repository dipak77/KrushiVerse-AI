"""
Node Implementations for KrushiVerse-AI LangGraph Orchestration.

Wires DECG 2.0 (Dual-Engine Context Gateway), Vernacular AgriTrie,
Specialized Domain Agents, Agronomic Conflict Arbiter, Safety Firewall,
and Regional Synthesizer into decoupled, testable graph nodes.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List

from core.agents.langgraph_orchestrator.arbitration import AgronomicConflictArbiter
from core.agents.langgraph_orchestrator.state import AgriState
from core.gateway.decg.gateway import DualEngineContextGateway
from core.gateway.decg.lang_detect import resolve_content_language
from core.gateway.decg.query_planner import QueryPlannerAndGuardrails
from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
from core.gateway.decg.vernacular_trie import VernacularAgriTrie
from products.farmer.agents.crop_agent import CropAgent
from products.farmer.agents.disease_agent import DiseaseAgent
from products.farmer.agents.fertilizer_agent import FertilizerAgent
from products.farmer.agents.finance_agent import FinanceAgent
from products.farmer.agents.government_agent import GovernmentAgent
from products.farmer.agents.market_agent import MarketAgent
from products.farmer.agents.soil_agent import SoilAgent
from products.farmer.agents.vision_agent import VisionAgent
from products.farmer.agents.weather_agent import WeatherAgent
from products.farmer.config import settings
from products.farmer.llm.generator import response_synthesizer
from products.farmer.memory.farm_memory import farm_memory_store

logger = logging.getLogger("LangGraphNodes")


class AgriGraphNodeRegistry:
    """Singleton holding initialized models and engines for fast graph node execution."""

    def __init__(self):
        self.trie = VernacularAgriTrie()
        self.gateway = DualEngineContextGateway(trie=self.trie)
        self.planner_guard = QueryPlannerAndGuardrails(trie=self.trie)
        self.safety = AgronomicSafetyFirewall()
        self.arbiter = AgronomicConflictArbiter()

        # Domain Agents
        self.weather_agent = WeatherAgent()
        self.crop_agent = CropAgent()
        self.disease_agent = DiseaseAgent()
        self.market_agent = MarketAgent()
        self.soil_agent = SoilAgent()
        self.fertilizer_agent = FertilizerAgent()
        self.government_agent = GovernmentAgent()
        self.vision_agent = VisionAgent()
        self.finance_agent = FinanceAgent()


registry = AgriGraphNodeRegistry()


# ============================================================================
# NODE 1: Ingress & P0 Sanitization
# ============================================================================
def node_sanitize(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    raw_query = state.get("raw_query", "")
    sanitized, p0_violations = registry.planner_guard.sanitize_input(raw_query)

    trace = [{
        "node": "node_sanitize",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "violations": len(p0_violations),
    }]

    return {
        "sanitized_query": sanitized,
        "safety_violations": [v.__dict__ if hasattr(v, "__dict__") else v for v in p0_violations],
        "trace_events": trace,
    }


# ============================================================================
# NODE 2: Vernacular Entity & Language Extraction
# ============================================================================
def node_vernacular_entity(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "")
    detected_lang = resolve_content_language(query)
    lang = state.get("language") or detected_lang or "mr"

    trie_hits = registry.trie.extract_entities(query)
    entities: Dict[str, List[str]] = {
        "crops": [],
        "pests": [],
        "diseases": [],
        "locations": [],
    }
    for hit in trie_hits:
        etype = str(hit.get("entity_type", "")).lower()
        cname = hit.get("canonical_name") or hit.get("entity_id") or ""
        if "crop" in etype:
            entities["crops"].append(cname)
        elif "pest" in etype:
            entities["pests"].append(cname)
        elif "disease" in etype:
            entities["diseases"].append(cname)
        elif "location" in etype:
            entities["locations"].append(cname)

    trace = [{
        "node": "node_vernacular_entity",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "language": lang,
        "entities_found": {k: len(v) for k, v in entities.items()},
    }]

    return {
        "language": lang,
        "entities": entities,
        "trace_events": trace,
    }


# ============================================================================
# NODE 3: Intent Classification & Query Decomposition
# ============================================================================
def node_intent_decompose(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "")
    _, subtasks, _ = registry.planner_guard.decompose_query(query)

    intents = []
    q_lower = query.lower()

    if any(k in q_lower for k in ("weather", "rain", "पाऊस", "हवामान", "तापमान", "थंडी")):
        intents.append("weather")
    if any(k in q_lower for k in ("disease", "pest", "spot", "रोग", "कीड", "अळी", "करपा", "तेल्या", "फवारणी", "spray")):
        intents.append("disease")
    if any(k in q_lower for k in ("market", "price", "mandi", "भाव", "बाजार", "दर", "विक्री")):
        intents.append("market")
    if any(k in q_lower for k in ("fertilizer", "npk", "urea", "dap", "खत", "माती", "soil")):
        intents.append("fertilizer")
    if any(k in q_lower for k in ("scheme", "subsidy", "yojana", "योजना", "अनुदान", "विमा", "pm-kisan")):
        intents.append("scheme")
    if any(k in q_lower for k in ("finance", "loan", "कर्ज", "बजेट", "नफा")):
        intents.append("finance")

    # Fallback to general advisory if no specific keyword matched
    if not intents:
        intents = ["crop", "weather"]

    # Ambiguity check: User asks for chemical dosage without specifying crop
    clarification = None
    crops = state.get("entities", {}).get("crops", [])
    farm_crop = (state.get("farm_profile") or {}).get("current_crop", {}).get("crop_name")

    dosage_keywords = ("फवारणी", "डोस", "प्रमाण", "dosage", "औषध", "spray")
    if any(k in q_lower for k in dosage_keywords) and not crops and not farm_crop:
        if state.get("language") == "en":
            clarification = "Please specify the crop (e.g. Cotton, Pomegranate, Soybean) so we can provide the exact safe dosage."
        else:
            clarification = "कृपया आपल्या पिकाचे नाव सांगा (उदा. कापूस, डाळिंब, सोयाबीन), जेणेकरून अचूक व सुरक्षित फवारणी प्रमाण देता येईल."

    trace = [{
        "node": "node_intent_decompose",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "intents": intents,
        "needs_clarification": bool(clarification),
    }]

    return {
        "intents": intents,
        "subtasks": [t.__dict__ if hasattr(t, "__dict__") else t for t in subtasks],
        "clarification_prompt": clarification,
        "trace_events": trace,
    }


# ============================================================================
# NODE 4: Clarification Generator
# ============================================================================
def node_clarify(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    prompt = state.get("clarification_prompt") or "कृपया अधिक माहिती द्या."
    trace = [{
        "node": "node_clarify",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }]
    return {
        "final_answer": prompt,
        "grounded": True,
        "trace_events": trace,
    }


# ============================================================================
# NODE 5: DECG Parallel Retrieval (Alpha + Beta + Gamma)
# ============================================================================
async def node_decg_retrieval(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "")

    gateway_res = await registry.gateway.route_and_retrieve(
        user_query=query,
        session_context=state.get("farm_profile"),
        token_budget=1200,
    )

    retrieved = {
        "payload": gateway_res.context_payload,
        "is_grounded": gateway_res.is_fully_grounded,
        "tokens_used": gateway_res.tokens_used,
        "routing_paths": [r.value if hasattr(r, "value") else str(r) for r in gateway_res.routing_paths],
    }

    trace = [{
        "node": "node_decg_retrieval",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "tokens_used": gateway_res.tokens_used,
        "citations_count": len(gateway_res.citations),
    }]

    return {
        "retrieved_context": retrieved,
        "citations": [c.__dict__ if hasattr(c, "__dict__") else c for c in gateway_res.citations],
        "trace_events": trace,
    }


# ============================================================================
# NODE 6: Domain Agent Dispatch
# ============================================================================
def node_agent_dispatch(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "")
    intents = state.get("intents", [])
    farm = state.get("farm_profile") or farm_memory_store.get_farm("FARM_101") or {}

    crops = state.get("entities", {}).get("crops", [])
    farm_crop = crops[0] if crops else farm.get("current_crop", {}).get("crop_name", "Cotton")
    district = farm.get("location", {}).get("district", "Pune")
    soil_profile = farm.get("soil_profile", {})

    agent_context = {
        "query": query,
        "crop": farm_crop,
        "location": district,
        "district": district,
        "acreage": farm.get("land_area_acres", 2.0),
        "soil_card_text": (
            f"pH: {soil_profile.get('pH', 7.2)}, "
            f"Nitrogen: {soil_profile.get('nitrogen_kg_ha', 180)} kg/ha, "
            f"Phosphorus: {soil_profile.get('phosphorus_kg_ha', 22)} kg/ha, "
            f"Potassium: {soil_profile.get('potassium_kg_ha', 280)} kg/ha"
        ),
        "rag_context": (state.get("retrieved_context") or {}).get("payload", ""),
        "rag_citations": state.get("citations", []),
    }

    results: Dict[str, Any] = {}

    # Always fetch weather if disease or fertilizer is requested to evaluate spray viability
    if "weather" in intents or "disease" in intents or "fertilizer" in intents:
        results["weather"] = registry.weather_agent.execute(query, agent_context).get("data", {})

    if "disease" in intents:
        results["disease"] = registry.disease_agent.execute(query, agent_context).get("diagnosis", {})

    if "fertilizer" in intents:
        results["soil"] = registry.soil_agent.execute(query, agent_context).get("soil_analysis", {})
        results["fertilizer"] = registry.fertilizer_agent.execute(query, agent_context).get("fertilizer_plan", {})

    if "market" in intents:
        results["market"] = registry.market_agent.execute(query, agent_context).get("market_summary", {})

    if "scheme" in intents:
        results["scheme"] = registry.government_agent.execute(query, agent_context).get("applicable_schemes", {})

    if "crop" in intents and "disease" not in intents:
        results["crop"] = registry.crop_agent.execute(query, agent_context).get("data", {})

    trace = [{
        "node": "node_agent_dispatch",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "agents_fired": list(results.keys()),
    }]

    return {
        "agent_outputs": results,
        "trace_events": trace,
    }


# ============================================================================
# NODE 7: Cross-Agent Conflict Arbiter
# ============================================================================
def node_conflict_arbiter(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    agent_outputs = state.get("agent_outputs") or {}
    farm_profile = state.get("farm_profile") or {}
    query = state.get("sanitized_query") or ""

    conflicts = registry.arbiter.evaluate_conflicts(
        agent_outputs=agent_outputs,
        farm_profile=farm_profile,
        query=query,
    )

    trace = [{
        "node": "node_conflict_arbiter",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "conflicts_found": len(conflicts),
    }]

    return {
        "conflicts": conflicts,
        "trace_events": trace,
    }


# ============================================================================
# NODE 8: Constraint Loop (Adjusts outputs based on conflict resolutions)
# ============================================================================
def node_constraint_loop(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    conflicts = state.get("conflicts") or []
    hop_count = state.get("hop_count", 0) + 1
    lang = state.get("language", "mr")

    agent_outputs = dict(state.get("agent_outputs") or {})

    # Inject resolution advisories directly into agent_outputs
    resolutions = []
    for c in conflicts:
        adv = c.get("advisory_mr") if lang == "mr" else c.get("advisory_en")
        resolutions.append(adv)

    agent_outputs["arbitration_advisory"] = "\n\n".join(filter(None, resolutions))

    trace = [{
        "node": "node_constraint_loop",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "hop_count": hop_count,
    }]

    return {
        "agent_outputs": agent_outputs,
        "hop_count": hop_count,
        "trace_events": trace,
    }


# ============================================================================
# NODE 9: Safety & Regulatory Firewall Gate
# ============================================================================
def node_safety_firewall(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    agent_outputs = state.get("agent_outputs") or {}

    # Inspect all textual agent recommendations for CIBRC chemical restrictions
    combined_text = " ".join(str(v) for v in agent_outputs.values())
    violations = []

    # Check against known banned substances
    banned = ["monocrotophos", "phorate", "endosulfan", "paraquat", "carbofuran"]
    for b in banned:
        if b in combined_text.lower():
            violations.append({
                "chemical": b,
                "severity": "CRITICAL",
                "message": f"Banned chemical detected: {b}. CIBRC prohibits usage.",
            })

    trace = [{
        "node": "node_safety_firewall",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "violations": len(violations),
    }]

    return {
        "safety_violations": violations,
        "trace_events": trace,
    }


# ============================================================================
# NODE 10: Grounded Answer Synthesis
# ============================================================================
def node_synthesizer(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    lang = state.get("language", "mr")
    agent_outputs = state.get("agent_outputs") or {}
    citations = state.get("citations") or []
    retrieved = state.get("retrieved_context") or {}
    rag_context = retrieved.get("payload", "")

    plan_summary = "कृषी सल्ला व एकात्मिक व्यवस्थापन"
    if lang == "en":
        plan_summary = "Agricultural Integrated Advisory"

    answer = response_synthesizer.synthesize(
        plan_summary=plan_summary,
        agent_outputs=agent_outputs,
        language=lang,
        rag_context=rag_context,
        citations=citations,
        query=state.get("sanitized_query"),
    )

    # Append any cross-agent conflict resolution banner to top of answer
    arb_advisory = agent_outputs.get("arbitration_advisory")
    if arb_advisory:
        answer = f"{arb_advisory}\n\n{answer}"

    trace = [{
        "node": "node_synthesizer",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "answer_len": len(answer),
    }]

    return {
        "final_answer": answer,
        "grounded": bool(citations or agent_outputs),
        "trace_events": trace,
    }


# ============================================================================
# NODE 11: Telemetry & Observability Audit
# ============================================================================
def node_telemetry_audit(state: AgriState) -> Dict[str, Any]:
    traces = state.get("trace_events") or []
    total_latency_ms = sum(t.get("duration_ms", 0.0) for t in traces)

    try:
        from core.observability.graph_tracer import record_graph_trace
        record_graph_trace(
            session_id=state.get("session_id", "ANON"),
            query=state.get("raw_query", ""),
            traces=traces,
            total_latency_ms=total_latency_ms,
            grounded=state.get("grounded", False),
            conflicts=len(state.get("conflicts", [])),
            violations=len(state.get("safety_violations", [])),
        )
    except Exception as e:
        logger.debug("Failed to record graph telemetry: %s", e)

    return {
        "latency_ms": round(total_latency_ms, 2),
    }
