from products.farmer.agents.base import BaseAgriAgent
from products.farmer.vision.disease_classifier import vision_classifier
from products.farmer.predictive.pest_outbreak_model import pest_outbreak_model

class DiseaseAgent(BaseAgriAgent):
    def __init__(self):
        super().__init__(
            name="Disease Agent",
            description="Identifies crop pests, pathogens, and symptoms, prescribing organic and chemical treatments."
        )

    def execute(self, query: str, context: dict) -> dict:
        crop = context.get("crop", "Pomegranate")
        # Honesty: only real measurements are forwarded. Missing keys stay None so the
        # outbreak model refuses to score instead of inventing defaults (29/82/10).
        temp = context.get("temperature_c")
        humidity = context.get("humidity_pct")
        rainfall = context.get("rainfall_mm")

        image_bytes = context.get("image_bytes") or context.get("image")
        if image_bytes:
            diagnosis = vision_classifier.diagnose_image(
                image_bytes=image_bytes,
                filename=context.get("image_filename", "sample.jpg"),
                crop_hint=crop,
                query=query,
            )
        else:
            # Text-only pest/disease questions are not vision — but query keywords
            # (भुरी/विषाणू/तेल्या…) can still resolve a specific KB disease via the
            # classifier's text path. Keep the KB resolution only on a real match;
            # otherwise return the null stub (never a generic "<crop> रोग"
            # placeholder, never needs_photo for a text query).
            kb = vision_classifier.diagnose_image(
                image_bytes=None,
                filename=context.get("image_filename", "sample.jpg"),
                crop_hint=crop,
                query=query,
            )
            if kb.get("disease_id") not in (None, "needs_photo"):
                diagnosis = dict(kb)
                diagnosis["text_only"] = True
                diagnosis["image_bytes_used"] = False
            else:
                diagnosis = {
                    "needs_photo": False,
                    "image_bytes_used": False,
                    "text_only": True,
                    "detected_crop": crop,
                    "disease_id": None,
                    "match_reason": "text_query_not_vision",
                }

        risk = pest_outbreak_model.calculate_outbreak_risk(crop, temp, humidity, rainfall)

        return {
            "agent": self.name,
            "diagnosis": diagnosis,
            "outbreak_risk_analysis": risk
        }
