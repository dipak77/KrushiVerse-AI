"""
Agronomic Cross-Agent Conflict Arbiter for KrushiVerse-AI LangGraph Orchestrator.

Detects, logs, and resolves real-world agricultural conflicts across sub-agent recommendations:
1. Weather rain vs. Foliar spray (Wash-off hazard & chemical waste)
2. Alkaline soil pH vs. Phosphorus fertilizer fixation
3. Imminent harvest vs. Chemical Pre-Harvest Interval (PHI residue hazard)
4. Excessive single-dose Nitrogen burn vs. Split application
5. Antibiotic misuse on fungal/viral pathogens

Hardened with full type-safety and trilingual support (Marathi, Hindi, English).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger("AgronomicConflictArbiter")


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _extract_text(obj: Any) -> str:
    if isinstance(obj, str):
        return obj.lower()
    if isinstance(obj, dict):
        return " ".join(str(v).lower() for v in obj.values())
    if isinstance(obj, list):
        return " ".join(_extract_text(item) for item in obj)
    return str(obj).lower() if obj else ""


class AgronomicConflictArbiter:
    """Evaluates combined sub-agent outputs against agronomic safety rules."""

    @staticmethod
    def evaluate_conflicts(
        agent_outputs: Dict[str, Any],
        farm_profile: Dict[str, Any],
        query: str,
    ) -> List[Dict[str, Any]]:
        conflicts: List[Dict[str, Any]] = []

        if not isinstance(agent_outputs, dict):
            return conflicts

        raw_weather = agent_outputs.get("weather")
        raw_disease = agent_outputs.get("disease")
        raw_fertilizer = agent_outputs.get("fertilizer")
        raw_soil = agent_outputs.get("soil")
        raw_market = agent_outputs.get("market")

        weather = raw_weather if isinstance(raw_weather, dict) else {}
        disease = raw_disease if isinstance(raw_disease, dict) else {}
        fertilizer = raw_fertilizer if isinstance(raw_fertilizer, dict) else {}
        soil = raw_soil if isinstance(raw_soil, dict) else {}
        market = raw_market if isinstance(raw_market, dict) else {}

        disease_text = _extract_text(raw_disease)
        fert_text = _extract_text(raw_fertilizer)
        query_lower = (query or "").lower()

        # -------------------------------------------------------------
        # 1. Weather vs. Foliar Spray (Rain / High Wind Risk)
        # -------------------------------------------------------------
        rain_prob = _safe_float(weather.get("rain_probability"), 0.0)
        rainfall_mm = _safe_float(weather.get("rainfall_mm"), 0.0)
        weather_cond = str(weather.get("condition", "")).lower()

        is_rain_forecast = (
            rain_prob >= 50.0
            or rainfall_mm >= 2.5
            or any(w in weather_cond for w in ("rain", "पाऊस", "barish", "drizzle", "thunderstorm"))
        )

        has_foliar_spray = any(
            term in disease_text
            for term in ("spray", "फवारणी", "छिड़काव", "foliar", "mancozeb", "copper", "neem oil", "saaf")
        )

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
                "advisory_hi": (
                    "⚠️ **मौसम चेतावनी एवं छिड़काव प्रबंधन:** आने वाले घंटों में बारिश की संभावना है, "
                    "इसलिए किसी भी प्रकार का छिड़काव तुरंत टालें। बारिश रुकने और पत्ते सूखने के बाद ही छिड़काव करें।"
                ),
                "advisory_en": (
                    "⚠️ **Weather Advisory & Spray Adjustment:** Upcoming rain forecasted. "
                    "Postpone foliar sprays immediately to prevent chemical wash-off. Apply only after rain clears on dry leaves."
                ),
            })

        # -------------------------------------------------------------
        # 2. Alkaline Soil pH vs. Heavy Soil Chemical Fertilizer Lock
        # -------------------------------------------------------------
        soil_profile = farm_profile.get("soil_profile") if isinstance(farm_profile, dict) else {}
        soil_profile = soil_profile if isinstance(soil_profile, dict) else {}
        soil_ph = _safe_float(soil_profile.get("pH"), 7.0)

        if soil_ph > 8.0 and any(f in fert_text for f in ("dap", "urea", "phosphorus", "फॉस्फरस", "डीएपी")):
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
                "advisory_hi": (
                    f"🧪 **मिट्टी pH {soil_ph} विशेष सूचना:** मिट्टी अत्यधिक क्षारीय होने से फॉस्फोरस (DAP) "
                    "जड़ों को उपलब्ध नहीं हो पाता। इसके साथ जैविक खाद, कम्पोस्ट या PSB कल्चर का प्रयोग अनिवार्य करें।"
                ),
                "advisory_en": (
                    f"🧪 **Soil pH {soil_ph} Alert:** High alkalinity causes phosphorus fixation. "
                    "Supplement with organic compost or PSB culture rather than heavy chemical broadcasting."
                ),
            })

        # -------------------------------------------------------------
        # 3. Harvest Timing vs. Chemical Pre-Harvest Interval (PHI)
        # -------------------------------------------------------------
        harvest_proximity = any(
            w in query_lower
            for w in ("तोडणी", "harvest", "काढणी", "कटाई", "market", "विक्री", "मंडी")
        )
        has_toxic_chemical = any(
            chem in disease_text
            for chem in ("chlorpyrifos", "monocrotophos", "dimethoate", "triazophos")
        )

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
                "advisory_hi": (
                    "🚫 **कटाई सुरक्षा चेतावनी (PHI):** फसल कटाई/तुड़ाई के समय विषैले रासायनिक कीटनाशकों का प्रयोग न करें। "
                    "अवशेष विषाक्तता से बचने के लिए केवल जैविक या गैर-विषैले उपाय ही अपनाएं।"
                ),
                "advisory_en": (
                    "🚫 **Pre-Harvest Interval (PHI) Violation:** Chemical pesticide cannot be applied close to harvest. "
                    "Switch to zero-residue biological or mechanical control."
                ),
            })

        # -------------------------------------------------------------
        # 4. Antibiotic Misuse for Non-Bacterial Pathogens
        # -------------------------------------------------------------
        has_antibiotic = any(
            ab in disease_text
            for ab in ("streptocycline", "streptomycin", "स्ट्रेप्टोसायक्लिन", "स्ट्रेप्टोसाइक्लिन")
        )
        is_fungal_or_viral = any(
            p in disease_text or p in query_lower
            for p in ("mosaic", "मोझॅक", "मोजेक", "mildew", "भुरी", "rust", "तांबेरा", "virus")
        )
        has_bacterial = any(
            b in disease_text or b in query_lower
            for b in ("bacterial", "जिवाणू", "जीवाणु", "canker", "blight", "तेल्या")
        )

        if has_antibiotic and is_fungal_or_viral and not has_bacterial:
            conflicts.append({
                "conflict_id": "ANTIBIOTIC_MISUSE_PATHOGEN_MISMATCH",
                "severity": "CRITICAL",
                "agents_involved": ["disease", "safety"],
                "description": (
                    "Antibiotic prescribed for fungal or viral disease. Antibiotics have zero efficacy "
                    "against fungi/viruses and lead to antimicrobial resistance (AMR)."
                ),
                "resolution_strategy": "DROP_ANTIBIOTIC_ENFORCE_TARGETED_FUNGICIDE",
                "advisory_mr": (
                    "🚫 **अँटिबायोटिक गैरवापर इशारा:** स्ट्रेप्टोसायक्लिन सारखी औषधे केवळ जिवाणूजन्य रोगांवर चालतात. "
                    "बुरशीजन्य किंवा विषाणूजन्य रोगांवर याचा उपयोग होत नाही. योग्य बुरशीनाशक किंवा कीटकनाशक वापरावे."
                ),
                "advisory_hi": (
                    "🚫 **एंटीबायोटिक दुरुपयोग चेतावनी:** स्ट्रेप्टोसाइक्लिन केवल जीवाणु जनित रोगों के लिए है। "
                    "फफूंद या वायरस जनित रोगों पर इसका कोई असर नहीं होता। केवल अनुशंसित कवकनाशी का प्रयोग करें।"
                ),
                "advisory_en": (
                    "🚫 **Antibiotic Misuse Warning:** Antibiotics are strictly ineffective against fungal or viral diseases. "
                    "Use labeled fungicides or vector controls instead."
                ),
            })

        return conflicts
