"""
Specialist Tool Dispatcher for KrushiVerse-AI LangGraph Orchestrator.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from core.agents.langgraph_orchestrator.tools.crop_guide import run_crop_guide_tool
from core.agents.langgraph_orchestrator.tools.disease import run_disease_tool
from core.agents.langgraph_orchestrator.tools.fertilizer import run_fertilizer_tool
from core.agents.langgraph_orchestrator.tools.finance import run_finance_tool
from core.agents.langgraph_orchestrator.tools.market import run_market_tool
from core.agents.langgraph_orchestrator.tools.schemes import run_schemes_tool
from core.agents.langgraph_orchestrator.tools.soil import run_soil_tool
from core.agents.langgraph_orchestrator.tools.vision import run_vision_tool
from core.agents.langgraph_orchestrator.tools.weather import run_weather_tool
from core.agents.langgraph_orchestrator.tools.web_search import run_web_search_tool, run_image_search_tool

logger = logging.getLogger("ToolDispatcher")

TOOL_DISPATCH_MAP = {
    "weather": run_weather_tool,
    "disease": run_disease_tool,
    "fertilizer": run_fertilizer_tool,
    "soil": run_soil_tool,
    "market": run_market_tool,
    "schemes": run_schemes_tool,
    "government": run_schemes_tool,
    "finance": run_finance_tool,
    "vision": run_vision_tool,
    "crop": run_crop_guide_tool,
    "crop_guide": run_crop_guide_tool,
    "web_search": run_web_search_tool,
    "image_search": run_image_search_tool,
}


async def run_tool(inp: ToolWorkerInput) -> ToolResult:
    """Dispatches worker input to the appropriate specialist tool."""
    tool_name = inp.get("tool")
    handler = TOOL_DISPATCH_MAP.get(tool_name)
    if not handler:
        logger.error("Unknown specialist tool requested: %s", tool_name)
        return ToolResult(
            status="unavailable",
            data={"error": f"Tool '{tool_name}' not implemented"},
            evidence_class="unavailable",
            error_code="TOOL_NOT_FOUND",
        )

    try:
        return await handler(inp)
    except Exception as e:
        logger.error("Tool execution failed for %s: %s", tool_name, e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
