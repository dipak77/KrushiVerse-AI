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

        diagnosis = vision_classifier.diagnose_image(
            filename=context.get("image_filename", "sample.jpg"),
            crop_hint=crop,
            query=query
        )

        risk = pest_outbreak_model.calculate_outbreak_risk(crop, temp, humidity, rainfall)

        return {
            "agent": self.name,
            "diagnosis": diagnosis,
            "outbreak_risk_analysis": risk
        }
