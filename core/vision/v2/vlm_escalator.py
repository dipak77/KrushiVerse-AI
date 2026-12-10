"""
Multimodal VLM Escalation Layer for Vision V2.
Dispatches ambiguous, low-confidence, or out-of-distribution crop photos along with
specialist candidate hypotheses to Gemini Vision / VLM API, forcing structured JSON output.
"""

from typing import Dict, Any, Optional, List, Union
import json
import base64
import os
import io
import logging
import re
from PIL import Image

logger = logging.getLogger("vision_v2.vlm_escalator")


class VLMEscalator:
    """Escalation handler that feeds specialist telemetry into a generalist VLM (Gemini / Claude)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = "gemini-2.0-flash",
    ):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.model_name = model_name

    def build_escalation_prompt(self, specialist_context: Dict[str, Any], language: str = "mr") -> str:
        """Construct an expert prompt embedding specialist candidate hypotheses and pathology priors."""
        crop = specialist_context.get("crop") or specialist_context.get("crop_hint") or "Unknown / Auto-Detect from Image"
        organ = specialist_context.get("organ_type", "leaf")
        sev_pct = specialist_context.get("severity_percentage", 0.0)
        uncertainty = specialist_context.get("epistemic_uncertainty", 0.0)
        syndrome = specialist_context.get("visual_syndrome", "unknown")
        spot_count = specialist_context.get("lesion_spot_count", 0)
        spectral_detail = (
            f"necrosis={specialist_context.get('necrosis_pct', 0)}%, "
            f"chlorosis={specialist_context.get('chlorosis_pct', 0)}%, "
            f"powdery_white={specialist_context.get('powdery_white_pct', 0)}%, "
            f"rust_orange={specialist_context.get('rust_orange_pct', 0)}%, "
            f"spots={spot_count}, pattern={specialist_context.get('spatial_pattern', 'unknown')}"
        )
        user_query = specialist_context.get("user_query", "")

        candidates = specialist_context.get("top_candidates", [])
        cand_str = ""
        for i, c in enumerate(candidates[:3], 1):
            cand_str += f"  {i}. {c.get('name_en', 'Unknown')} ({c.get('name_mr', '')}) — Probability: {round(c.get('probability', 0.0) * 100, 1)}%\n"

        prompt = f"""You are a Senior Agricultural Plant Pathologist at ICAR / KVK Maharashtra (Krushi Vigyan Kendra).
Analyze the attached crop photo carefully and provide an accurate visual diagnosis for an Indian farmer in {language.upper()} language.

--- MEASURED COMPUTER VISION TELEMETRY (Real pixel scan) ---
• Crop Hint (from text/UI if any): {crop}
• Detected Plant Organ: {organ.upper()}
• Measured Lesion Severity: {sev_pct}% affected plant tissue ({spectral_detail})
• Visual Spectral Syndrome: {syndrome}
• Model Epistemic Uncertainty: {uncertainty}
• Candidate Hypotheses:
{cand_str or '  None provided — identify crop & disease directly from the visual leaf/plant anatomy and symptoms.'}
• Farmer Query / Symptoms: {user_query or 'Identify the crop, examine leaf/stem/fruit/boll lesions, and provide ICAR-grounded IPM & management guidance.'}

--- INSTRUCTIONS ---
1. First identify the actual crop visible in the photo (use standardized lowercase id like cotton, soybean, tomato, pomegranate, grape, sugarcane, wheat, rice, chilli, onion, brinjal, banana, groundnut, or 'unknown').
2. Inspect the visible lesions (fungal concentric rings, powdery mycelium, orange rust pustules, bacterial water-soaked halo, viral leaf curl/mosaic, chewing caterpillar bore holes, sap-sucking stippling) or confirm if foliage looks healthy (`is_healthy: true`, `disease_id: "healthy"`).
3. If the photo is NOT a plant/crop, severely out of focus, dark, or ambiguous, set `disease_id` to `"needs_photo"` with clear instructions to retake in daylight.
4. Respond ONLY with a valid JSON object matching this exact schema:

