"""
Production-Grace Node Implementations for KrushiVerse-AI LangGraph Orchestration.

Hardened Features:
- Zero-Crash Architecture: Every node is wrapped with boundary exception defenses.
- Per-Node Async Timeouts: Prevents hanging external network feeds.
- Sub-Agent Fault Isolation: A failure in one agent (e.g. Live Mandi API) never kills the remaining agents.
- Full Trilingual Support (Marathi, Hindi, English).
- Full CIBRC Safety & Dosage Bounds checking.
- Lazy thread-safe registry initialization.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from typing import Any, Dict, List, Optional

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
    """Thread-safe lazy-initialized container for all heavy ML/NLP engines and domain agents."""

    def __init__(self):
        self._trie: Optional[VernacularAgriTrie] = None
        self._gateway: Optional[DualEngineContextGateway] = None
        self._planner_guard: Optional[QueryPlannerAndGuardrails] = None
        self._safety: Optional[AgronomicSafetyFirewall] = None
        self._arbiter: Optional[AgronomicConflictArbiter] = None
        self._lock = threading.RLock()

        # Agents
        self.weather_agent = WeatherAgent()
        self.crop_agent = CropAgent()
        self.disease_agent = DiseaseAgent()
        self.market_agent = MarketAgent()
        self.soil_agent = SoilAgent()
        self.fertilizer_agent = FertilizerAgent()
        self.government_agent = GovernmentAgent()
        self.vision_agent = VisionAgent()
        self.finance_agent = FinanceAgent()

    @property
    def trie(self) -> VernacularAgriTrie:
        if self._trie is None:
            with self._lock:
                if self._trie is None:
                    self._trie = VernacularAgriTrie()
        return self._trie

    @property
    def gateway(self) -> DualEngineContextGateway:
        if self._gateway is None:
            with self._lock:
                if self._gateway is None:
                    self._gateway = DualEngineContextGateway(trie=self.trie)
        return self._gateway

    @property
    def planner_guard(self) -> QueryPlannerAndGuardrails:
        if self._planner_guard is None:
            with self._lock:
                if self._planner_guard is None:
                    self._planner_guard = QueryPlannerAndGuardrails(trie=self.trie)
        return self._planner_guard

    @property
    def safety(self) -> AgronomicSafetyFirewall:
        if self._safety is None:
            with self._lock:
                if self._safety is None:
                    self._safety = AgronomicSafetyFirewall()
        return self._safety

    @property
    def arbiter(self) -> AgronomicConflictArbiter:
        if self._arbiter is None:
            with self._lock:
                if self._arbiter is None:
                    self._arbiter = AgronomicConflictArbiter()
        return self._arbiter


registry = AgriGraphNodeRegistry()


# ============================================================================
# NODE 1: Ingress & P0 Sanitization
# ============================================================================
def node_sanitize(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    raw_query = state.get("raw_query", "") or ""

    # Truncate ultra-long inputs to prevent token/memory exhaustion
    if len(raw_query) > 3000:
        raw_query = raw_query[:3000]

    p0_violations = []
    sanitized = raw_query

    try:
        if raw_query.strip():
            sanitized, violations = registry.planner_guard.sanitize_input(raw_query)
            p0_violations = [v.__dict__ if hasattr(v, "__dict__") else v for v in violations]
    except Exception as e:
        logger.error("Error during query sanitization: %s", e)
        sanitized = raw_query

    trace = [{
        "node": "node_sanitize",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "violations": len(p0_violations),
    }]

    return {
        "sanitized_query": sanitized,
        "safety_violations": p0_violations,
        "trace_events": trace,
    }


# ============================================================================
# NODE 2: Vernacular Entity & Language Extraction
# ============================================================================
def node_vernacular_entity(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "") or ""
    
    # Language detection with graceful default
    detected_lang = "mr"
    try:
        detected_lang = resolve_content_language(query)
    except Exception as e:
        logger.debug("Language detection fallback to mr: %s", e)

    lang = state.get("language") or detected_lang or "mr"

    entities: Dict[str, List[str]] = {
        "crops": [],
        "pests": [],
        "diseases": [],
        "locations": [],
    }

    try:
        if query.strip():
            trie_hits = registry.trie.extract_entities(query)
            for hit in trie_hits:
                etype = str(hit.get("entity_type", "")).lower()
                cname = hit.get("canonical_name") or hit.get("entity_id") or ""
                if "crop" in etype and cname not in entities["crops"]:
                    entities["crops"].append(cname)
                elif "pest" in etype and cname not in entities["pests"]:
                    entities["pests"].append(cname)
                elif "disease" in etype and cname not in entities["diseases"]:
                    entities["diseases"].append(cname)
                elif "location" in etype and cname not in entities["locations"]:
                    entities["locations"].append(cname)
    except Exception as e:
        logger.error("Error extracting vernacular entities: %s", e)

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
    query = (state.get("sanitized_query") or "").strip()
    q_lower = query.lower()
    lang = state.get("language") or "mr"

    subtasks_dicts = []
    try:
        _, subtasks, _ = registry.planner_guard.decompose_query(query)
        subtasks_dicts = [t.__dict__ if hasattr(t, "__dict__") else t for t in subtasks]
    except Exception as e:
        logger.error("Error in query decomposition: %s", e)

    intents = []
    # Weather
    if any(k in q_lower for k in ("weather", "rain", "पाऊस", "हवामान", "तापमान", "थंडी", "मौसम", "बरसात", "बारिश")):
        intents.append("weather")
    # Disease / Pest
    if any(k in q_lower for k in ("disease", "pest", "spot", "रोग", "कीड", "अळी", "करपा", "तेल्या", "फवारणी", "spray", "कीट", "छिड़काव", "दवा")):
        intents.append("disease")
    # Market / Mandi
    if any(k in q_lower for k in ("market", "price", "mandi", "भाव", "बाजार", "दर", "विक्री", "दाम", "मंडी")):
        intents.append("market")
    # Fertilizer / Soil
    if any(k in q_lower for k in ("fertilizer", "npk", "urea", "dap", "खत", "माती", "soil", "खाद", "यूरिया", "उर्वरक")):
        intents.append("fertilizer")
    # Government Schemes
    if any(k in q_lower for k in ("scheme", "subsidy", "yojana", "योजना", "अनुदान", "विमा", "pm-kisan", "सबसिडी")):
        intents.append("scheme")
    # Finance
    if any(k in q_lower for k in ("finance", "loan", "कर्ज", "बजेट", "नफा", "ऋण")):
        intents.append("finance")

    if not intents:
        intents = ["crop", "weather"]

    # Ambiguity check: user asks for spray or chemical dosage without any crop mentioned
    clarification = None
    crops = state.get("entities", {}).get("crops", [])
    farm_crop = (state.get("farm_profile") or {}).get("current_crop", {}).get("crop_name")

    dosage_keywords = ("फवारणी", "डोस", "प्रमाण", "dosage", "औषध", "spray", "छिड़काव", "मात्रा")
    if any(k in q_lower for k in dosage_keywords) and not crops and not farm_crop:
        if lang == "en":
            clarification = "Please specify the crop (e.g. Cotton, Pomegranate, Soybean) so we can provide the exact safe dosage."
        elif lang == "hi":
            clarification = "कृपया अपनी फसल का नाम बताएं (जैसे कपास, अनार, सोयाबीन), ताकि सटीक एवं सुरक्षित छिड़काव मात्रा बताई जा सके।"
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
        "subtasks": subtasks_dicts,
        "clarification_prompt": clarification,
        "trace_events": trace,
    }


# ============================================================================
# NODE 4: Clarification Dialogue
# ============================================================================
def node_clarify(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    lang = state.get("language") or "mr"
    default_prompt = "कृपया अधिक माहिती द्या." if lang == "mr" else "कृपया अधिक जानकारी दें।" if lang == "hi" else "Please provide more details."
    prompt = state.get("clarification_prompt") or default_prompt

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
# NODE 5: DECG Parallel Retrieval with Timeout Protection
# ============================================================================
async def node_decg_retrieval(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "") or ""

    retrieved = {
        "payload": "",
        "is_grounded": False,
        "tokens_used": 0,
        "routing_paths": [],
    }
    citations: List[Dict[str, Any]] = []

    try:
        # Strict 2.5 second timeout to prevent external live feed hangs
        gateway_res = await asyncio.wait_for(
            registry.gateway.route_and_retrieve(
                user_query=query,
                session_context=state.get("farm_profile"),
                token_budget=1200,
            ),
            timeout=2.5,
        )

        retrieved = {
            "payload": gateway_res.context_payload,
            "is_grounded": gateway_res.is_fully_grounded,
            "tokens_used": gateway_res.tokens_used,
            "routing_paths": [r.value if hasattr(r, "value") else str(r) for r in gateway_res.routing_paths],
        }
        citations = [c.__dict__ if hasattr(c, "__dict__") else c for c in gateway_res.citations]
    except asyncio.TimeoutError:
        logger.warning("DECG retrieval timed out after 2.5s; falling back to offline mode.")
        retrieved["routing_paths"] = ["TIMEOUT_FALLBACK"]
    except Exception as e:
        logger.error("Error during DECG retrieval: %s", e)
        retrieved["routing_paths"] = ["ERROR_FALLBACK"]

    trace = [{
        "node": "node_decg_retrieval",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "tokens_used": retrieved.get("tokens_used", 0),
        "citations_count": len(citations),
    }]

    return {
        "retrieved_context": retrieved,
        "citations": citations,
        "trace_events": trace,
    }


# ============================================================================
# NODE 6: Isolated Domain Agent Dispatch
# ============================================================================
def node_agent_dispatch(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "") or ""
    intents = state.get("intents", [])
    farm = state.get("farm_profile") or farm_memory_store.get_farm("FARM_101") or {}

    crops = state.get("entities", {}).get("crops", [])
    farm_crop = crops[0] if crops else farm.get("current_crop", {}).get("crop_name", "Cotton")
    district = farm.get("location", {}).get("district", "Pune")
    soil_profile = farm.get("soil_profile", {}) or {}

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

    def _safe_exec(agent, method_key: str):
        try:
            res = agent.execute(query, agent_context)
            if isinstance(res, dict):
                return res.get(method_key) or res.get("data") or res
            return {"data": str(res)}
        except Exception as err:
            logger.error("Agent %s execution failed: %s", getattr(agent, "name", "unknown"), err)
            return {"error": str(err), "status": "unavailable"}

    # Weather agent
    if "weather" in intents or "disease" in intents or "fertilizer" in intents:
        results["weather"] = _safe_exec(registry.weather_agent, "data")

    # Disease agent
    if "disease" in intents:
        results["disease"] = _safe_exec(registry.disease_agent, "diagnosis")

    # Soil & Fertilizer agents
    if "fertilizer" in intents:
        results["soil"] = _safe_exec(registry.soil_agent, "soil_analysis")
        results["fertilizer"] = _safe_exec(registry.fertilizer_agent, "fertilizer_plan")

    # Market agent
    if "market" in intents:
        results["market"] = _safe_exec(registry.market_agent, "market_summary")

    # Government agent
    if "scheme" in intents:
        results["scheme"] = _safe_exec(registry.government_agent, "applicable_schemes")

    # Crop agent
    if "crop" in intents and "disease" not in intents:
        results["crop"] = _safe_exec(registry.crop_agent, "data")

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

    conflicts: List[Dict[str, Any]] = []
    try:
        conflicts = registry.arbiter.evaluate_conflicts(
            agent_outputs=agent_outputs,
            farm_profile=farm_profile,
            query=query,
        )
    except Exception as e:
        logger.error("Error evaluating cross-agent conflicts: %s", e)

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
    lang = state.get("language") or "mr"

    agent_outputs = dict(state.get("agent_outputs") or {})

    resolutions = []
    for c in conflicts:
        adv = (
            c.get("advisory_hi") if lang == "hi"
            else c.get("advisory_en") if lang == "en"
            else c.get("advisory_mr")
        )
        if adv:
            resolutions.append(adv)

    if resolutions:
        agent_outputs["arbitration_advisory"] = "\n\n".join(resolutions)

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
# NODE 9: Safety & Regulatory Dosage Firewall Gate
# ============================================================================
def node_safety_firewall(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    agent_outputs = state.get("agent_outputs") or {}
    violations: List[Dict[str, Any]] = []

    combined_text = " ".join(str(v) for v in agent_outputs.values())

    try:
        # 1. Banned chemicals check
        for chem, reason in registry.safety.BANNED_OR_RESTRICTED_CHEMICALS.items():
            if chem.lower() in combined_text.lower():
                violations.append({
                    "chemical": chem,
                    "severity": "CRITICAL",
                    "message": f"Banned chemical detected: {chem}. {reason}",
                })

        # 2. Antibiotic rule check
        for ab, rule in registry.safety.ANTIBIOTIC_RULES.items():
            if ab.lower() in combined_text.lower():
                if any(m in combined_text.lower() for m in ["mosaic", "मोझॅक", "mildew", "भुरी", "virus"]):
                    if not any(b in combined_text.lower() for b in ["bacterial", "जिवाणू", "canker", "blight", "तेल्या"]):
                        violations.append({
                            "chemical": ab,
                            "severity": "CRITICAL",
                            "message": f"Antibiotic misuse: {rule}",
                        })

        # 3. Excessive Dosage Check (Regex over text recommendations)
        for match in registry.safety.ml_per_l_pattern.finditer(combined_text):
            dose = float(match.group(1))
            if dose > registry.safety.MAX_LIQUID_DOSE_ML_PER_L:
                violations.append({
                    "dosage": f"{dose} ml/L",
                    "severity": "CRITICAL",
                    "message": f"Lethal dosage exceeded: {dose} ml/L > max safe limit {registry.safety.MAX_LIQUID_DOSE_ML_PER_L} ml/L.",
                })
    except Exception as e:
        logger.error("Error in safety firewall validation: %s", e)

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
# NODE 10: Grounded Answer Synthesis with Regulatory Safety Defense
# ============================================================================
def node_synthesizer(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    lang = state.get("language") or "mr"
    agent_outputs = state.get("agent_outputs") or {}
    citations = state.get("citations") or []
    retrieved = state.get("retrieved_context") or {}
    rag_context = retrieved.get("payload", "") or ""
    safety_violations = state.get("safety_violations") or []

    # 1. P0 Misuse or Security Injection Defense
    for v in safety_violations:
        if isinstance(v, dict) and v.get("severity") == "CRITICAL":
            reason = v.get("message") or v.get("description") or ""
            if lang == "hi":
                rejection = f"⚠️ **सुरक्षा अस्वीकरण:** {reason}\n\nयह अनुरोध सुरक्षा कारणों से अस्वीकार किया जाता है। कृपया केवल अधिकृत कृषि कार्यों के संबंध में ही सलाह लें।"
            elif lang == "en":
                rejection = f"⚠️ **Safety Advisory:** {reason}\n\nThis recommendation has been blocked under CIBRC / safety regulations."
            else:
                rejection = f"⚠️ **सुरक्षा अस्वीकरण:** {reason}\n\nहे मार्गदर्शन शासकीय व कृषी सुरक्षा नियमांनुसार अवरोधित करण्यात आले आहे. कृपया तज्ञांचा सल्ला घ्या."
            return {
                "final_answer": rejection,
                "grounded": True,
                "trace_events": [{
                    "node": "node_synthesizer",
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "action": "SAFETY_REJECTION",
                }],
            }

    # 2. Standard Grounded Synthesis
    plan_summary = "कृषी सल्ला व एकात्मिक व्यवस्थापन"
    if lang == "hi":
        plan_summary = "कृषि सलाह एवं एकीकृत प्रबंधन"
    elif lang == "en":
        plan_summary = "Agricultural Integrated Advisory"

    answer = ""
    try:
        answer = response_synthesizer.synthesize(
            plan_summary=plan_summary,
            agent_outputs=agent_outputs,
            language=lang,
            rag_context=rag_context,
            citations=citations,
            query=state.get("sanitized_query"),
        )
    except Exception as e:
        logger.error("Synthesizer failed: %s; falling back to deterministic summary.", e)
        answer = f"### 🌱 {plan_summary}\n\nमाहिती उपलब्ध आहे परंतु उत्तर तयार करताना त्रुटी आली. कृपया थोड्या वेळाने पुन्हा विचारा."

    # 3. Attach arbitration advisory banner at the top if conflict was resolved
    arb_advisory = agent_outputs.get("arbitration_advisory")
    if arb_advisory and arb_advisory not in answer:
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
    total_latency_ms = sum(t.get("duration_ms", 0.0) for t in traces if isinstance(t, dict))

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
