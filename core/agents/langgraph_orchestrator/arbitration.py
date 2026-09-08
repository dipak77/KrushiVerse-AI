"""
Production Agronomic Cross-Agent Conflict Arbiter for KrushiVerse-AI LangGraph Orchestrator.

Enforces real-world agricultural safety rules with Actionable Enforcement:
1. Weather Rain vs. Foliar Spray:
   - Actively postpones spray and removes immediate foliar instructions from prescription.
2. Alkaline Soil pH vs. Phosphorus Fixation:
   - Enforces bio-compost / PSB culture requirements.
3. Imminent Harvest vs. Chemical PHI Violation:
   - Strictly blocks chemical pesticides near harvest to prevent toxic food residues.
4. Antibiotic Misuse for Non-Bacterial Pathogens:
   - Strictly strips antibiotics from non-bacterial disease prescriptions.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

from core.agents.langgraph_orchestrator.state import TreatmentAction
from core.agents.langgraph_orchestrator.weather_contract import normalize_weather_payload
from core.gateway.decg.safety_policy import (
    ANTIBIOTIC_NAME_VARIANTS,
    BACTERIAL_CONTEXT_TOKENS,
    CIBRC_BANNED_CHEMICALS,
)

logger = logging.getLogger("AgronomicConflictArbiter")

__all__ = ["AgronomicConflictArbiter", "TreatmentAction"]


def _extract_text(obj: Any) -> str:
    if isinstance(obj, str):
        return obj.lower()
    if isinstance(obj, dict):
        return " ".join(str(v).lower() for v in obj.values())
    if isinstance(obj, list):
        return " ".join(_extract_text(item) for item in obj)
    return str(obj).lower() if obj else ""


class AgronomicConflictArbiter:
    """Evaluates combined sub-agent outputs against agronomic safety rules and enforces resolutions."""

    @classmethod
    def evaluate_and_enforce(
        cls,
        agent_outputs: Dict[str, Any],
        farm_profile: Dict[str, Any],
        query: str,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Detects agronomic conflicts and actively mutates agent_outputs to enforce resolutions.
        Returns (conflicts_list, modified_agent_outputs).
        """
        conflicts: List[Dict[str, Any]] = []
        if not isinstance(agent_outputs, dict):
            return conflicts, {}

        # Deep copy outputs to avoid modifying state in place unexpectedly
        modified_outputs = {k: dict(v) if isinstance(v, dict) else v for k, v in agent_outputs.items()}

        raw_weather = modified_outputs.get("weather") or {}
        raw_disease = modified_outputs.get("disease") or {}
        raw_fertilizer = modified_outputs.get("fertilizer") or {}
        raw_soil = modified_outputs.get("soil") or {}

        # 1. Normalize Weather Contract
        weather = normalize_weather_payload(raw_weather)
        disease_text = _extract_text(raw_disease)
        fert_text = _extract_text(raw_fertilizer)
        query_lower = (query or "").lower()

        # -----------------------------------------------------------------
        # CONFLICT 1: Weather Rain vs. Foliar Spray (Actionable Enforcement)
        # -----------------------------------------------------------------
        has_foliar_spray = any(
            term in disease_text
            for term in ("spray", "फवारणी", "छिड़काव", "foliar", "mancozeb", "copper", "neem oil", "saaf")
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
                    "कोणतीही फवारणी तात्काळ पुढे ढकलावी. पाऊस थांबल्यानंतर व पाने सुकल्यानंतरच फवारणी करावी "
                    "(स्टिकर/स्प्रेडर वापरणे फायदेशीर ठरेल)."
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

            # Actionable Enforcement: Alter disease recommendations to mark as postponed
            if isinstance(raw_disease, dict):
                raw_disease["spray_status"] = "POSTPONED_DUE_TO_RAIN"
                if "chemical_treatment" in raw_disease:
                    raw_disease["chemical_treatment_held"] = raw_disease["chemical_treatment"]
                    raw_disease["chemical_treatment"] = (
                        "पावसाचा अंदाज असल्याने रासायनिक फवारणी पुढे ढकलण्यात आली आहे. "
                        "पाऊस संपल्यानंतरच लेबलनुसार तज्ञांच्या सल्ल्याने फवारणी करावी."
                    )

        # -----------------------------------------------------------------
        # CONFLICT 2: Alkaline Soil vs. Phosphorus Lock
        # -----------------------------------------------------------------
        soil_profile = (farm_profile.get("soil_profile") or {}) if isinstance(farm_profile, dict) else {}
        soil_ph = float(soil_profile.get("pH", 7.0) or 7.0)

        if soil_ph > 8.0 and any(f in fert_text for f in ("dap", "urea", "phosphorus", "फॉस्फरस", "डीएपी")):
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

            # Actionable Enforcement: Scrub toxic chemical prescription completely
            if isinstance(raw_disease, dict):
                raw_disease["chemical_treatment"] = "काढणी जवळ असल्याने रासायनिक फवारणी अवरोधित (Blocked) करण्यात आली आहे."
                raw_disease["phi_blocked"] = True

        # -----------------------------------------------------------------
        # CONFLICT 4: Antibiotic Misuse on Non-Bacterial Pathogen
        # -----------------------------------------------------------------
        has_antibiotic = any(ab in disease_text for ab in ANTIBIOTIC_NAME_VARIANTS)
        
        # Scope pathogen check strictly to diagnosis, NOT warning prose or generic text
        diag_text = ""
        if isinstance(raw_disease, dict):
            diag_text = (
                str(raw_disease.get("disease_identified_en", "")) + " " +
                str(raw_disease.get("disease_identified_mr", "")) + " " +
                str(raw_disease.get("detected_crop", ""))
            ).lower()
        else:
            diag_text = str(raw_disease).lower()

        is_fungal_or_viral = any(p in diag_text or p in query_lower for p in ("mosaic", "मोझॅक", "मोजेक", "mildew", "भुरी", "rust", "तांबेरा", "virus", "बुरशी", "leaf curl"))
        has_bacterial = any(b in diag_text for b in BACTERIAL_CONTEXT_TOKENS)

        if has_antibiotic and (is_fungal_or_viral or not has_bacterial):
            conflicts.append({
                "conflict_id": "ANTIBIOTIC_MISUSE_PATHOGEN_MISMATCH",
                "severity": "CRITICAL",
                "agents_involved": ["disease", "safety"],
                "description": "Antibiotic prescribed for fungal, viral, or unconfirmed pathogen.",
                "resolution_strategy": "DROP_ANTIBIOTIC_ENFORCE_TARGETED_FUNGICIDE",
                "advisory_mr": (
                    "🚫 **अँटिबायोटिक गैरवापर इशारा:** स्ट्रेप्टोसायक्लीन केवळ जिवाणूजन्य रोगांवर चालते. "
                    "बुरशीजन्य/विषाणूजन्य रोगांवर हे निरुपयोगी आहे. योग्य बुरशीनाशक वापरावे."
                ),
                "advisory_hi": (
                    "🚫 **एंटीबायोटिक दुरुपयोग चेतावनी:** स्ट्रेप्टोसाइक्लिन केवल जीवाणु रोगों के लिए है। "
                    "फफूंद या वायरस पर इसका कोई असर नहीं होता।"
                ),
                "advisory_en": (
                    "🚫 **Antibiotic Misuse Warning:** Antibiotics are strictly ineffective against fungal/viral diseases. "
                    "Use labeled fungicides or vector controls."
                ),
            })

            # Actionable Enforcement: Strip antibiotic from disease recommendation directly
            if isinstance(raw_disease, dict):
                import re
                if "chemical_treatment" in raw_disease and isinstance(raw_disease["chemical_treatment"], str):
                    for ab in ANTIBIOTIC_NAME_VARIANTS:
                        raw_disease["chemical_treatment"] = re.sub(re.escape(ab), "[अवरोधित अँटिबायोटिक]", raw_disease["chemical_treatment"], flags=re.IGNORECASE)
                if "recommendations" in raw_disease and isinstance(raw_disease["recommendations"], str):
                    for ab in ANTIBIOTIC_NAME_VARIANTS:
                        raw_disease["recommendations"] = re.sub(re.escape(ab), "[अवरोधित अँटिबायोटिक]", raw_disease["recommendations"], flags=re.IGNORECASE)
                raw_disease["antibiotic_suppressed"] = True

        return conflicts, modified_outputs

    # Backward compatibility alias
    @classmethod
    def evaluate_conflicts(
        cls,
        agent_outputs: Dict[str, Any],
        farm_profile: Dict[str, Any],
        query: str,
    ) -> List[Dict[str, Any]]:
        conflicts, _ = cls.evaluate_and_enforce(agent_outputs, farm_profile, query)
        return conflicts
