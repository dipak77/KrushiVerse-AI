"""
Vision Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.

Invariants:
1. Requires in-memory image bytes; filename-only queries fail honestly.
2. In-memory bytes are never checkpointed.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from products.farmer.agents.vision_agent import VisionAgent

logger = logging.getLogger("VisionTool")
_vision_agent = VisionAgent()


async def run_vision_tool(inp: ToolWorkerInput) -> ToolResult:
    """Executes computer vision diagnosis on uploaded plant imagery."""
    img_bytes = inp.get("image_bytes")
    if not img_bytes:
        return ToolResult(
            status="unavailable",
            data={"reason": "निदानाचा फोटो जोडलेला नाही (Missing image bytes)."},
            evidence_class="unavailable",
            error_code="MISSING_IMAGE_BYTES",
        )

    try:
        # In v1, pass to vision agent / model
        payload = inp.get("payload") or {}
        query = payload.get("query") or ""
        context = {"image_bytes": img_bytes}
        res = await asyncio.to_thread(_vision_agent.execute, query, context)
        analysis = res.get("vision_analysis") or res if isinstance(res, dict) else {}

        return ToolResult(
            status="ok",
            data=analysis if isinstance(analysis, dict) else {"analysis": str(analysis)},
            evidence_class="guideline",
            citations=[{
                "id": "cv_disease_model",
                "title": "Computer Vision Leaf Pathology Classifier",
                "source": "KrushiVerse Vision Engine",
                "score": 0.92,
            }],
        )
    except Exception as e:
        logger.error("Vision tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
