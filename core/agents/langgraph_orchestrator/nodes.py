"""
Production-Grade Node Implementations for KrushiVerse-AI LangGraph Orchestration.

Architectural Guarantees:
1. Multi-Turn Clarification via LangGraph interrupt(): Pauses node execution, resumes with farmer reply.
2. Structured Specialist Tools via Send() map-reduce with parallel execution.
3. Delta-only state returns: All 12 nodes emit deltas; Annotated reducers handle accumulation.
4. Fail-closed safety: Pre-synthesis and post-synthesis (node_output_guard) firewalls.
5. Structured grounding verification via structured_numeral_allowlist.
6. Strict elimination of demo-farm agronomic bleed (unknown farms return {farm_id, known: False}).
"""

from __future__ import annotations

import asyncio
import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from langgraph.types import interrupt
from langgraph.runtime import Runtime

from core.agents.langgraph_orchestrator.arbitration import AgronomicConflictArbiter
from core.agents.langgraph_orchestrator.state import (
    RESET_LIST,
    AgriState,
    GraphRunContext,
    ClarificationContext,
    DecgInput,
    RequestOptions,
    ToolWorkerInput,
    TreatmentAction,
)
from core.agents.langgraph_orchestrator.tools.base import run_tool
from core.gateway.decg.gateway import DualEngineContextGateway
from core.gateway.decg.lang_detect import resolve_content_language
from core.gateway.decg.query_planner import QueryPlannerAndGuardrails
from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
from core.gateway.decg.safety_policy import BACTERIAL_CONTEXT_TOKENS, CIBRC_BANNED_CHEMICALS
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


_BACTERIAL_CONTEXT_MARKERS = (
    "bacterial", "जिवाणू", "जीवाणु", "तेल्या", "telya", "canker",
)


def _is_bacterial_context(state: AgriState) -> bool:
    """Whether the turn concerns a bacterial pathogen (prod-grace: antibiotic
    advice is legitimate for bacterial disease — the firewall must not block
    streptocycline for डाळिंब तेल्या while still blocking it for भुरी/virus).

    Signals: query text, extracted disease entities, and the disease agent's
    diagnosis/output text.
    """
    parts: list[str] = [str(state.get("sanitized_query") or state.get("raw_query") or "")]
    entities = state.get("entities") or {}
    for key in ("diseases", "pests", "crops"):
        for v in entities.get(key) or []:
            parts.append(str(v))
    outputs = state.get("agent_outputs") or {}
    disease = outputs.get("disease")
    if isinstance(disease, dict):
        for key in ("disease_identified_en", "disease_identified_mr", "disease_identified_hi",
                    "diagnosis", "recommendation", "recommendations", "chemical_treatment"):
            val = disease.get(key)
            if val:
                parts.append(str(val) if not isinstance(val, dict) else " ".join(str(x) for x in val.values()))
    elif disease:
        parts.append(str(disease))
    blob = " ".join(parts).lower()
    return any(m in blob for m in _BACTERIAL_CONTEXT_MARKERS)

_NUM_RE = re.compile(r"[0-9०-९]+(?:[.,][0-9०-९]+)?")


