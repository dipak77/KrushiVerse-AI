"""
Government Schemes Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from products.farmer.agents.government_agent import GovernmentAgent

logger = logging.getLogger("SchemesTool")
_gov_agent = GovernmentAgent()


async def run_schemes_tool(inp: ToolWorkerInput) -> ToolResult:
    """Retrieves relevant government schemes matching farmer query."""
    payload = inp.get("payload") or {}
    query = payload.get("query") or ""
    farm = inp.get("farm_profile") or {}

    context = {
        "acreage": farm.get("land_area_acres", 2.0),
        "district": farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra",
    }

    try:
        res = await asyncio.to_thread(_gov_agent.execute, query, context)
        schemes = res.get("applicable_schemes") or res if isinstance(res, dict) else {}

        return ToolResult(
            status="ok",
            data=schemes if isinstance(schemes, dict) else {"schemes": str(schemes)},
            evidence_class="guideline",
            citations=[{
                "id": "mahadbt_portal",
                "title": "MahaDBT & PM-Kisan Agricultural Schemes",
                "source": "Government of Maharashtra / GOI",
                "score": 0.95,
            }],
        )
    except Exception as e:
        logger.error("Schemes tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
