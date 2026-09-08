"""
Agronomic Cross-Agent Conflict Arbiter for KrushiVerse-AI LangGraph Orchestrator.

Enforces cross-domain constraints:
1. Rain vs Foliar Spray: Mutates actions to status="POSTPONED".
2. Alkaline Soil vs Phosphorus Lock: Enforces conditioning (only when SHC pH is verified).
3. Harvest Proximity vs PHI Violation: Mutates actions to status="SUPPRESSED".
4. Antibiotic Misuse: Blocks antibiotics for viral/fungal diseases, isolating from warning prose.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from core.agents.langgraph_orchestrator.state import TreatmentAction, _row_to_dict
from core.agents.langgraph_orchestrator.weather_contract import (
    NormalizedWeather,
    normalize_weather_payload,
)
from core.gateway.decg.safety_policy import (
    ANTIBIOTIC_NAME_VARIANTS,
    BACTERIAL_CONTEXT_TOKENS,
    CIBRC_BANNED_CHEMICALS,
)

logger = logging.getLogger("AgronomicArbiter")


def _extract_text(data: Any, skip_keys: Tuple[str, ...] = ("warning_prose",)) -> str:
    """Recursively flattens dictionary or object values into a single lowercase text stream."""
    if isinstance(data, str):
        return data.lower()
    if isinstance(data, dict):
        return " ".join(_extract_text(v, skip_keys) for k, v in data.items() if k not in skip_keys)
    if isinstance(data, (list, tuple)):
        return " ".join(_extract_text(v, skip_keys) for v in data)
    return str(data).lower() if data is not None else ""


class AgronomicConflictArbiter:
    """Evaluates cross-agent agricultural constraints and enforces action modifications."""

    @classmethod
    def evaluate_conflicts(
        cls,
        agent_outputs: Dict[str, Any],
        farm_profile: Optional[Dict[str, Any]] = None,
        query: str = "",
    ) -> List[Dict[str, Any]]:
        """Backwards-compatible API returning only conflicts list."""
        conflicts, _ = cls.evaluate_and_enforce(
            agent_outputs=agent_outputs,
            farm_profile=farm_profile,
            query=query,
        )
        return conflicts

    @classmethod
    def evaluate_and_enforce(
        cls,
        agent_outputs: Dict[str, Any],
        farm_profile: Optional[Dict[str, Any]] = None,
        query: str = "",
        actions: Optional[List[Any]] = None,
        return_actions: bool = False,
    ) -> Any:
        """
        Detects agronomic conflicts and actively mutates agent_outputs and actions.
        Returns (conflicts_list, modified_agent_outputs) or (conflicts, modified_outputs, changed_actions).
        """
        conflicts: List[Dict[str, Any]] = []
        if not isinstance(agent_outputs, dict):
            agent_outputs = {}

        profile = farm_profile or {}
        modified_outputs = {k: dict(v) if isinstance(v, dict) else v for k, v in agent_outputs.items()}

        raw_weather = modified_outputs.get("weather") or {}
        raw_disease = modified_outputs.get("disease") or {}
        raw_fertilizer = modified_outputs.get("fertilizer") or {}
        raw_soil = modified_outputs.get("soil") or {}

        # 1. Normalize Weather Contract
        weather = normalize_weather_payload(raw_weather)
        disease_text = _extract_text(raw_disease, skip_keys=("warning_prose",))
        fert_text = _extract_text(raw_fertilizer)
        query_lower = (query or "").lower()

        # Build working copy of actions
        working_actions: Dict[str, dict] = {}
        for a in actions or []:
            d = _row_to_dict(a)
            if d.get("action_id"):
                working_actions[d["action_id"]] = d

        # -----------------------------------------------------------------
        # CONFLICT 1: Weather Rain vs. Foliar Spray (Actionable Enforcement)
        # -----------------------------------------------------------------
        has_foliar_spray = any(
            term in disease_text
            for term in ("spray", "फवारणी", "छिड़काव", "foliar", "mancozeb", "copper", "neem oil", "saaf")
        ) or any(
            act.get("action_type") == "foliar_spray"
            for act in working_actions.values()
        )

        if weather.is_rain_forecast and has_foliar_spray:
            conflicts.append({
                "conflict_id": "WEATHER_RAIN_VS_FOLIAR_SPRAY",
                "severity": "HIGH",
                "agents_involved": ["weather", "disease"],
                "description": (
                    f"Rain forecasted ({weather.rainfall_mm} mm / WMO {weather.wmo_code}). "
                    "Foliar spray will be washed off, wasting farmer capital and contaminating runoff."
                ),
                "resolution_strategy": "POSTPONE_SPRAY_OR_ADD_STICKER",
                "advisory_mr": (
                    "⚠️ **हवामान इशारा व फवारणी नियोजन:** पुढील काही तासांत पावसाची शक्यता असल्याने "
                    "कोणतीही फवारणी तात्काळ पुढे ढकलावी. पाऊस थांबल्यानंतर व पाने सुकल्यानंतरच फवारणी करावी."
                ),
                "advisory_hi": (
                    "⚠️ **मौसम चेतावनी एवं छिड़काव प्रबंधन:** आने वाले घंटों में बारिश की संभावना है, "
                    "इसलिए किसी भी प्रकार का छिड़काव तुरंत टालें। बारिश रुकने और पत्ते सूखने के बाद ही छिड़काव करें।"
                ),
                "advisory_en": (
                    "⚠️ **Weather Advisory & Spray Adjustment:** Upcoming rain forecasted. "
                    "Postpone foliar sprays immediately to prevent chemical wash-off. Apply only after rain clears on dry leaves."
                ),
            })

            # Actionable Enforcement: Mutate foliar actions to POSTPONED
            for act in working_actions.values():
                if act.get("action_type") == "foliar_spray":
                    act["status"] = "POSTPONED"
                    act["reason"] = f"Postponed due to forecast rain ({weather.rainfall_mm} mm)"

            # If no actions were passed but raw_disease has foliar spray, synthesize one
            if not working_actions and has_foliar_spray:
                working_actions["act_foliar_weather"] = {
                    "action_id": "act_foliar_weather",
                    "action_type": "foliar_spray",
                    "product_name": "Foliar Spray Treatment",
                    "status": "POSTPONED",
                    "reason": f"Postponed due to forecast rain ({weather.rainfall_mm} mm)",
                }

            # Also update raw disease dict
            if isinstance(raw_disease, dict):
                raw_disease["spray_status"] = "POSTPONED_DUE_TO_RAIN"
                if "chemical_treatment" in raw_disease:
                    raw_disease["chemical_treatment_held"] = raw_disease["chemical_treatment"]
                    raw_disease["chemical_treatment"] = (
                        "पावसाचा अंदाज असल्याने रासायनिक फवारणी पुढे ढकलण्यात आली आहे. "
                        "पाऊस संपल्यानंतरच लेबलनुसार तज्ञांच्या सल्ल्याने फवारणी करावी."
                    )
                elif "recommendations" in raw_disease:
                    raw_disease["recommendations"] = (
                        "पावसाचा अंदाज असल्याने रासायनिक फवारणी पुढे ढकलण्यात आली आहे. "
                        "पाऊस संपल्यानंतरच लेबलनुसार फवारणी करावी."
                    )

        # -----------------------------------------------------------------
        # CONFLICT 2: Alkaline Soil vs. Phosphorus Lock
        # -----------------------------------------------------------------
        soil_profile = (profile.get("soil_profile") or {}) if isinstance(profile, dict) else {}
        has_shc_ph = profile.get("known", True) and "pH" in soil_profile
        soil_ph = float(soil_profile.get("pH", 0.0)) if has_shc_ph else 0.0

        if has_shc_ph and soil_ph > 8.0 and any(f in fert_text for f in ("dap", "urea", "phosphorus", "फॉस्फरस", "डीएपी")):
            conflicts.append({
                "conflict_id": "ALKALINE_SOIL_PHOSPHORUS_LOCK",
                "severity": "MEDIUM",
                "agents_involved": ["soil", "fertilizer"],
                "description": f"Soil pH is {soil_ph} (alkaline). High phosphorus binds into insoluble calcium phosphate.",
                "resolution_strategy": "SOIL_CONDITIONING_FIRST",
                "advisory_mr": (
                    f"🧪 **माती pH {soil_ph} विशेष सूचना:** जमिनीचा सामू जास्त असल्याने फॉस्फरस (DAP) मातीत घट्ट होतो. "
                    "खतांसोबत शेणखत/कंपोस्ट व PSB जीवाणू खत वापरणे बंधनकारक आहे."
                ),
                "advisory_hi": (
                    f"🧪 **मिट्टी pH {soil_ph} विशेष सूचना:** मिट्टी अत्यधिक क्षारीय होने से फॉस्फोरस जड़ों को नहीं मिल पाता। "
                    "इसके साथ जैविक खाद व PSB कल्चर का प्रयोग अनिवार्य करें।"
                ),
                "advisory_en": (
                    f"🧪 **Soil pH {soil_ph} Alert:** High alkalinity causes phosphorus fixation. "
                    "Supplement with organic compost or PSB bio-culture."
                ),
            })

        # -----------------------------------------------------------------
        # CONFLICT 3: Imminent Harvest vs. Chemical PHI Violation
        # -----------------------------------------------------------------
        harvest_proximity = any(w in query_lower for w in ("तोडणी", "harvest", "काढणी", "कटाई", "market", "विक्री", "मंडी"))
        has_toxic_chemical = any(chem in disease_text for chem in CIBRC_BANNED_CHEMICALS | {"chlorpyrifos", "dimethoate", "triazophos"})

        if harvest_proximity and has_toxic_chemical:
            conflicts.append({
                "conflict_id": "HARVEST_VS_CHEMICAL_PHI_VIOLATION",
                "severity": "CRITICAL",
                "agents_involved": ["disease", "market"],
                "description": "Chemical pesticide with residual toxicity prescribed near harvest date.",
                "resolution_strategy": "BLOCK_CHEMICAL_ENFORCE_BIOLOGICAL",
                "advisory_mr": (
                    "🚫 **काढणी सुरक्षा इशारा (PHI):** पीक काढणीच्या/तोडणीच्या वेळेस विषारी रासायनिक फवारणी टाळावी. "
                    "केवळ जैविक (उदा. निंबोळी अर्क/ट्रायकोडर्मा) उपायच वापरावेत."
                ),
                "advisory_hi": (
                    "🚫 **कटाई सुरक्षा चेतावनी (PHI):** फसल कटाई/तुड़ाई के समय विषैले कीटनाशकों का प्रयोग न करें। "
                    "केवल जैविक या गैर-विषैले उपाय ही अपनाएं।"
                ),
                "advisory_en": (
                    "🚫 **Pre-Harvest Interval (PHI) Violation:** Chemical pesticide cannot be applied close to harvest. "
                    "Switch to zero-residue biological control."
                ),
            })

            # Suppress actions
            for act in working_actions.values():
                act["status"] = "SUPPRESSED"
                act["reason"] = "Suppressed due to Pre-Harvest Interval (PHI) violation near harvest."

            if isinstance(raw_disease, dict):
                raw_disease["chemical_treatment"] = "काढणी जवळ असल्याने रासायनिक फवारणी अवरोधित (Blocked) करण्यात आली आहे."
                raw_disease["phi_blocked"] = True

        # -----------------------------------------------------------------
        # CONFLICT 4: Antibiotic Misuse on Non-Bacterial Pathogen
        # (Isolated from warning_prose to prevent false bacterial clearance)
        # -----------------------------------------------------------------
        diag_name = ""
        chem_presc = ""
        if isinstance(raw_disease, dict):
            diag_name = " ".join([
                str(raw_disease.get("disease_identified_en", "")),
                str(raw_disease.get("disease_identified_mr", "")),
                str(raw_disease.get("disease_name", "")),
            ])
            chem_parts = []
            for k, v in raw_disease.items():
                if k == "warning_prose":
                    continue
                if isinstance(v, (str, int, float)):
                    chem_parts.append(str(v))
            chem_presc = " ".join(chem_parts)
        else:
            chem_presc = str(raw_disease)

        is_bacterial = any(b in diag_name.lower() or b in query_lower for b in BACTERIAL_CONTEXT_TOKENS)
        has_antibiotic = any(ab.lower() in chem_presc.lower() for ab in ANTIBIOTIC_NAME_VARIANTS) or any(
            any(ab.lower() in (act.get("product_name") or "").lower() for ab in ANTIBIOTIC_NAME_VARIANTS)
            for act in working_actions.values()
        )

        if has_antibiotic and not is_bacterial:
            conflicts.append({
                "conflict_id": "ANTIBIOTIC_MISUSE_PATHOGEN_MISMATCH",
                "severity": "HIGH",
                "agents_involved": ["disease"],
                "description": "Antibiotic (e.g., Streptomycin/Tetracycline) prescribed for non-bacterial disease.",
                "resolution_strategy": "STRIP_ANTIBIOTIC_USE_FUNGICIDE",
                "advisory_mr": (
                    "🔬 **अँटीबायोटिक वापर मार्गदर्शक:** स्ट्रेप्टोसायक्लीन किंवा इतर अँटीबायोटिक्स केवळ "
                    "जीवाणूजन्य करपा किंवा रोगावर चालतात. बुरशी किंवा विषाणूसाठी त्यांचा वापर करू नये."
                ),
                "advisory_hi": (
                    "🔬 **एंटीबायोटिक प्रयोग दिशानिर्देश:** स्ट्रेप्टोसाइक्लिन केवल जीवाणु जनित रोगों के लिए है। "
                    "फफूंद या विषाणु के लिए इसका प्रयोग न करें।"
                ),
                "advisory_en": (
                    "🔬 **Antibiotic Stewardship:** Streptocycline/Tetracycline is restricted to bacterial infections. "
                    "Do not apply on fungal or viral pathologies."
                ),
            })

            # Scrub antibiotic from raw disease recommendations
            if isinstance(raw_disease, dict):
                raw_disease["chemical_treatment"] = "अँटीबायोटिक तांबेरा/बुरशी रोगावर चालत नाही. शिफारशीत बुरशीनाशक वापरावे."
                raw_disease["recommendations"] = "शिफारशीत बुरशीनाशक वापरावे."
                raw_disease["antibiotic_suppressed"] = True

            for act in working_actions.values():
                p_name = (act.get("product_name") or "").lower()
                if any(ab in p_name for ab in ANTIBIOTIC_NAME_VARIANTS):
                    act["status"] = "SUPPRESSED"
                    act["reason"] = "Antibiotics are restricted to bacterial infections only."

        changed_actions = list(working_actions.values())

        if return_actions or actions is not None:
            return conflicts, modified_outputs, changed_actions
        return conflicts, modified_outputs
