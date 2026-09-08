"""
Disease & Pest Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.

Invariants:
1. Emits structured TreatmentAction with status="PROPOSED".
2. Strips ungrounded antibiotic recommendations on viral/fungal diseases.
3. Requires explicit crop evidence.
"""

from __future__ import annotations

import asyncio
import logging
import re
from uuid import uuid4
from typing import Any, Dict, List

from core.agents.langgraph_orchestrator.state import (
    ToolResult,
    ToolWorkerInput,
    TreatmentAction,
)
from core.gateway.decg.safety_policy import (
    ANTIBIOTIC_NAME_VARIANTS,
    BACTERIAL_CONTEXT_TOKENS,
)
from products.farmer.agents.disease_agent import DiseaseAgent

logger = logging.getLogger("DiseaseTool")

_disease_agent = DiseaseAgent()


async def run_disease_tool(inp: ToolWorkerInput) -> ToolResult:
    """Executes disease diagnosis and emits structured TreatmentAction."""
    payload = inp.get("payload") or {}
    query = payload.get("query") or ""
    entities = payload.get("entities") or {}
    crops = entities.get("crops") or []
    farm = inp.get("farm_profile") or {}

    crop = crops[0] if crops else (farm.get("current_crop", {}).get("crop_name") if farm.get("known", True) else None)
    if not crop:
        return ToolResult(
            status="refused",
            data={"reason": "Explicit crop required for disease treatment prescription"},
            evidence_class="unavailable",
            error_code="MISSING_CROP",
        )

    context = {
        "crop": crop,
        "district": farm.get("location", {}).get("district", "Maharashtra") if farm.get("known", True) else "Maharashtra",
        "acreage": farm.get("land_area_acres", 2.0),
    }

    try:
        res = await asyncio.to_thread(_disease_agent.execute, query, context)
        diag = res.get("diagnosis") or res if isinstance(res, dict) else {}

        # Strip ungrounded antibiotic misuse on fungal/viral diseases
        diag_str = str(diag).lower()
        is_bacterial = any(b in diag_str or b in query.lower() for b in BACTERIAL_CONTEXT_TOKENS)
        has_antibiotic = any(ab.lower() in diag_str for ab in ANTIBIOTIC_NAME_VARIANTS)

        if has_antibiotic and not is_bacterial:
            logger.warning("Scrubbing ungrounded antibiotic from fungal/viral disease recommendation.")
            if isinstance(diag, dict):
                diag["chemical_treatment"] = (
                    "बुरशीजन्य/विषाणूजन्य रोगासाठी अँटीबायोटिक (उदा. स्ट्रेप्टोसायक्लिन) वापरू नये. "
                    "केवळ शिफारशीत बुरशीनाशक वापरावे."
                )

        # Build TreatmentAction
        actions: List[TreatmentAction] = []
        chem = diag.get("chemical_treatment") if isinstance(diag, dict) else ""
        dose = diag.get("dosage") if isinstance(diag, dict) else ""

        # Extract product name from chemical treatment string if possible
        product_name = chem[:80] if chem else f"Foliar Spray for {diag.get('disease_name', crop)}"

        act = TreatmentAction(
            action_id=f"act_foliar_{uuid4().hex[:8]}",
            action_type="foliar_spray",
            product_name=product_name,
            dosage=dose or "2-2.5 g/L",
            timing="सकाळी किंवा संध्याकाळी कोरड्या पानांवर",
            status="PROPOSED",
            reason=f"Recommended for {diag.get('disease_name', 'crop protection')} in {crop}",
            evidence_class="guideline",
            citations=[{
                "id": "icar_pop_guide",
                "title": f"ICAR Package of Practices: {crop} Plant Protection",
                "source": "ICAR SOP",
                "score": 0.95,
            }],
        )
        actions.append(act)

        return ToolResult(
            status="ok",
            data=diag if isinstance(diag, dict) else {"diagnosis": str(diag)},
            evidence_class="guideline",
            citations=act.citations,
            actions=actions,
        )
    except Exception as e:
        logger.error("Disease tool failed: %s", e)
        return ToolResult(
            status="unavailable",
            data={"error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
