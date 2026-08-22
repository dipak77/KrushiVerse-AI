"""
Severity and Early-Warning Advisory Module.
Evaluates lesion severity percentages against agronomic risk thresholds and produces actionable early intervention alerts.
"""

from typing import Dict, Any


class EarlyWarningModule:
    """Calculates risk levels and synthesizes early-stage intervention alerts based on severity."""

    THRESHOLDS = {
        "early_mild": 10.0,       # < 10% leaf coverage
        "moderate_action": 25.0,  # 10% - 25% leaf coverage
        "severe_critical": 25.0,  # > 25% leaf coverage
    }

    def evaluate_risk(
        self,
        disease_name: str,
        crop_name: str,
        severity_percentage: float,
        lesion_spot_count: int,
        confidence_score: float,
    ) -> Dict[str, Any]:
        """Synthesize agricultural early-warning alert and management recommendations."""
        sev = float(severity_percentage)

        if sev < self.THRESHOLDS["early_mild"]:
            risk_level = "EARLY_STAGE_ALERT"
            urgency = "preventive"
            severity_title_mr = "प्राथमिक अवस्था (लवकर निदान)"
            severity_title_hi = "प्रारंभिक अवस्था (जल्दी पहचान)"
            severity_title_en = "Early / Initial Stage (High Recovery)"

            action_mr = (
                "रोग प्राथमिक अवस्थेत आहे. लगेच ५% निंबोळी अर्क (Neem Oil ५ मिली/लिटर) फवारा. "
                "रोगट पाने खुडून नष्ट करा आणि पिवळे/निळे चिकट सापळे लावा. रासायनिक फवारणीची घाई करू नका."
            )
            action_hi = (
                "रोग प्रारंभिक अवस्था में है। तुरंत 5% नीम तेल (5 मिली/लीटर) का छिड़काव करें। "
                "प्रभावित पत्तियों को हटाकर नष्ट करें। अभी रासायनिक कीटनाशक की आवश्यकता नहीं है।"
            )
            action_en = (
                "Disease is in the early stage. Spray 5% Neem Seed Kernel Extract (5ml/L). "
                "Prune and destroy infected leaves. No immediate chemical intervention required."
            )

        elif sev <= self.THRESHOLDS["moderate_action"]:
            risk_level = "MODERATE_RISK"
            urgency = "targeted_action"
            severity_title_mr = "मध्यम प्रादुर्भाव (नियंत्रण आवश्यक)"
            severity_title_hi = "मध्यम प्रकोप (नियंत्रण आवश्यक)"
            severity_title_en = "Moderate Spread (Actionable Threshold)"

            action_mr = (
                f"{crop_name} पिकावर {disease_name} चा मध्यम प्रसार दिसत आहे. "
                "ट्रायकोडर्मा व्हिरीडी किंवा स्यूडोमोनस जैविक बुरशीनाशक वापरा. प्रादुर्भाव वाढल्यास कृषी सहाय्यकांचा सल्ला घ्या."
            )
            action_hi = (
                f"{crop_name} फसल पर {disease_name} का मध्यम प्रभाव है। "
                "ट्राइकोडर्मा विरिडी या स्यूडोमोनास बायो-कंट्रोल का उपयोग करें। फैलाव पर नजर रखें।"
            )
            action_en = (
                f"Moderate presence of {disease_name} on {crop_name}. "
                "Deploy biological biocontrol (Trichoderma / Pseudomonas). Monitor spread daily."
            )

        else:
            risk_level = "SEVERE_CRITICAL"
            urgency = "emergency_containment"
            severity_title_mr = "तीव्र प्रादुर्भाव (तातडीची उपाययोजना)"
            severity_title_hi = "गंभीर प्रकोप (तत्काल उपाय)"
            severity_title_en = "Severe Infection (Critical Alert)"

            action_mr = (
                f"पानांवर {sev:.1f}% गंभीर नुकसान झाले आहे. "
                "रोगग्रस्त झाडे शेतातून तात्काळ बाजूला करा. जवळच्या कृषी विज्ञान केंद्र (KVK) किंवा तज्ञांशी संपर्क साधा."
            )
            action_hi = (
                f"पत्तियों पर {sev:.1f}% गंभीर नुकसान है। "
                "संक्रमित पौधों को खेत से अलग करें और तुरंत नजदीकी कृषि विज्ञान केंद्र (KVK) से संपर्क करें।"
            )
            action_en = (
                f"Severe leaf infection at {sev:.1f}% coverage. "
                "Isolate affected crop rows immediately and consult your local KVK or Agriculture Extension Officer."
            )

        return {
            "risk_level": risk_level,
            "urgency": urgency,
            "severity_percentage": round(sev, 2),
            "lesion_spot_count": lesion_spot_count,
            "confidence_score": round(confidence_score, 3),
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
        }
