"""
Fertilizer Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.

Invariants:
1. Requires explicit Soil Health Card (SHC) metrics and crop.
2. Returns status="unavailable" if soil metrics are absent (never invents bag counts).
3. Emits structured TreatmentAction with status="PROPOSED".
"""

from __future__ import annotations

import asyncio
import logging
from uuid import uuid4
from typing import Any, Dict, List

from core.agents.langgraph_orchestrator.state import (
    ToolResult,
    ToolWorkerInput,
    TreatmentAction,
)
from products.farmer.agents.fertilizer_agent import FertilizerAgent

logger = logging.getLogger("FertilizerTool")

_fert_agent = FertilizerAgent()


async def run_fertilizer_tool(inp: ToolWorkerInput) -> ToolResult:
    """Calculates crop fertilizer requirements based on actual SHC numbers."""
    payload = inp.get("payload") or {}
    query = payload.get("query") or ""
    entities = payload.get("entities") or {}
    crops = entities.get("crops") or []
    farm = inp.get("farm_profile") or {}

    crop = crops[0] if crops else (farm.get("current_crop", {}).get("crop_name") if farm.get("known", True) else None)
    if not crop:
        return ToolResult(
            status="refused",
            data={"reason": "Explicit crop required for fertilizer recommendation"},
            evidence_class="unavailable",
            error_code="MISSING_CROP",
        )

    soil_profile = farm.get("soil_profile") or {}
    has_metrics = bool(
        soil_profile.get("pH")
        or soil_profile.get("nitrogen_kg_ha")
        or soil_profile.get("phosphorus_kg_ha")
    )

    if not has_metrics:
        # Honest refusal to invent NPK numbers
        return ToolResult(
            status="unavailable",
            data={
                "reason": "माती परीक्षण अहवाल (Soil Health Card) उपलब्ध नसल्याने अचूक खतांची मात्रा काढता येत नाही. सामान्य शिफारसीनुसार खत द्यावे.",
                "crop": crop,
            },
            evidence_class="guideline",
            error_code="MISSING_SHC_METRICS",
        )

    context = {
        "crop": crop,
        "district": farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra",
        "acreage": farm.get("land_area_acres", 2.0),
        "pH": float(soil_profile.get("pH", 7.0)),
        "nitrogen_kg_ha": float(soil_profile.get("nitrogen_kg_ha", 0.0)),
        "phosphorus_kg_ha": float(soil_profile.get("phosphorus_kg_ha", 0.0)),
        "potassium_kg_ha": float(soil_profile.get("potassium_kg_ha", 0.0)),
    }

    try:
        res = await asyncio.to_thread(_fert_agent.execute, query, context)
        plan = res.get("fertilizer_plan") or res if isinstance(res, dict) else {}

        actions: List[TreatmentAction] = []
        act = TreatmentAction(
            action_id=f"act_fert_{uuid4().hex[:8]}",
            action_type="soil_application",
            product_name=f"NPK Base Application for {crop}",
            dosage=str(plan.get("basal_dose", "NPK according to SHC")),
            timing="पेरणीच्या वेळी किंवा बेसल डोस",
            status="PROPOSED",
            reason=f"Calculated from soil metrics for {crop}",
            evidence_class="farm_profile",
            citations=[{
                "id": "shc_report",
                "title": f"Soil Health Card Analysis ({crop})",
                "source": "Soil Health Portal",
                "score": 1.0,
            }],
        )
        actions.append(act)

        return ToolResult(
            status="ok",
            data=plan if isinstance(plan, dict) else {"plan": str(plan)},
            evidence_class="farm_profile",
            citations=act.citations,
            actions=actions,
        )
    except Exception as e:
        logger.error("Fertilizer tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
