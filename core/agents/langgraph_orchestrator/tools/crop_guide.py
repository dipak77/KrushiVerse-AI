"""
Crop Agronomy Guide Tool for KrushiVerse-AI LangGraph Orchestrator.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from products.farmer.agents.crop_agent import CropAgent

logger = logging.getLogger("CropGuideTool")
_crop_agent = CropAgent()


async def run_crop_guide_tool(inp: ToolWorkerInput) -> ToolResult:
    """Provides general package of agronomic practices for the crop."""
    payload = inp.get("payload") or {}
    query = payload.get("query") or ""
    entities = payload.get("entities") or {}
    crops = entities.get("crops") or []
    farm = inp.get("farm_profile") or {}

    crop = crops[0] if crops else (farm.get("current_crop", {}).get("crop_name") if farm.get("known", True) else None)
    context = {
        "crop": crop or "Cotton",
        "district": farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra",
    }

    try:
        res = await asyncio.to_thread(_crop_agent.execute, query, context)
        crop_data = res.get("crop_data") or res.get("data") or res if isinstance(res, dict) else {}

        return ToolResult(
            status="ok",
            data=crop_data if isinstance(crop_data, dict) else {"guide": str(crop_data)},
            evidence_class="guideline",
            citations=[{
                "id": "university_pop",
                "title": f"Agronomic Package of Practices: {crop or 'General'}",
                "source": "State Agricultural University SOP",
                "score": 0.9,
            }],
        )
    except Exception as e:
        logger.error("Crop guide tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
