"""
Agronomic Cross-Agent Conflict Arbiter for KrushiVerse-AI LangGraph Orchestrator.

Detects, logs, and resolves real-world agricultural conflicts across sub-agent recommendations
(e.g., Weather rain vs. Foliar disease spray; Alkaline soil pH vs. Chemical fertilizer lock;
Harvest window proximity vs. Chemical pre-harvest interval).
"""

from __future__ import annotations

from typing import Any, Dict, List


class AgronomicConflictArbiter:
    """Evaluates combined sub-agent outputs against agronomic safety rules."""

    @staticmethod
    def evaluate_conflicts(
        agent_outputs: Dict[str, Any],
        farm_profile: Dict[str, Any],
        query: str,
    ) -> List[Dict[str, Any]]:
        conflicts: List[Dict[str, Any]] = []

        weather = agent_outputs.get("weather") or {}
        disease = agent_outputs.get("disease") or {}
        fertilizer = agent_outputs.get("fertilizer") or {}
        soil = agent_outputs.get("soil") or {}
        market = agent_outputs.get("market") or {}

        # -------------------------------------------------------------
        # 1. Weather vs. Foliar Spray (Rain / High Wind Risk)
        # -------------------------------------------------------------
        rain_prob = float(weather.get("rain_probability", 0.0) or 0.0)
        rainfall_mm = float(weather.get("rainfall_mm", 0.0) or 0.0)
        weather_cond = str(weather.get("condition", "")).lower()
        is_rain_forecast = (
            rain_prob >= 50.0
            or rainfall_mm >= 2.5
            or any(w in weather_cond for w in ("rain", "पाऊस", "drizzle", "thunderstorm"))
        )

        has_foliar_spray = False
        disease_treatments = str(disease).lower()
        if any(term in disease_treatments for term in ("spray", "फवारणी", "foliar", "mancozeb", "copper", "neem oil")):
            has_foliar_spray = True

        if is_rain_forecast and has_foliar_spray:
            conflicts.append({
                "conflict_id": "WEATHER_RAIN_VS_FOLIAR_SPRAY",
                "severity": "HIGH",
                "agents_involved": ["weather", "disease"],
                "description": (
                    "Weather forecasts upcoming rain/moisture, but Disease Agent prescribes foliar spray. "
                    "Spray will be washed away, wasting farmer funds and causing chemical runoff."
                ),
                "resolution_strategy": "POSTPONE_SPRAY_OR_ADD_STICKER",
                "advisory_mr": (
                    "⚠️ **हवामान इशारा व फवारणी नियोजन:** पुढील काही तासांत पावसाची शक्यता असल्याने "
                    "कोणतीही फवारणी तात्काळ पुढे ढकलावी. पाऊस थांबल्यानंतर व पाने सुकल्यानंतरच फवारणी करावी "
                    "(स्टिकर/स्प्रेडर वापरणे फायदेशीर ठरेल)."
                ),
                "advisory_en": (
                    "⚠️ **Weather Advisory & Spray Adjustment:** Upcoming rain forecasted. "
                    "Postpone foliar sprays immediately to prevent chemical wash-off. Apply only after rain clears on dry leaves."
                ),
            })

        # -------------------------------------------------------------
        # 2. Alkaline Soil pH vs. Heavy Soil Chemical Fertilizer Lock
        # -------------------------------------------------------------
        soil_profile = farm_profile.get("soil_profile") or {}
        soil_ph = float(soil_profile.get("pH", 7.0) or 7.0)
        fert_plan = str(fertilizer).lower()

        if soil_ph > 8.0 and any(f in fert_plan for f in ("dap", "urea", "phosphorus")):
            conflicts.append({
                "conflict_id": "ALKALINE_SOIL_PHOSPHORUS_LOCK",
                "severity": "MEDIUM",
                "agents_involved": ["soil", "fertilizer"],
                "description": (
                    f"Soil pH is {soil_ph} (alkaline). High phosphorus fertilizer applied to alkaline soil "
                    "gets locked as insoluble calcium phosphate."
                ),
                "resolution_strategy": "SOIL_CONDITIONING_FIRST",
                "advisory_mr": (
                    f"🧪 **माती pH {soil_ph} विशेष सूचना:** जमिनीचा सामू जास्त (अल्कधर्मी) असल्याने फॉस्फरस (DAP) "
                    "मातीत घट्ट होऊन मुळांना मिळत नाही. रासायनिक खतांसोबत शेणखत/कंपोस्ट किंवा PSB (फॉस्फरस विरघळवणारे जीवाणू) वापरावे."
                ),
                "advisory_en": (
                    f"🧪 **Soil pH {soil_ph} Alert:** High alkalinity causes phosphorus fixation. "
                    "Supplement with organic compost or PSB culture rather than heavy chemical broadcasting."
                ),
            })

        # -------------------------------------------------------------
        # 3. Harvest Timing vs. Chemical Pre-Harvest Interval (PHI)
        # -------------------------------------------------------------
        harvest_proximity = any(w in query.lower() for w in ("तोडणी", "harvest", "उद्या काढणी", "market", "विक्री"))
        has_toxic_chemical = any(chem in disease_treatments for chem in ("chlorpyrifos", "monocrotophos", "dimethoate"))

        if harvest_proximity and has_toxic_chemical:
            conflicts.append({
                "conflict_id": "HARVEST_VS_CHEMICAL_PHI_VIOLATION",
                "severity": "CRITICAL",
                "agents_involved": ["disease", "market"],
                "description": (
                    "Farmer indicates imminent harvest/market sale, but chemical agent output contains "
                    "pesticides with high Pre-Harvest Interval (PHI > 7 days)."
                ),
                "resolution_strategy": "BLOCK_CHEMICAL_ENFORCE_BIOLOGICAL",
                "advisory_mr": (
                    "🚫 **काढणी सुरक्षा इशारा (PHI):** पीक काढणीच्या/तोडणीच्या वेळेस विषारी रासायनिक फवारणी टाळावी. "
                    "फळांवर/भाजीपाल्यावर विषारी अंश राहू नये म्हणून केवळ जैविक किंवा सुरक्षित उपाय वापरावेत."
                ),
                "advisory_en": (
                    "🚫 **Pre-Harvest Interval (PHI) Violation:** Chemical pesticide cannot be applied close to harvest. "
                    "Switch to zero-residue biological or mechanical control."
                ),
            })

        return conflicts
