"""
Severity and Early-Warning Advisory Module v12 STRICT
Fixes:
1. Thresholds too high: early <10% is actually moderate, very early <1% missed. Duplicate 25% for moderate and severe.
2. Ignores confidence_score - 0.3 confidence with 30% severity gives SEVERE alert, should be needs_photo
3. Ignores lesion_spot_count - 20 tiny spots vs 1 large spot same severity but different risk
4. No 0% handling, no crop-specific thresholds, no IPM-first gating, chemical without PHI/REI
"""

from typing import Dict, Any, Optional
import numpy as np

class EarlyWarningModuleV12:
    """STRICT: Very early <1% aware, confidence-gated, crop-specific, IPM-first"""

    THRESHOLDS_DEFAULT = {
        "very_early": 1.0,       # <1% - pre-symptomatic, monitor
        "early_mild": 5.0,       # 1-5% - early initial
        "moderate_action": 20.0, # 5-20% - actionable
        "severe_critical": 35.0, # >20% - severe, >35% - critical outbreak
    }

    # Crop-specific thresholds - cotton bollworm vs tomato blight differ
    THRESHOLDS_CROP = {
        "Cotton": {"very_early": 0.5, "early_mild": 3.0, "moderate_action": 15.0, "severe_critical": 30.0}, # Cotton sensitive
        "Tomato": {"very_early": 1.0, "early_mild": 5.0, "moderate_action": 20.0, "severe_critical": 35.0},
        "Soybean": {"very_early": 1.0, "early_mild": 4.0, "moderate_action": 18.0, "severe_critical": 30.0},
        "Chilli": {"very_early": 0.8, "early_mild": 3.5, "moderate_action": 15.0, "severe_critical": 25.0}, # Chilli very sensitive
        "general": {"very_early": 1.0, "early_mild": 5.0, "moderate_action": 20.0, "severe_critical": 35.0},
    }

    PHI_REI_GUIDELINES = {
        "Cotton": {"phi_days": 14, "rei_hours": 24},
        "Tomato": {"phi_days": 5, "rei_hours": 24},
        "Soybean": {"phi_days": 21, "rei_hours": 24},
        "Chilli": {"phi_days": 7, "rei_hours": 24},
        "Pomegranate": {"phi_days": 15, "rei_hours": 48},
        "Grape": {"phi_days": 14, "rei_hours": 24},
        "Sugarcane": {"phi_days": 30, "rei_hours": 24},
        "Wheat": {"phi_days": 21, "rei_hours": 24},
        "Rice": {"phi_days": 14, "rei_hours": 24},
        "Onion": {"phi_days": 7, "rei_hours": 24},
        "general": {"phi_days": 7, "rei_hours": 24},
    }

    def _get_thresholds(self, crop_name: str) -> Dict[str, float]:
        return self.THRESHOLDS_CROP.get(crop_name, self.THRESHOLDS_CROP["general"])

    def _get_phi_rei(self, crop_name: str) -> Dict[str, int]:
        return self.PHI_REI_GUIDELINES.get(crop_name, self.PHI_REI_GUIDELINES["general"])

    def evaluate_risk(
        self,
        disease_name: str,
        crop_name: str,
        severity_percentage: float,
        lesion_spot_count: int,
        confidence_score: float,
        plant_ratio: float = 0.3, # Plant area ratio for quality
        organ_type: str = "leaf",
        uncertainty: float = 0.0,
    ) -> Dict[str, Any]:
        """STRICT: Organ-aware, uncertainty-gated, confidence-calibrated, IPM-first."""
        sev = float(np.clip(float(severity_percentage), 0.0, 100.0))
        conf = float(np.clip(float(confidence_score), 0.0, 1.0))
        spot_count = max(0, int(lesion_spot_count))
        u_val = float(np.clip(float(uncertainty), 0.0, 1.0))

        thresholds = self._get_thresholds(crop_name)

        # OOD / High Uncertainty / Non-Plant handling
        if organ_type == "non_plant" or u_val > 0.45 or conf < 0.35:
            return {
                "risk_level": "NEEDS_PHOTO",
                "urgency": "needs_photo",
                "severity_percentage": round(sev, 2),
                "lesion_spot_count": spot_count,
                "confidence_score": round(conf, 3),
                "epistemic_uncertainty": round(u_val, 3),
                "organ_type": organ_type,
                "quality": "out_of_distribution_or_low_confidence",
                "titles": {
                    "mr": "फोटो स्पष्ट नाही किंवा पीक ओळखता आले नाही",
                    "hi": "फोटो स्पष्ट नहीं या फसल पहचानी नहीं गई",
                    "en": "Photo unclear or non-crop detected - retake",
                },
                "recommendations": {
                    "mr": "कृपया पिकाच्या पानाचा, बोंडाचा किंवा फळाचा जवळून स्पष्ट फोटो अपलोड करा. अंधुक प्रकाश टाळा.",
                    "hi": "कृपया पौधे की पत्ती, फल या रोगग्रस्त भाग का स्पष्ट फोटो लें।",
                    "en": "Upload a clear, focused photo of the leaf, boll, fruit, or affected plant part.",
                },
                "can_give_chemical": False,
                "is_healthy": False,
                "needs_photo": True,
            }

        # FIX 2: 0% handling - healthy
        if sev < 0.05 and spot_count == 0:
            return {
                "risk_level": "HEALTHY",
                "urgency": "none",
                "severity_percentage": 0.0,
                "lesion_spot_count": 0,
                "confidence_score": round(conf, 3),
                "quality": "healthy",
                "titles": {
                    "mr": "पीक निरोगी - रोग आढळला नाही",
                    "hi": "फसल स्वस्थ - कोई रोग नहीं",
                    "en": "Crop Healthy - No disease detected",
                },
                "recommendations": {
                    "mr": "पीक निरोगी आहे. नियमित निरीक्षण चालू ठेवा, पिवळे सापळे लावा.",
                    "hi": "फसल स्वस्थ है। नियमित निगरानी जारी रखें।",
                    "en": "Crop appears healthy. Continue regular monitoring, deploy yellow sticky traps.",
                },
                "can_give_chemical": False,
                "is_healthy": True,
            }

        # FIX 3: Very early <1% - critical for early detection, monitor not spray
        if sev < thresholds["very_early"]:
            # Spot count matters: many tiny spots vs 1 spot
            if spot_count >= 10:
                # Many tiny spots even at <1% = high risk of spread
                risk_level = "VERY_EARLY_HIGH_SPREAD"
                urgency = "preventive_intensive_monitor"
                action_mr = (
                    f"{crop_name} वर {disease_name} चे {spot_count} लहान ठिपके (<{thresholds['very_early']}%) आढळले - "
                    f"प्रसाराचा धोका जास्त. 24 तासांत पुन्हा फोटो घ्या. पिवळे सापळे 5/एकर लावा. रोगट पाने खुडून नष्ट करा. रासायनिक नको."
                )
            else:
                risk_level = "VERY_EARLY_ALERT"
                urgency = "preventive_monitor_48h"
                action_mr = (
                    f"अतिशय प्राथमिक अवस्था (<{thresholds['very_early']}%) - {spot_count} ठिपके. "
                    f"48 तासांत पुन्हा फोटो घ्या. पिवळे/निळे चिकट सापळे लावा. निंबोळी अर्क 3% प्रतिबंधात्मक फवारा चालेल. रासायनिक घाई नको."
                )

            severity_title_mr = f"अतिशय प्राथमिक अवस्था (<{thresholds['very_early']}%) - लवकर निदान"
            severity_title_hi = f"बहुत प्रारंभिक अवस्था (<{thresholds['very_early']}%)"
            severity_title_en = f"Very Early / Pre-symptomatic (<{thresholds['very_early']}%) - Monitor"

            action_hi = (
                f"बहुत प्रारंभिक अवस्था (<{thresholds['very_early']}%) - {spot_count} धब्बे। 48 घंटे में फिर फोटो लें। पीले चिपचिपे जाल लगाएं। रासायनिक न छिड़कें।"
            )
            action_en = (
                f"Very early pre-symptomatic (<{thresholds['very_early']}%) - {spot_count} spots. "
                f"Retake photo in 48h. Deploy yellow/blue sticky traps 5/acre. Remove affected leaves. No chemical yet. IPM first."
            )

        elif sev < thresholds["early_mild"]:
            risk_level = "EARLY_STAGE_ALERT"
            urgency = "preventive"
            severity_title_mr = f"प्राथमिक अवस्था ({thresholds['very_early']}-{thresholds['early_mild']}%) - लवकर निदान"
            severity_title_hi = f"प्रारंभिक अवस्था ({thresholds['very_early']}-{thresholds['early_mild']}%)"
            severity_title_en = f"Early / Initial Stage ({thresholds['very_early']}-{thresholds['early_mild']}%) - High Recovery"

            action_mr = (
                f"रोग प्राथमिक अवस्थेत ({sev:.1f}%) आहे. ५% निंबोळी अर्क (5 मिली/लिटर) फवारा. "
                f"रोगट पाने खुडून नष्ट करा, पिवळे/निळे सापळे लावा. रासायनिक घाई नको. 3 दिवसांनी पुन्हा तपासा."
            )
            action_hi = (
                f"रोग प्रारंभिक अवस्था ({sev:.1f}%) में है। 5% नीम तेल (5 मिली/लीटर) छिड़कें। प्रभावित पत्तियां हटाएं। रासायनिक नहीं।"
            )
            action_en = (
                f"Disease early stage at {sev:.1f}%. Spray 5% Neem Seed Kernel Extract (5ml/L). "
                f"Prune and destroy {spot_count} infected leaves. Deploy traps. No chemical yet."
            )

        elif sev <= thresholds["moderate_action"]:
            risk_level = "MODERATE_RISK"
            urgency = "targeted_action"
            severity_title_mr = f"मध्यम प्रादुर्भाव ({thresholds['early_mild']}-{thresholds['moderate_action']}%)"
            severity_title_hi = f"मध्यम प्रकोप ({thresholds['early_mild']}-{thresholds['moderate_action']}%)"
            severity_title_en = f"Moderate Spread ({thresholds['early_mild']}-{thresholds['moderate_action']}%) - Actionable"

            # FIX: IPM first, chemical gated by confidence
            can_chemical = conf >= 0.75
            if can_chemical:
                action_mr = (
                    f"{crop_name} वर {disease_name} मध्यम प्रसार ({sev:.1f}%, {spot_count} ठिपके). "
                    f"ट्रायकोडर्मा/स्यूडोमोनस जैविक. वाढल्यास KVK सल्ल्याने रासायनिक - PHI/REI तपासा. मधमाश्या फुलोरा टाळा."
                )
            else:
                action_mr = (
                    f"{crop_name} वर {disease_name} मध्यम प्रसार ({sev:.1f}%). विश्वासार्हता {conf:.2f} मध्यम - "
                    f"आधी IPM: ट्रायकोडर्मा, रोगट भाग नष्ट, सापळे. स्पष्ट फोटो अपलोड केल्यास रासायनिक सल्ला."
                )

            action_hi = f"{crop_name} पर {disease_name} मध्यम ({sev:.1f}%) - बायो-कंट्रोल ट्राइकोडर्मा, फैलाव पर नजर।"
            action_en = f"Moderate {disease_name} on {crop_name} at {sev:.1f}% ({spot_count} spots). Bio-control Trichoderma/Pseudomonas. Monitor daily. Chemical only if conf>=0.75 with KVK."

        else: # > moderate
            phi_rei = self._get_phi_rei(crop_name)
            phi_d = phi_rei["phi_days"]
            rei_h = phi_rei["rei_hours"]

            is_outbreak = sev >= thresholds.get("severe_critical", 35.0)
            risk_level = "CRITICAL_OUTBREAK" if is_outbreak else "SEVERE_CRITICAL"
            urgency = "emergency_containment"
            severity_title_mr = f"तीव्र प्रादुर्भाव (>{thresholds['moderate_action']}%) - तातडीची उपाययोजना"
            severity_title_hi = f"गंभीर प्रकोप (>{thresholds['moderate_action']}%)"
            severity_title_en = f"Severe Infection (>{thresholds['moderate_action']}%) - Critical Alert"

            action_mr = (
                f"पानांवर {sev:.1f}% गंभीर नुकसान, {spot_count} ठिपके. "
                f"रोगग्रस्त झाडे तात्काळ बाजूला करा, इतरांना प्रसार रोखा. KVK/कृषी सहाय्यकाशी तात्काळ संपर्क साधा. "
                f"रासायनिक फवारणीपूर्वी PHI {phi_d} दिवस, REI {rei_h} तास तपासा."
            )
            action_hi = f"पत्तियों पर {sev:.1f}% गंभीर नुकसान - संक्रमित पौधे अलग करें, KVK से संपर्क करें। PHI {phi_d} दिन, REI {rei_h} घंटे।"
            action_en = f"Severe {sev:.1f}% ({spot_count} spots). Isolate rows immediately, consult KVK/AEO. Check PHI {phi_d} days, REI {rei_h}h before chemical."

        # Spot count risk modifier
        spot_risk = ""
        if spot_count >= 20 and sev < thresholds["early_mild"]:
            spot_risk = " (Many tiny spots - high spread risk even at low %)"
        elif spot_count == 1 and sev > 10:
            spot_risk = " (Single large lesion - localized but deep)"

        return {
            "risk_level": risk_level,
            "urgency": urgency,
            "severity_percentage": round(sev, 2),
            "lesion_spot_count": spot_count,
            "confidence_score": round(conf, 3),
            "plant_ratio": round(plant_ratio, 3),
            "thresholds_used": thresholds,
            "spot_risk_modifier": spot_risk,
            "quality": "good" if plant_ratio > 0.1 else "low_plant_area",
            "titles": {
                "mr": severity_title_mr,
                "hi": severity_title_hi,
                "en": severity_title_en,
            },
            "recommendations": {
                "mr": action_mr,
                "hi": action_hi,
                "en": action_en,
            },
            "can_give_chemical": conf >= 0.75 and sev >= thresholds["very_early"] and not risk_level.startswith("VERY_EARLY"),
            "is_healthy": False,
            "is_very_early": sev < thresholds["very_early"],
            "needs_photo": False,
        }

    def evaluate_with_trend(
        self,
        current_severity: float,
        previous_severity: Optional[float] = None,
        days_between: int = 3,
    ) -> Dict[str, Any]:
        """FIX: Trend analysis - progression rate matters for early warning"""
        if previous_severity is None:
            return {"trend": "no_history", "progression_rate": None}

        progression = (current_severity - previous_severity) / max(days_between, 1) # % per day

        if progression > 2.0:
            trend = "rapid_spread"
            advice = "तीव्र प्रसार - रोज तपासा, तातडीने IPM"
        elif progression > 0.5:
            trend = "moderate_spread"
            advice = "मध्यम प्रसार - 2 दिवसांनी पुन्हा फोटो"
        elif progression > 0:
            trend = "slow_spread"
            advice = "हळू प्रसार - निरीक्षण चालू ठेवा"
        else:
            trend = "stable_or_recovering"
            advice = "स्थिर/बरे होत आहे - सध्याचे उपाय सुरू ठेवा"

        return {
            "trend": trend,
            "progression_rate_per_day": round(progression, 2),
            "advice": advice,
        }


# Alias for backward compatibility
EarlyWarningModule = EarlyWarningModuleV12

