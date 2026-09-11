"""
Market & APMC Rates Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from products.farmer.agents.market_agent import MarketAgent

logger = logging.getLogger("MarketTool")
_market_agent = MarketAgent()


async def run_market_tool(inp: ToolWorkerInput) -> ToolResult:
    """Retrieves APMC mandi rates for the specified crop."""
    if not inp.get("enable_live_feeds", True):
        return ToolResult(
            status="unavailable",
            data={"reason": "Live market rates disabled via RequestOptions"},
            evidence_class="unavailable",
            error_code="LIVE_FEEDS_DISABLED",
        )

    payload = inp.get("payload") or {}
    query = payload.get("query") or ""
    entities = payload.get("entities") or {}
    crops = entities.get("crops") or []
    farm = inp.get("farm_profile") or {}

    target_crops = [c for c in crops if c]
    if not target_crops:
        fallback = farm.get("current_crop", {}).get("crop_name") if farm.get("known", True) else None
        if fallback:
            target_crops = [fallback]

    # Detect crops in query if entities list was incomplete
    q_low = query.lower()
    if any(w in q_low for w in ["cotton", "कापूस", "कपाशी", "कपास"]) and not any(str(c).lower() in ("cotton", "कापूस", "कपास") for c in target_crops):
        target_crops.append("Cotton")
    if any(w in q_low for w in ["soybean", "सोयाबीन", "सोयाबिन"]) and not any(str(c).lower() in ("soybean", "सोयाबीन") for c in target_crops):
        target_crops.append("Soybean")

    if not target_crops:
        return ToolResult(
            status="unavailable",
            data={"reason": "Crop required for market rate query"},
            evidence_class="unavailable",
            error_code="MISSING_CROP",
        )

    district = farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra"

    try:
        summaries = []
        all_records = []
        for c in target_crops[:3]:
            context = {"crop": c, "district": district}
            res = await asyncio.to_thread(_market_agent.execute, query, context)
            s = res.get("market_summary") or res if isinstance(res, dict) else {}
            if isinstance(s, dict) and s.get("found"):
                summaries.append(s)
                all_records.extend(s.get("records") or [])

        if not summaries:
            return ToolResult(status="unavailable", data={"crops": target_crops}, evidence_class="unavailable",
                              error_code="MARKET_NO_RESULTS")

        live = any(s.get("source_mode") == "live" for s in summaries)
        if len(summaries) == 1:
            data = summaries[0]
            crop_label = summaries[0].get("crop") or target_crops[0]
        else:
            data = {
                "crops": [s.get("crop") for s in summaries],
                "found": True,
                "summaries": summaries,
                "records": all_records,
                "source_mode": "live" if live else "local_or_fallback",
            }
            crop_label = ", ".join(str(s.get("crop") or "") for s in summaries)

        return ToolResult(
            status="ok",
            data=data,
            evidence_class="live_api" if live else "rag",
            citations=[{
                "id": "agmarknet_live" if live else "market_local_reference",
                "title": f"Agmarknet Live 2.0 Mandi Rates ({crop_label})" if live else f"Historical local market reference ({crop_label})",
                "source": "agmarknet.gov.in" if live else "local_knowledge_base",
                "acquisition_mode": "live_api" if live else "local_reference",
            }],
        )
    except Exception as e:
        logger.error("Market tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