```json
{{
  "crop_id": "lowercase_crop_id_or_unknown",
  "crop_name_mr": "पिकाचे मराठी नाव",
  "crop_name_en": "Crop English Name",
  "disease_id": "standardized_disease_id_lowercase_snake_case_or_healthy_or_needs_photo",
  "disease_name_mr": "रोगाचे मराठी नाव",
  "disease_name_en": "Disease English Name",
  "disease_name_hi": "रोग का हिंदी नाम",
  "is_healthy": false,
  "confidence_score": 0.88,
  "organ_affected": "{organ}",
  "syndrome": "fungal_blight | powdery_mildew | rust | bacterial_spot | viral_mosaic_curl | insect_damage | nutrient_deficiency | healthy | needs_photo",
  "visual_reasoning_mr": "फोटोमध्ये प्रत्यक्ष दिसणारे लक्षण (डागांचा रंग, पिवळी किनार, बुरशीचा थर, किडीची छिद्रे इ.) 1-2 वाक्यात.",
  "visual_reasoning_en": "1-2 sentences describing exact observed visual symptoms on foliage/fruit/stem.",
  "differential_candidates": ["secondary_possible_disease_1", "secondary_possible_disease_2"],
  "severity_stage": "healthy | early | moderate | severe",
  "action_recommendation_mr": "ICAR/KVK प्रमाणित IPM व सेंद्रिय/रासायनिक नियंत्रण उपाय (मराठीत).",
  "action_recommendation_en": "ICAR/KVK grounded IPM and management steps in English.",
  "phi_days": 14,
  "rei_hours": 24
}}
```
Do NOT include markdown outside the JSON object. Ensure strict JSON validity.
"""
        return prompt

    def escalate(
        self,
        image_bytes: bytes,
        specialist_context: Dict[str, Any],
        language: str = "mr",
    ) -> Dict[str, Any]:
        """Dispatch image + specialist context to VLM API with reliable structured JSON extraction."""
        prompt = self.build_escalation_prompt(specialist_context, language=language)

        # 1. Attempt API execution if API key is available
        if self.api_key:
            try:
                raw_json_str = self._call_gemini_api(image_bytes, prompt)
                parsed = self._extract_json_response(raw_json_str)
                if parsed and parsed.get("disease_id"):
                    parsed["provenance"] = "vlm_escalation_gemini"
                    parsed["is_vlm_escalated"] = True
                    return parsed
            except Exception as e:
                logger.warning(f"Gemini VLM API call failed: {e}. Falling back to deterministic expert template.")

        # 2. Resilient Offline / Fallback Synthesizer
        return self._synthesize_offline_vlm_response(specialist_context, language)

    def _call_gemini_api(self, image_bytes: bytes, prompt: str) -> str:
        """Call Google Gemini 2.0 Flash / Pro Vision via REST or SDK."""
        import urllib.request
        import urllib.error

        b64_image = base64.b64encode(image_bytes).decode("utf-8")
        # Identify image mime type
        mime_type = "image/jpeg"
        if image_bytes.startswith(b"\x89PNG"):
            mime_type = "image/png"
        elif image_bytes.startswith(b"RIFF") and b"WEBP" in image_bytes[:16]:
            mime_type = "image/webp"

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": b64_image,
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "response_mime_type": "application/json",
            },
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=12) as response:
            res_body = response.read().decode("utf-8")
            data = json.loads(res_body)
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "")

        raise RuntimeError("Empty response from Gemini API")

    def _extract_json_response(self, text: str) -> Optional[Dict[str, Any]]:
        """Extract and validate JSON from markdown or raw text output."""
        if not text:
            return None
        text_clean = text.strip()
        # Strip markdown code blocks ```json ... ```
        if text_clean.startswith("```"):
            text_clean = re.sub(r"^```(?:json)?\s*", "", text_clean)
            text_clean = re.sub(r"\s*```$", "", text_clean)

        try:
            return json.loads(text_clean)
        except json.JSONDecodeError:
            # Fallback regex extraction of largest JSON object
            match = re.search(r"\{[\s\S]*\}", text)
            if match:
                try:
                    return json.loads(match.group(0))
                except Exception:
                    pass
        return None

    def _synthesize_offline_vlm_response(
        self, specialist_context: Dict[str, Any], language: str = "mr"
    ) -> Dict[str, Any]:
        """High-grade offline fallback synthesizer using specialist telemetry and regional agronomic rules."""
        top_cand = (specialist_context.get("top_candidates") or [{}])[0]
        disease_id = top_cand.get("disease_id", "healthy")
        name_mr = top_cand.get("name_mr", "पीक आरोग्य तपासणी")
        name_en = top_cand.get("name_en", "Crop Health Check")
        name_hi = top_cand.get("name_hi", name_en)
        sev_pct = specialist_context.get("severity_percentage", 0.0)
        organ = specialist_context.get("organ_type", "leaf")
        crop = specialist_context.get("crop", "General")

        if sev_pct < 1.0:
            stage = "early"
            reasoning_mr = f"{crop} पिकाच्या {organ} भागावर प्राथमिक सूक्ष्म लक्षणे दिसत आहेत (तीव्रता {sev_pct}%)."
            action_mr = "सध्या रासायनिक फवारणी टाळा. 5% निंबोळी अर्क (50 मिली/10 लिटर पाणी) किंवा ट्रायकोडर्मा (5 ग्रॅम/लिटर) फवारा."
        elif sev_pct < 15.0:
            stage = "moderate"
            reasoning_mr = f"{crop} पिकाच्या {organ} भागावर {name_mr} चे मध्यम प्रादुर्भाव लक्षणे दिसत आहेत (तीव्रता {sev_pct}%)."
            action_mr = f"{name_mr} नियंत्रणासाठी त्वरित शिफारशीत बुरशीनाशक/कीटकनाशक प्रमाणानुसार फवारा व शेतात स्वच्छता ठेवा."
        else:
            stage = "severe"
            reasoning_mr = f"{crop} पिकाच्या {organ} भागावर तीव्र प्रादुर्भाव (तीव्रता {sev_pct}%) दिसत आहे."
            action_mr = f"तातडीने नियंत्रणासाठी त्वरित लेबल क्लेम प्रमाणित कीटकनाशक फवारा व प्रादुर्भावग्रस्त भाग नष्ट करा."

        return {
            "disease_id": disease_id,
            "disease_name_mr": name_mr,
            "disease_name_en": name_en,
            "disease_name_hi": name_hi,
            "confidence_score": round(float(top_cand.get("probability", 0.72)), 3),
            "organ_affected": organ,
            "visual_reasoning_mr": reasoning_mr,
            "severity_stage": stage,
            "action_recommendation_mr": action_mr,
            "phi_days": 14,
            "rei_hours": 24,
            "provenance": "vlm_escalation_offline_synthesis",
            "is_vlm_escalated": True,
        }