def _walk_structured(obj: Any, *, skip_keys=("content", "text", "payload", "recommendations", "warning_prose")):
    """Yield JSON scalars from dict/list, skipping free-text blob keys."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in skip_keys:
                continue
            yield from _walk_structured(v, skip_keys=skip_keys)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _walk_structured(v, skip_keys=skip_keys)
    elif isinstance(obj, (int, float)):
        yield str(obj)
    elif isinstance(obj, str):
        yield obj


def structured_numeral_allowlist(
    tool_data: List[dict],
    actions: List[dict],
    citations: List[dict],
    context_text: str = "",
) -> set[str]:
    """
    Allowlist of numeral tokens that may appear in a grounded answer.
    Built only from structured tool data, actions fields, citation IDs/titles,
    and retrieved context text.
    """
    blobs = []
    for obj in (*tool_data, *actions, *citations):
        blobs.extend(_walk_structured(obj))
    found: set[str] = set()
    for b in blobs:
        found.update(_NUM_RE.findall(b))
    if context_text:
        found.update(_NUM_RE.findall(context_text))
    # Citation enumeration indices (1, 2, ...) rendered in the sources footer
    for i in range(1, len(citations) + 1):
        found.add(str(i))
    return found


def numerals_grounded(answer: str, allowlist: set[str]) -> bool:
    """Returns True if every numeral token in the answer is present in the allowlist."""
    found = set(_NUM_RE.findall(answer or ""))
    return found <= allowlist


class AgriGraphNodeRegistry:
    """Thread-safe lazy-initialized container for heavy engines and domain agents."""

    def __init__(self):
        self._trie: Optional[VernacularAgriTrie] = None
        self._gateway: Optional[DualEngineContextGateway] = None
        self._planner_guard: Optional[QueryPlannerAndGuardrails] = None
        self._safety: Optional[AgronomicSafetyFirewall] = None
        self._lock = threading.RLock()

        # Domain Agents for mock compatibility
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


registry = AgriGraphNodeRegistry()
arbiter = AgronomicConflictArbiter()


# ============================================================================
# NODE 0: Turn Reset (Cleanses ephemeral channels while preserving durable session)
# ============================================================================
def node_turn_reset(state: AgriState) -> Dict[str, Any]:
    """Resets ephemeral channels for a new conversational turn."""
    n = int(state.get("turn_counter") or 0) + 1
    raw = state.get("raw_query") or ""
    return {
        "turn_counter": n,
        "turn_id": n,
        "sanitized_query": raw,
        "entities": {},
        "intents": [],
        "subtasks": [],
        "selected_tools": [],
        "retrieved_context": {},
        "agent_outputs": {"__reset__": True},
        "conflicts": [],
        "clarification_prompt": None,
        "replan_count": 0,
        "max_replans": 2,
        "hop_count": 0,
        "max_hops": 3,
        "final_answer": "",
        "grounded": False,
        "neural_used": False,
        "evidence_class": "unavailable",
        "execution_status": "SUCCESS",
        "latency_ms": 0.0,
        "extra_metadata": {},
        "image_bytes_present": state.get("image_bytes_present", False),
        "citations": RESET_LIST,
        "actions": RESET_LIST,
        "safety_violations": RESET_LIST,
        "trace_events": RESET_LIST,
        "evidence_used": RESET_LIST,
    }


# ============================================================================
# NODE 1: Ingress & P0 Sanitization
# ============================================================================
def node_sanitize(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    raw_query = state.get("raw_query", "") or ""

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
        p0_violations.append({
            "code": "SANITIZER_EXCEPTION",
            "severity": "CRITICAL",
            "description": f"Sanitization failed: {e}",
        })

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

    detected_lang = "mr"
    try:
        if query.strip():
            detected_lang = resolve_content_language(query)
    except Exception as e:
        logger.warning("Language detection failed, defaulting to 'mr': %s", e)

    state_lang = state.get("language")
    final_lang = state_lang if state_lang in ("mr", "hi", "en") else detected_lang

    entities = {"crops": [], "pests": [], "chemicals": [], "locations": []}
    try:
        if query.strip():
            raw_ents = registry.trie.extract_entities(query)
            if isinstance(raw_ents, list):
                for e in raw_ents:
                    if isinstance(e, dict):
                        etype = e.get("entity_type", "")
                        cname = e.get("canonical_name") or e.get("term") or e.get("entity_id")
                        if not cname:
                            continue
                        clean_name = str(cname).split(" / ")[0].strip()
                        if etype == "crop":
                            if clean_name not in entities["crops"]:
                                entities["crops"].append(clean_name)
                        elif etype in ("pest", "disease"):
                            if clean_name not in entities["pests"]:
                                entities["pests"].append(clean_name)
                        elif etype == "chemical":
                            if clean_name not in entities["chemicals"]:
                                entities["chemicals"].append(clean_name)
                        elif etype == "location":
                            if clean_name not in entities["locations"]:
                                entities["locations"].append(clean_name)
            elif isinstance(raw_ents, dict):
                entities = dict(raw_ents)
    except Exception as e:
        logger.error("Trie entity extraction failed: %s", e)

    trace = [{
        "node": "node_vernacular_entity",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "language": final_lang,
        "entities_count": sum(len(v) for v in entities.values()),
    }]

    return {
        "language": final_lang,
        "entities": entities,
        "trace_events": trace,
    }


# ============================================================================
# NODE 3: Intent Decomposition
# ============================================================================
def node_intent_decompose(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    query = state.get("sanitized_query", "") or ""
    entities = state.get("entities", {}) or {}
    farm = state.get("farm_profile") or {"known": False}

    subtasks = []
    try:
        if query.strip():
            dec_res = registry.planner_guard.decompose_query(query)
            if isinstance(dec_res, tuple) and len(dec_res) >= 2:
                subtasks = dec_res[1]
            elif isinstance(dec_res, list):
                subtasks = dec_res
    except Exception as e:
        logger.warning("Intent decomposition fallback: %s", e)

    from core.agents.langgraph_orchestrator.planner_node import decide_planner
    options = state.get("options") or {}
    pending = state.get("pending_clarification")

    decision = decide_planner(query, entities, farm, options, pending)

    trace = [{
        "node": "node_intent_decompose",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "intents": decision.intents,
        "selected_tools": decision.selected_tools,
        "subtasks_count": len(subtasks),
    }]

    res = {
        "intents": decision.intents,
        "subtasks": subtasks,
        "selected_tools": decision.selected_tools,
        "extra_metadata": {
            **(state.get("extra_metadata") or {}),
            "retrieve_only": decision.retrieve_only,
            "need_clarification": decision.need_clarification,
            "clarification_type": decision.clarification_type,
            "decg_route_hint": decision.decg_route_hint,
        },
        "trace_events": trace,
    }

    if pending:
        # Clear pending clarification on reply turn
        res["pending_clarification"] = None
        res["clarification_prompt"] = None
        if "crop" not in res["intents"]:
            res["intents"].append("crop")
        if "disease" not in res["intents"] and any(w in str(pending).lower() for w in ["औषध", "रोग", "कीड", "disease"]):
            res["intents"].append("disease")
    elif decision.need_clarification:
        lang = state.get("language") or "mr"
        if decision.clarification_type == "MISSING_CROP":
            prompt = "कृपया आपल्या पिकाचे नाव सांगा (उदा. कापूस, सोयाबीन, डाळिंब), जेणेकरून अचूक सल्ला देता येईल." if lang == "mr" else "कृपया अपनी फसल का नाम बताएं (जैसे कपास, सोयाबीन, अनार)।"
        elif decision.clarification_type == "MISSING_LOCATION":
            prompt = "कृपया आपला जिल्हा सांगा (उदा. पुणे, सोलापूर, लातूर, नाशिक, अकोला), जेणेकरून हवामानाचा अचूक अंदाज सांगता येईल." if lang == "mr" else "कृपया अपना जिला बताएं (जैसे पुणे, सोलापुर, लातूर, नाशिक, अकोला)।"
        else:
            prompt = "कृपया अधिक माहिती द्या." if lang == "mr" else "कृपया अधिक विवरण प्रदान करें।"
        if lang == "en":
            prompt = {"MISSING_CROP": "Please provide your crop name so I can give relevant guidance.",
                      "MISSING_LOCATION": "Please provide your city or district for a local forecast."}.get(decision.clarification_type, "Please provide more details.")
        res["clarification_prompt"] = prompt

    return res


# ============================================================================
# NODE 4: Human-in-the-Loop Clarification (via interrupt())
# ============================================================================
def node_clarify(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    prompt = state.get("clarification_prompt") or "कृपया पिकाचे नाव सांगा."
    extra = state.get("extra_metadata") or {}
    c_type = extra.get("clarification_type") or "MISSING_CROP"

    reply = None
    try:
        reply = interrupt({
            "question": prompt,
            "type": c_type,
            "raw_query": state.get("raw_query", ""),
        })
    except (RuntimeError, ValueError) as e:
        logger.debug("interrupt() called outside active graph loop: %s", e)
        reply = None

    if reply:
        reply_str = str(reply).strip()
        entities = dict(state.get("entities") or {})
        if c_type == "MISSING_CROP":
            crops = list(entities.get("crops") or [])
            if reply_str and reply_str not in crops:
                crops.append(reply_str)
            entities["crops"] = crops
        elif c_type == "MISSING_LOCATION":
            entities["locations"] = [reply_str]

        sanitized = f"{state.get('sanitized_query', '')} {reply_str}".strip()
        return {
            "entities": entities,
            "sanitized_query": sanitized,
            "pending_clarification": None,
            "clarification_prompt": None,
            "trace_events": [{
                "node": "node_clarify",
                "action": "RESUMED_FROM_INTERRUPT",
                "reply": reply_str,
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            }],
        }

    # First turn: record pending clarification context and pause
    pending = {
        "is_pending": True,
        "clarification_type": c_type,
        "original_query": state.get("raw_query") or state.get("sanitized_query") or "",
        "turn_id": state.get("turn_id", 1),
    }

    return {
        "pending_clarification": pending,
        "final_answer": prompt,
        "execution_status": "CLARIFICATION",
        "grounded": False,
        "trace_events": [{
            "node": "node_clarify",
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            "clarification_type": c_type,
        }],
    }


# ============================================================================
# NODE 5: DECG 2.0 Parallel RAG Retrieval
# ============================================================================
async def node_decg_retrieval(state_or_input: Any) -> Dict[str, Any]:
    t0 = time.perf_counter()
    if isinstance(state_or_input, dict) and "sanitized_query" in state_or_input:
        query = state_or_input.get("sanitized_query", "") or ""
        lang = state_or_input.get("language") or "mr"
        enable_web = state_or_input.get("enable_web", True)
        deadline = state_or_input.get("deadline_monotonic")
        route_hint = state_or_input.get("decg_route_hint")
    else:
        query = state_or_input.get("sanitized_query", "") or ""
        lang = state_or_input.get("language") or "mr"
        opts = state_or_input.get("options") or {}
        enable_web = opts.get("enable_web", True)
        deadline = opts.get("deadline_monotonic")
        route_hint = (state_or_input.get("extra_metadata") or {}).get("decg_route_hint")

    retrieved = {}
    citations = []

    timeout = 2.5
    if deadline is not None:
        rem = deadline - time.monotonic() - 0.2
        timeout = max(0.5, min(2.5, rem))

    try:
        if query.strip():
            gw_res = await asyncio.wait_for(
                registry.gateway.route_and_retrieve(
                    user_query=query,
                    session_context={"language": lang, "route_type": route_hint},
                    token_budget=1200,
                ),
                timeout=timeout,
            )

            docs = getattr(gw_res, "context_payload", []) if hasattr(gw_res, "context_payload") else (gw_res if isinstance(gw_res, list) else [])

            ql = query.lower()
            is_variety = any(k in ql for k in ("variety", "varieties", "hybrid", "drought", "tolerant", "tolerance", "research", "findings", "cultivar", "seed", "वाण", "किस्म", "दुष्काळ"))
            is_disease = any(k in ql for k in ("disease", "pest", "spot", "blight", "virus", "bollworm", "रोग", "कीड", "अळी"))
            if is_variety and not is_disease:
                bad_terms = ("bollworm", "leaf reddening", "mosaic virus", "blight", "pest", "रोग", "कीड", "अळी")
                docs = [d for d in docs if not any(bt in getattr(d, "title", "").lower() for bt in bad_terms)]

            citations = [
                {
                    "id": d.id,
                    "title": d.title,
                    "source": getattr(d, "metadata", {}).get("source", d.source_type),
                    "score": round(d.score, 3),
                    "is_live": getattr(d, "is_live", False),
                    "source_type": getattr(d, "source_type", "kb"),
                }
                for d in docs
            ]

            payload_text = "\n\n".join(f"[{d.title}] {d.content}" for d in docs)
            retrieved = {
                "count": len(docs),
                "payload": payload_text,
                "routing_paths": [d.source_type for d in docs],
            }
    except asyncio.TimeoutError:
        logger.warning("DECG retrieval timed out after %.2fs", timeout)
        retrieved = {"count": 0, "payload": "", "status": "timeout"}
    except Exception as e:
        logger.error("DECG retrieval failed: %s", e)
        retrieved = {"count": 0, "payload": "", "error": str(e)}

    trace = [{
        "node": "node_decg_retrieval",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "docs_retrieved": len(citations),
    }]

    return {
        "retrieved_context": retrieved,
        "citations": citations,
        "trace_events": trace,
    }


# ============================================================================
# NODE 6A: Specialist Tool Worker (Invoked via Send())
# ============================================================================
async def node_tool_worker(inp: ToolWorkerInput, runtime: Runtime[GraphRunContext] = None) -> Dict[str, Any]:
    """Worker node executing an individual specialist tool via Send()."""
    t0 = time.perf_counter()
    tool_name = inp.get("tool", "unknown")
    if runtime is not None and runtime.context:
        inp = {**inp, "image_bytes": runtime.context.get("image_bytes")}
    result = await run_tool(inp)

    dumped_actions = [a.model_dump() if hasattr(a, "model_dump") else dict(a) for a in result.actions]

    trace = [{
        "node": "node_tool_worker",
        "tool": tool_name,
        "status": result.status,
        "actions_emitted": len(dumped_actions),
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }]

    return {
        "agent_outputs": {tool_name: result.model_dump() if hasattr(result, "model_dump") else dict(result)},
        "actions": dumped_actions,
        "citations": result.citations,
        "evidence_used": [{"tool": tool_name, "evidence_class": result.evidence_class}],
        "trace_events": trace,
    }


# ============================================================================
# NODE 6B: Join Tools Fan-In Node
# ============================================================================
def node_join_tools(state: AgriState) -> Dict[str, Any]:
    """Convergence barrier node for tool workers and DECG retrieval."""
    return {
        "trace_events": [{
            "node": "node_join_tools",
            "active_tools": list((state.get("agent_outputs") or {}).keys()),
            "actions_count": len(state.get("actions") or []),
        }]
    }


# ============================================================================
# NODE 6C: Legacy Direct Dispatch (Backwards Compatibility)
# ============================================================================
async def node_agent_dispatch(state: AgriState) -> Dict[str, Any]:
    """Legacy direct dispatch running specialists in parallel."""
    t0 = time.perf_counter()
    selected = state.get("selected_tools") or state.get("intents") or []
    opts = state.get("options") or {}
    farm = state.get("farm_profile") or {"known": False}

    tasks = []
    for tool_name in selected:
        inp: ToolWorkerInput = {
            "tool": tool_name,
            "payload": {
                "query": state.get("sanitized_query") or state.get("raw_query") or "",
                "entities": state.get("entities") or {},
            },
            "constraints": state.get("conflicts") or [],
            "deadline_monotonic": opts.get("deadline_monotonic"),
            "language": state.get("language") or "mr",
            "farm_profile": farm,
            "enable_live_feeds": bool(opts.get("enable_live_feeds", True)),
            "enable_web": opts.get("enable_web") is not False,
            "image_bytes": opts.get("image_bytes"),
        }
        tasks.append(node_tool_worker(inp))

    agent_outputs = {}
    actions = []
    citations = []
    evidence = []

    # Direct dispatch hook for mocked/registered agents
    if "fertilizer" in selected:
        soil = farm.get("soil_profile") or {}
        crops = (state.get("entities") or {}).get("crops") or []
        fert_context = {
            "crop": crops[0] if crops else "Cotton",
            "pH": float(soil.get("pH", 7.0)),
            "nitrogen_kg_ha": float(soil.get("nitrogen_kg_ha", 0.0)),
            "phosphorus_kg_ha": float(soil.get("phosphorus_kg_ha", 0.0)),
            "potassium_kg_ha": float(soil.get("potassium_kg_ha", 0.0)),
            "acreage": float(farm.get("land_area_acres", 1.0)),
            "farm_profile": farm,
        }
        if hasattr(registry.fertilizer_agent, "execute"):
            try:
                fert_res = registry.fertilizer_agent.execute(state.get("sanitized_query", ""), fert_context)
                if asyncio.iscoroutine(fert_res):
                    fert_res = await fert_res
                if fert_res:
                    agent_outputs["fertilizer"] = fert_res
            except Exception as err:
                logger.error("Fertilizer execution failed in dispatch: %s", err)

    if tasks:
        results = await asyncio.gather(*tasks)
        for r in results:
            for k, val in (r.get("agent_outputs") or {}).items():
                if k not in agent_outputs:
                    agent_outputs[k] = val
            actions.extend(r.get("actions") or [])
            citations.extend(r.get("citations") or [])
            evidence.extend(r.get("evidence_used") or [])

    trace = [{
        "node": "node_agent_dispatch",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "dispatched_count": len(tasks),
    }]

    return {
        "agent_outputs": agent_outputs,
        "actions": actions,
        "citations": citations,
        "evidence_used": evidence,
        "trace_events": trace,
    }


# ============================================================================
# NODE 7: Agronomic Conflict Arbiter
# ============================================================================
def node_conflict_arbiter(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    outputs = state.get("agent_outputs") or {}
    farm = state.get("farm_profile") or {"known": False}
    query = state.get("sanitized_query") or state.get("raw_query") or ""
    actions = state.get("actions") or []

    conflicts, modified_outputs, modified_actions = arbiter.evaluate_and_enforce(
        agent_outputs=outputs,
        farm_profile=farm,
        query=query,
        actions=actions,
        return_actions=True,
    )

    trace = [{
        "node": "node_conflict_arbiter",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "conflicts": len(conflicts),
        "actions_updated": len(modified_actions),
    }]

    return {
        "conflicts": conflicts,
        "agent_outputs": modified_outputs,
        "actions": modified_actions,
        "trace_events": trace,
    }


# ============================================================================
# NODE 8: Constraint Loop (Solver)
# ============================================================================
def node_constraint_loop(state: AgriState) -> Dict[str, Any]:
    """Constraint solver incrementing replan count and bounding hops."""
    t0 = time.perf_counter()
    replan_count = int(state.get("replan_count") or state.get("hop_count") or 0) + 1
    conflicts = state.get("conflicts") or []
    lang = state.get("language") or "mr"

    advisories = []
    for c in conflicts:
        if isinstance(c, dict):
            adv = c.get(f"advisory_{lang}") or c.get("advisory_mr") or c.get("advisory_en") or c.get("description")
            if adv:
                advisories.append(adv)
    adv_text = "\n\n".join(advisories)
    agent_outputs = dict(state.get("agent_outputs") or {})
    if adv_text:
        agent_outputs["arbitration_advisory"] = adv_text

    status = state.get("execution_status", "SUCCESS")
    if replan_count >= 2 and conflicts:
        status = "DEGRADED"

    return {
        "replan_count": replan_count,
        "hop_count": replan_count,
        "agent_outputs": agent_outputs,
        "execution_status": status,
        "trace_events": [{
            "node": "node_constraint_loop",
            "hop_count": replan_count,
            "replan_count": replan_count,
            "conflicts_count": len(conflicts),
            "status": status,
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }],
    }


# ============================================================================
# NODE 9: Pre-Synthesis Treatment Firewall
# ============================================================================
def node_safety_firewall(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    new_violations = []

    try:
        # Bacterial context is derived once per turn: antibiotic advice is
        # legitimate for bacterial disease and must not be blocked there,
        # while remaining blocked for fungal/viral/pest contexts.
        bacterial_ctx = _is_bacterial_context(state)
        # 1. Validate structured actions
        actions = state.get("actions") or []
        for act in actions:
            if isinstance(act, dict) and act.get("dosage"):
                safe, viols = registry.safety.validate_text(
                    f"{act.get('product_name', '')} dose {act.get('dosage')}",
                    is_bacterial_context=bacterial_ctx,
                )
                if not safe:
                    for v in viols:
                        d = v.__dict__.copy() if hasattr(v, "__dict__") else dict(v)
                        if "chemical" not in d:
                            d["chemical"] = d.get("flagged_token", "")
                        if "message" not in d:
                            d["message"] = d.get("description", "")
                        if "LETHAL_OVERDOSE" in d.get("code", ""):
                            d["message"] = f"Lethal dosage exceeded: {d.get('description', '')}"
                        new_violations.append(d)

        # 2. Validate all string recommendations in agent_outputs
        outputs = state.get("agent_outputs") or {}

        def _scan_text(txt: str) -> None:
            if not txt:
                return
            safe, viols = registry.safety.validate_text(txt, is_bacterial_context=bacterial_ctx)
            if not safe:
                for viol in viols:
                    d = viol.__dict__.copy() if hasattr(viol, "__dict__") else dict(viol)
                    if "chemical" not in d:
                        d["chemical"] = d.get("flagged_token", "")
                    if "message" not in d:
                        d["message"] = d.get("description", "")
                    if "LETHAL_OVERDOSE" in d.get("code", ""):
                        d["message"] = f"Lethal dosage exceeded: {d.get('description', '')}"
                    new_violations.append(d)

        for k, v in outputs.items():
            txt = ""
            if isinstance(v, str):
                txt = v
            elif isinstance(v, dict):
                parts = [
                    str(v.get("chemical_treatment") or ""),
                    str(v.get("recommendations") or ""),
                    str(v.get("recommendation") or ""),
                    str(v.get("diagnosis") or ""),
                ]
                txt = " ".join(p for p in parts if p)
            _scan_text(txt)

        # 3. Validate live web evidence text with the same policy: web snippets
        # are untrusted third-party content and must pass the firewall before
        # they can reach the synthesized answer.
        web_out = outputs.get("web_search") or {}
        if isinstance(web_out, dict):
            web_results = ((web_out.get("data") or {}).get("results")) or []
            web_text = " ".join(
                "%s %s" % (r.get("title", ""), r.get("snippet", ""))
                for r in web_results
                if isinstance(r, dict)
            )
            _scan_text(web_text)
    except Exception as e:
        logger.error("Pre-synthesis safety validation exception: %s", e)
        new_violations.append({
            "code": "SAFETY_VALIDATION_ERROR",
            "severity": "CRITICAL",
            "description": f"Safety validation failed with exception: {e}. Output blocked.",
            "message": f"Safety validation failed with exception: {e}. Output blocked.",
            "chemical": "",
        })

    trace = [{
        "node": "node_safety_firewall",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "violations": len(new_violations),
    }]

    # With add_list reducer active, returning only new_violations merges with P0 violations!
    return {
        "safety_violations": new_violations,
        "trace_events": trace,
    }


# ============================================================================
# NODE 10: Grounded Answer Synthesis
# ============================================================================
def node_synthesizer(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    lang = state.get("language") or "mr"
    agent_outputs = state.get("agent_outputs") or {}
    citations = state.get("citations") or []
    retrieved = state.get("retrieved_context") or {}
    rag_context = retrieved.get("payload", "") or ""
    safety_violations = state.get("safety_violations") or []
    options = state.get("options") or {}
    actions = state.get("actions") or []

    # Check for critical safety violations (P0 or pre-safety)
    for v in safety_violations:
        if isinstance(v, dict) and v.get("severity") == "CRITICAL":
            code = v.get("code", "SAFETY_VIOLATION")
            desc = v.get("description") or v.get("message") or "Unsafe content blocked"
            if lang == "hi":
                refusal = f"⚠️ **सुरक्षा अस्वीकरण:** आपकी सुरक्षा के लिए यह सलाह अवरोधित की गई है ({desc})। कृपया लेबल नियमों का पालन करें।"
            elif lang == "en":
                refusal = f"⚠️ **Safety Advisory:** This recommendation has been blocked for agricultural safety ({desc})."
            else:
                refusal = f"⚠️ **सुरक्षा अस्वीकरण:** सुरक्षित शेती नियमांनुसार हा सल्ला अवरोधित करण्यात आला आहे ({desc}). कृपया कृषी तज्ञांचा सल्ला घ्या."

            return {
                "final_answer": refusal,
                "execution_status": "REFUSAL",
                "grounded": False,
                "neural_used": False,
                "evidence_class": "unavailable",
                "trace_events": [{
                    "node": "node_synthesizer",
                    "action": "SAFETY_REFUSAL",
                    "violation_code": code,
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                }],
            }

    farm = state.get("farm_profile") or {"known": False}
    crops = state.get("entities", {}).get("crops") or []
    crop_name = crops[0] if crops else (farm.get("current_crop", {}).get("crop_name") if farm.get("known", True) else "Generic")
    district = farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra"

    # Flatten nested 'data' fields in tool outputs for template compatibility
    flat_outputs = {}
    for k, v in agent_outputs.items():
        if isinstance(v, dict) and "data" in v and isinstance(v["data"], dict):
            flat_outputs[k] = {**v["data"], **v}
        else:
            flat_outputs[k] = v

    q_str = state.get("sanitized_query") or state.get("raw_query") or ""
    use_local = options.get("use_local_llm", False)

    # Web-grounding reasoning fusion: the live brief joins the retrieval
    # context so the synthesizer reasons over it alongside local evidence.
    web_out = agent_outputs.get("web_search") or {}
    web_data = {}
    web_brief = ""
    web_sources_block = ""
    if isinstance(web_out, dict):
        web_data = web_out.get("data") or {}
        web_brief = str(web_data.get("brief") or "")
        if web_brief and web_brief not in rag_context:
            rag_context = ("%s\n\n%s" % (web_brief, rag_context)).strip()
        if web_data.get("sources_block"):
            web_sources_block = str(web_data["sources_block"])

    synth_result = response_synthesizer.synthesize(
        plan_summary=q_str,
        agent_outputs=flat_outputs,
        language=lang,
        rag_context=rag_context,
        citations=citations,
        query=q_str,
        crop=crop_name,
        location=district,
        enable_web=options.get("enable_web"),
        use_local_llm=use_local,
    )

    answer = str(synth_result)
    last_meta = getattr(response_synthesizer, "last_meta", {}) or {}
    neural_used = bool(last_meta.get("neural_used", False) or last_meta.get("synthesizer") == "local_mini_llm")

    # Cited response with correct details: every web claim traces to structured citations
    # and a clean sources block at the bottom, keeping the main response clean without excerpt dumps.
    for r in (web_data.get("results") or []):
        if isinstance(r, dict) and r.get("url"):
            url = str(r["url"])
            if not any(c.get("url") == url for c in citations if isinstance(c, dict)):
                citations.append({
                    "title": r.get("title") or "Web Research Source",
                    "url": url,
                    "origin": "web_grounding",
                    "source": "brave_search",
                    "content": r.get("snippet", "")[:300],
                })

    # Web sources are populated in citations and sources metadata so the UI renders
    # them in the dedicated sources section without polluting the response body with links.
    if web_out and web_out.get("status") != "ok":
        answer += "\n\n" + {"en": "Web search is unavailable for this request; current external claims could not be verified.", "hi": "इस अनुरोध के लिए वेब खोज उपलब्ध नहीं है। वर्तमान बाहरी दावों का सत्यापन नहीं हो सका।", "mr": "या विनंतीसाठी वेब शोध उपलब्ध नाही. सध्याच्या बाह्य दाव्यांची पडताळणी करता आली नाही."}[lang]

    image_out = agent_outputs.get("image_search") or {}
    if image_out:
        if image_out.get("status") == "ok":
            from products.farmer.knowledge.search_service import public_url, clean_text
            answer += "\n\n" + {"en": "Image search results are shown as references; diagnosis and reuse rights are not verified.", "hi": "चित्र खोज परिणाम संदर्भ के रूप में दिए गए हैं। निदान और उपयोग के अधिकार सत्यापित नहीं हैं।", "mr": "चित्र शोध परिणाम संदर्भ म्हणून दिले आहेत. निदान व वापराचे हक्क पडताळलेले नाहीत."}[lang]
        else:
            answer += "\n\n" + {"en": "Image search is unavailable for this request.", "hi": "इस अनुरोध के लिए चित्र खोज उपलब्ध नहीं है।", "mr": "या विनंतीसाठी चित्र शोध उपलब्ध नाही."}[lang]

    # Verify numeral grounding via structured_numeral_allowlist
    allowlist = structured_numeral_allowlist(
        tool_data=list(flat_outputs.values()) if isinstance(flat_outputs, dict) else [],
        actions=actions,
        citations=citations,
        context_text=rag_context,
    )
    is_num_grounded = numerals_grounded(answer, allowlist)
    is_grounded = bool(citations and len(citations) > 0 and len(answer) > 0 and is_num_grounded)
    # A bibliography or matching numbers does not establish claim entailment.
    # Keep the legacy local heuristic, but never label a web-assisted answer
    # verified before a claim-to-evidence verifier has actually run.
    if web_out or image_out:
        is_grounded = False

    # Classify weakest evidence class used
    evidence_classes = [e.get("evidence_class", "unavailable") for e in (state.get("evidence_used") or [])]
    rank_order = {"unavailable": 0, "guideline": 1, "farm_profile": 2, "rag": 3, "live_api": 4}
    weakest = "unavailable"
    if evidence_classes:
        sorted_ev = sorted(evidence_classes, key=lambda c: rank_order.get(c, 0))
        weakest = sorted_ev[0]

    trace = [{
        "node": "node_synthesizer",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "grounded": is_grounded,
        "neural_used": neural_used,
        "evidence_class": weakest,
        "web_evidence_used": bool(web_sources_block),
    }]

    # Filter out irrelevant disease/pest citations on variety/drought queries
    ql = q_str.lower()
    is_var_q = any(k in ql for k in ("variety", "varieties", "hybrid", "drought", "tolerant", "tolerance", "research", "findings", "cultivar", "seed", "वाण", "किस्म", "दुष्काळ"))
    is_dis_q = any(k in ql for k in ("disease", "pest", "spot", "blight", "virus", "bollworm", "रोग", "कीड", "अळी"))
    if is_var_q and not is_dis_q:
        bad_terms = ("bollworm", "leaf reddening", "mosaic virus", "blight", "pest", "रोग", "कीड", "अळी")
        citations = [c for c in citations if not any(bt in (c.get("title") or "").lower() for bt in bad_terms)]

    return {
        "final_answer": answer,
        "citations": ["__RESET__", *citations],
        "grounded": is_grounded,
        "neural_used": neural_used,
        "evidence_class": weakest,
        "extra_metadata": {**(state.get("extra_metadata") or {}), "grounding": {
            "status": "disabled" if options.get("enable_web") is False else
                "sources_retrieved" if web_sources_block else "images_retrieved" if image_out.get("status") == "ok" else
                "unavailable" if web_out or image_out else "not_requested",
            "sources_retrieved": bool(citations), "numerals_supported": is_num_grounded,
            "claim_verification": "not_performed", "web_evidence_scope": "search_excerpt" if web_sources_block else None,
        }},
        "trace_events": trace,
    }


# ============================================================================
# NODE 11: Post-Synthesis Output Firewall (Hallucination & Dosage Guard)
# ============================================================================
def node_output_guard(state: AgriState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    answer = state.get("final_answer", "") or ""
    lang = state.get("language") or "mr"

    is_safe, new_violations = registry.safety.validate_text(
        answer, is_bacterial_context=_is_bacterial_context(state)
    )

    if not is_safe:
        v_first = new_violations[0]
        desc = getattr(v_first, "description", str(v_first))
        logger.critical("Post-synthesis output firewall blocked unsafe generated content: %s", desc)

        if lang == "hi":
            safe_fallback = f"⚠️ **सुरक्षा अस्वीकरण:** तैयार उत्तर में सुरक्षा नियमों का उल्लंघन पाया गया ({desc})। यह उत्तर अवरोधित किया गया है।"
        elif lang == "en":
            safe_fallback = f"⚠️ **Safety Advisory:** Generated response contained a safety violation ({desc}) and was blocked."
        else:
            safe_fallback = f"⚠️ **सुरक्षा अस्वीकरण:** तयार उत्तरात सुरक्षा नियमांचे उल्लंघन आढळले ({desc}). हे उत्तर अवरोधित करण्यात आले आहे."

        serialized_viols = [v.__dict__ if hasattr(v, "__dict__") else v for v in new_violations]

        return {
            "final_answer": safe_fallback,
            "grounded": False,
            "execution_status": "REFUSAL",
            "safety_violations": serialized_viols,
            "trace_events": [{
                "node": "node_output_guard",
                "action": "POST_SYNTHESIS_BLOCK",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            }],
        }

    return {
        "trace_events": [{
            "node": "node_output_guard",
            "action": "PASS",
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }],
    }


# ============================================================================
# NODE 12: Telemetry Audit
# ============================================================================
def node_telemetry_audit(state: AgriState) -> Dict[str, Any]:
    traces = state.get("trace_events") or []
    tot = sum(float(t.get("duration_ms", 0.0)) for t in traces if isinstance(t, dict))
    return {
        "latency_ms": round(tot, 2),
        "trace_events": [{
            "node": "node_telemetry_audit",
            "total_latency_ms": round(tot, 2),
            "trace_count": len(traces),
        }],
    }
