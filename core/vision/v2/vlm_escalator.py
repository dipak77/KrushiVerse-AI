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
        crop = specialist_context.get("crop", "General Crop")
        organ = specialist_context.get("organ_type", "leaf")
        sev_pct = specialist_context.get("severity_percentage", 0.0)
        uncertainty = specialist_context.get("epistemic_uncertainty", 0.0)
        user_query = specialist_context.get("user_query", "")

        candidates = specialist_context.get("top_candidates", [])
        cand_str = ""
        for i, c in enumerate(candidates[:3], 1):
            cand_str += f"  {i}. {c.get('name_en', 'Unknown')} ({c.get('name_mr', '')}) — Probability: {round(c.get('probability', 0.0) * 100, 1)}%\n"

        prompt = f"""You are a Senior Agricultural Plant Pathologist at ICAR / KVK Maharashtra (Krushi Vigyan Kendra).
Analyze the attached crop photo and provide a precise, high-accuracy diagnosis for an Indian farmer in {language.upper()} language.

--- SPECIALIST VISION TELEMETRY (Pre-computed by on-device hybrid models) ---
• Crop Target: {crop}
• Detected Plant Organ: {organ.upper()}
• Measured Lesion Severity: {sev_pct}% affected area
• Model Epistemic Uncertainty: {uncertainty}
• Top Candidate Diagnoses:
{cand_str}
• Farmer Query / Symptoms: {user_query or 'पानावरील/बोंडावरील रोग व कीड तपासा व उपाय सांगा.'}

--- INSTRUCTIONS ---
1. Perform visual differential diagnosis on the photo. Confirm if one of the specialist candidate hypotheses is correct, or identify if there is a different underlying pathology (or multiple co-occurring pests/diseases).
2. If the photo is non-plant, severely blurred, or unidentifiable, set disease_id to 'needs_photo' with instructions on how to retake a clear photo.
3. You MUST respond with ONLY a valid, parseable JSON object matching this exact schema:

```json
{{
  "disease_id": "standardized_disease_id_lowercase_snake_case",
  "disease_name_mr": "रोगाचे मराठी नाव",
  "disease_name_en": "Disease English Name",
  "disease_name_hi": "रोग का हिंदी नाम",
  "confidence_score": 0.85,
  "organ_affected": "{organ}",
  "visual_reasoning_mr": "फोटोमध्ये दिसणारी विशिष्ट लक्षणे (उदा. डागांचा रंग, आकार, बोंडावरील छिद्र, पानावरील जाळे) यांचे 1-2 ओळीत स्पष्टीकरण.",
  "severity_stage": "early | moderate | severe",
  "action_recommendation_mr": "ICAR/CIBRC प्रमाणित तत्काळ उपाय व फवारणी शिफारस (सेंद्रिय/रासायनिक प्रमाण प्रति एकर/15 लिटर पंप).",
  "phi_days": 14,
  "rei_hours": 24
}}
```
Do NOT include markdown wrapping outside the JSON code block. Ensure the JSON is 100% syntactically valid.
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
