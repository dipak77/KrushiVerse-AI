"""
Deterministic Planner Decision & Specialist Routing for KrushiVerse-AI LangGraph.

Invariants:
1. No silent defaults: Unknown queries route to retrieve-only or clarification.
2. Weather is selected only when city is allowlisted and enable_live_feeds is True.
3. Pest/disease queries without known crop trigger MISSING_CROP clarification.
4. Chemical dosage requests without crop trigger MISSING_CROP clarification.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from core.agents.langgraph_orchestrator.state import AgriState, PlannerDecision
from core.agents.langgraph_orchestrator.weather_contract import ALLOWLISTED_WEATHER_CITIES

logger = logging.getLogger("PlannerNode")

# Normalization map for Devanagari / Latin city names
CITY_NORMALIZATION = {
    "पुणे": "pune",
    "पुण्यात": "pune",
    "pune": "pune",
    "सोलापूर": "solapur",
    "सोलापुरात": "solapur",
    "solapur": "solapur",
    "लातूर": "latur",
    "लातुरात": "latur",
    "लातूरमध्ये": "latur",
    "latur": "latur",
    "नाशिक": "nashik",
    "नाशिकमध्ये": "nashik",
    "nashik": "nashik",
    "अकोला": "akola",
    "अकोल्यात": "akola",
    "akola": "akola",
}


def resolve_allowlisted_city(query_locations: List[str], farm_profile: Dict[str, Any], query_text: str = "") -> Optional[str]:
    """Resolves an allowlisted weather city from query entities, query text, or farm location."""
    for loc in query_locations or []:
        norm = CITY_NORMALIZATION.get(str(loc).lower().strip())
        if norm in ALLOWLISTED_WEATHER_CITIES:
            return norm

    q_low = (query_text or "").lower()
    for variant, norm in CITY_NORMALIZATION.items():
        if variant in q_low and norm in ALLOWLISTED_WEATHER_CITIES:
            return norm

    if farm_profile and farm_profile.get("known", True):
        loc = farm_profile.get("location", {})
        district = str(loc.get("district", "")).lower().strip()
        norm = CITY_NORMALIZATION.get(district)
        if norm in ALLOWLISTED_WEATHER_CITIES:
            return norm

    return None


def decide_planner(
    query: str,
    entities: Dict[str, List[str]],
    farm_profile: Dict[str, Any],
    options: Dict[str, Any],
    pending_clarification: Optional[Dict[str, Any]] = None,
) -> PlannerDecision:
    """
    Deterministic rule-based planning & tool selection.
    Produces a typed PlannerDecision.
    """
    q_low = (query or "").lower().strip()
    crops = list(entities.get("crops") or [])
    locations = list(entities.get("locations") or [])
    pests = list(entities.get("pests") or [])
    chemicals = list(entities.get("chemicals") or [])

    # Check farm profile for known crop if not explicitly in query
    if not crops and farm_profile and farm_profile.get("known", True):
        curr_crop = farm_profile.get("current_crop", {})
        if curr_crop and curr_crop.get("crop_name"):
            crops.append(curr_crop.get("crop_name"))

    enable_live_feeds = bool(options.get("enable_live_feeds", True))
    allowlisted_city = resolve_allowlisted_city(locations, farm_profile, query_text=query)

    intents: list[str] = []
    selected_tools: list[str] = []
    retrieve_only = False
    need_clarification = False
    clarification_type = None

    # Intent Signals
    is_weather_query = any(w in q_low for w in ["हवामान", "पाऊस", "weather", "rain", "forecast", "तापमान", "मौसम", "बारिश"])
    is_disease_query = bool(pests) or any(w in q_low for w in [
        "रोग", "कीड", "अळी", "बुरशी", "करपा", "मवा", "तुडतुडे", "औषध", "औषधे",
        "disease", "pest", "blight", "rot", "wilt", "फवारणी", "spray", "पिवळी", "पिवळे"
    ])
    is_fertilizer_query = any(w in q_low for w in [
        "खत", "युरिया", "यूरिया", "dap", "npk", "माती", "मिट्टी", "fertilizer", "dose", "खते", "पोटॅश", "खाद", "उर्वरक", "डीएपी"
    ])
    is_dosage_query = any(w in q_low for w in ["प्रमाण", "डोस", "dose", "मात्रा", "किती फवारावे", "dosage"])
    is_market_query = any(w in q_low for w in ["भाव", "बाजार", "market", "mandi", "rate", "दर", "किंमत"])
    is_scheme_query = any(w in q_low for w in ["योजना", "अनुदान", "scheme", "subsidy", "सबसिडी", "pm-kisan", "विमा"])
    is_finance_query = any(w in q_low for w in ["कर्ज", "बँक", "finance", "loan", "kcc", "व्याज", "क्रेडिट"])
    is_vision_query = bool(options.get("has_image") or options.get("image_bytes") or options.get("image_filename"))

    # Resume from pending clarification
    if pending_clarification:
        orig_q = str(pending_clarification.get("original_query", "")).lower()
        if any(w in orig_q for w in ["औषध", "रोग", "कीड", "फवारणी", "डोस", "disease", "spray"]):
            is_disease_query = True
        if any(w in orig_q for w in ["खत", "युरिया", "यूरिया", "dap", "npk", "fertilizer"]):
            is_fertilizer_query = True

    # 1. Weather Intent
    if is_weather_query:
        intents.append("weather")
        if allowlisted_city and enable_live_feeds:
            selected_tools.append("weather")
        elif not allowlisted_city:
            need_clarification = True
            clarification_type = "MISSING_LOCATION"

    # 2. Disease / Pest Intent
    # Only treat generic dosage as disease dosage if not already recognized as fertilizer query
    if is_disease_query or (is_dosage_query and not is_fertilizer_query):
        intents.append("disease")
        if not crops and not pending_clarification:
            need_clarification = True
            clarification_type = "MISSING_CROP"
        else:
            selected_tools.append("disease")
            if allowlisted_city and enable_live_feeds and "weather" not in selected_tools:
                selected_tools.append("weather")

    # 3. Fertilizer Intent
    if is_fertilizer_query:
        intents.append("fertilizer")
        soil_profile = farm_profile.get("soil_profile") if farm_profile else None
        has_shc = bool(soil_profile and (soil_profile.get("pH") or soil_profile.get("nitrogen_kg_ha")))
        if crops and has_shc:
            selected_tools.append("fertilizer")
            selected_tools.append("soil")
        elif not crops and not pending_clarification:
            need_clarification = True
            clarification_type = "MISSING_CROP"
        else:
            selected_tools.append("fertilizer")

    # 4. Market Intent
    if is_market_query:
        intents.append("market")
        if enable_live_feeds and crops:
            selected_tools.append("market")
        else:
            retrieve_only = True

    # 5. Schemes Intent
    if is_scheme_query:
        intents.append("scheme")
        selected_tools.append("schemes")

    # 6. Finance Intent
    if is_finance_query:
        intents.append("finance")
        selected_tools.append("finance")

    # 7. Vision Intent
    if is_vision_query:
        intents.append("vision")
        selected_tools.append("vision")

    # 8. Unrecognized / Ambiguous Query
    if not intents:
        retrieve_only = True

    # 9. Web search grounding: live evidence for freshness-sensitive needs.
    # Stable agronomy answered from local evidence stays local. The web_search
    # tool generates its own queries, fetches bounded live results, and fuses
    # them into retrieval context + citations with origin and fetch time.
    from core.agents.langgraph_orchestrator.web_grounding import plan_needs_web_search, wants_image_search

    _web_enabled = options.get("enable_web", True)
    _want_web, _web_reason = plan_needs_web_search(
        intents,
        query,
        crops,
        web_enabled=_web_enabled,
        allowlisted_city=allowlisted_city,
    )
    if _want_web:
        selected_tools.append("web_search")
        logger.info("Web search grounding selected (%s)", _web_reason)
    if _web_enabled is not False and wants_image_search(query) and not is_vision_query:
        selected_tools.append("image_search")

    # De-duplicate selected tools while preserving order
    dedup_tools = []
    for t in selected_tools:
        if t not in dedup_tools:
            dedup_tools.append(t)

    return PlannerDecision(
        intents=intents or ["crop"],
        selected_tools=dedup_tools,
        retrieve_only=retrieve_only and not dedup_tools,
        need_clarification=need_clarification,
        clarification_type=clarification_type,
        decg_route_hint="CANONICAL" if ("disease" in intents or "fertilizer" in intents) else "HYBRID",
    )


def node_planner(state: AgriState) -> Dict[str, Any]:
    """Graph node wrapping decide_planner."""
    query = state.get("sanitized_query") or state.get("raw_query") or ""
    entities = state.get("entities") or {}
    farm_profile = state.get("farm_profile") or {"known": False}
    options = state.get("options") or {}
    pending = state.get("pending_clarification")

    decision = decide_planner(query, entities, farm_profile, options, pending)

    res: Dict[str, Any] = {
        "intents": decision.intents,
        "selected_tools": decision.selected_tools,
        "extra_metadata": {
            **(state.get("extra_metadata") or {}),
            "retrieve_only": decision.retrieve_only,
            "need_clarification": decision.need_clarification,
            "clarification_type": decision.clarification_type,
            "decg_route_hint": decision.decg_route_hint,
        },
    }

    if decision.need_clarification:
        lang = state.get("language") or "mr"
        if decision.clarification_type == "MISSING_CROP":
            prompt = "कृपया आपल्या पिकाचे नाव सांगा (उदा. कापूस, सोयाबीन, डाळिंब), जेणेकरून अचूक सल्ला देता येईल." if lang == "mr" else "कृपया अपनी फसल का नाम बताएं (जैसे कपास, सोयाबीन, अनार)।"
        elif decision.clarification_type == "MISSING_LOCATION":
            prompt = "कृपया आपला जिल्हा सांगा (उदा. पुणे, सोलापूर, लातूर, नाशिक, अकोला), जेणेकरून हवामानाचा अचूक अंदाज सांगता येईल." if lang == "mr" else "कृपया अपना जिला बताएं (जैसे पुणे, सोलापुर, लातूर, नाशिक, अकोला)।"
        if lang == "en":
            prompt = "Please specify your crop (for example, cotton, soybean, or pomegranate)." if decision.clarification_type == "MISSING_CROP" else "Please specify your district or city so I can check the weather."
        res["clarification_prompt"] = prompt

    res["trace_events"] = [{
        "node": "node_planner",
        "intents": decision.intents,
        "selected_tools": decision.selected_tools,
        "need_clarification": decision.need_clarification,
    }]

    return res
