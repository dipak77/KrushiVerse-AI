"""
Finance Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.

Invariants:
1. Honest status="unavailable": Never hallucinates fake loan amounts or interest rates.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput

logger = logging.getLogger("FinanceTool")


async def run_finance_tool(inp: ToolWorkerInput) -> ToolResult:
    """Honest financial tool reporting un-integrated status."""
    return ToolResult(
        status="unavailable",
        data={
            "status": "unavailable",
            "reason": "अधिकृत बँक किंवा नाबार्ड कर्ज व्याजदर API सध्या जोडलेले नाही. अचूक माहितीसाठी स्थानिक राष्ट्रीयीकृत बँक शाखेशी संपर्क साधावा.",
        },
        evidence_class="unavailable",
        error_code="FINANCE_API_NOT_CONNECTED",
    )
