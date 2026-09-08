"""
Soil Analysis Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from products.farmer.agents.soil_agent import SoilAgent

logger = logging.getLogger("SoilTool")
_soil_agent = SoilAgent()


async def run_soil_tool(inp: ToolWorkerInput) -> ToolResult:
    """Provides soil analysis based on verified farm soil data."""
    farm = inp.get("farm_profile") or {}
    soil_profile = farm.get("soil_profile") or {}

    if not soil_profile:
        return ToolResult(
            status="unavailable",
            data={"reason": "No soil profile registered for this farm."},
            evidence_class="unavailable",
            error_code="NO_SOIL_PROFILE",
        )

    try:
        payload = inp.get("payload") or {}
        query = payload.get("query") or ""
        context = {
            "pH": soil_profile.get("pH"),
            "nitrogen_kg_ha": soil_profile.get("nitrogen_kg_ha"),
            "phosphorus_kg_ha": soil_profile.get("phosphorus_kg_ha"),
            "potassium_kg_ha": soil_profile.get("potassium_kg_ha"),
            "soil_type": soil_profile.get("soil_type", "Medium Black"),
        }
        res = await asyncio.to_thread(_soil_agent.execute, query, context)
        analysis = res.get("soil_analysis") or res if isinstance(res, dict) else {}

        return ToolResult(
            status="ok",
            data=analysis if isinstance(analysis, dict) else {"analysis": str(analysis)},
            evidence_class="farm_profile",
            citations=[{
                "id": "soil_card_data",
                "title": "Soil Profile Assessment",
                "source": "Farmer Soil Record",
                "score": 1.0,
            }],
        )
    except Exception as e:
        logger.error("Soil tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
