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

    crop = crops[0] if crops else (farm.get("current_crop", {}).get("crop_name") if farm.get("known", True) else None)
    if not crop:
        return ToolResult(
            status="unavailable",
            data={"reason": "Crop required for market rate query"},
            evidence_class="unavailable",
            error_code="MISSING_CROP",
        )

    context = {
        "crop": crop,
        "district": farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra",
    }

    try:
        res = await asyncio.to_thread(_market_agent.execute, query, context)
        summary = res.get("market_summary") or res if isinstance(res, dict) else {}

        return ToolResult(
            status="ok",
            data=summary if isinstance(summary, dict) else {"rates": str(summary)},
            evidence_class="live_api",
            citations=[{
                "id": "agmarknet_live",
                "title": f"Agmarknet Mandi Rates ({crop})",
                "source": "Agmarknet APMC",
                "score": 0.9,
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
