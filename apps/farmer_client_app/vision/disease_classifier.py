from apps.farmer_client_app.knowledge.dataset_loader import kb_loader


class CropVisionClassifier:
    """Keyword / KB-assisted disease advisor (MWF Phase 4: honest labeling).

    This is **not** a trained neural vision model (no CNN/ViT). It matches
    crop/disease terms from filename, crop hint, and query text against the
    local knowledge base. Use confidence as a heuristic match score only.
    """

    # Honest mode flag for API/clients
    MODE = "keyword_heuristic"
    MODEL_LABEL = "KB keyword matcher (not neural CV)"

    def __init__(self):
        self.diseases_db = kb_loader.crops_and_diseases.get("diseases_and_pests", [])

    def diagnose_image(
        self,
        image_bytes: bytes | None = None,
        filename: str = "leaf_sample.jpg",
        crop_hint: str | None = None,
        query: str | None = None,
    ) -> dict:
        """Heuristic disease match from text hints (image bytes currently unused)."""
        # Reload DB to reflect newly added knowledge entries
        self.diseases_db = kb_loader.crops_and_diseases.get("diseases_and_pests", [])

        fname_lower = filename.lower() if filename else ""
        hint_lower = (crop_hint or "").lower()
        q_lower = (query or "").lower()
        image_unused = image_bytes is None or len(image_bytes) == 0

        # Filter diseases DB by crop first if crop hint or query specifies a crop
        crop_matched_db = self.diseases_db
        target_crop = None

        CROP_KEYWORDS = {
            "Grapes": ["grapes", "grape", "द्राक्ष", "द्राक्षा"],
            "Pomegranate": ["pomegranate", "डाळिंब", "डाळिंबा"],
            "Chilli": ["chilli", "chili", "मिरची", "मिरचीच्या"],
            "Cotton": ["cotton", "कापूस", "कपाशी"],
            "Tomato": ["tomato", "टोमॅटो"],
            "Soybean": ["soybean", "सोयाबीन"],
            "Mustard": ["mustard", "मोहरी"],
            "Banana": ["banana", "केळी"],
            "Groundnut": ["groundnut", "भुईमूग"],
            "Pigeonpea (Tur)": ["tur", "pigeonpea", "तूर", "तुरीच्या"],
            "Onion": ["onion", "कांदा", "कांद्याच्या"],
            "Wheat": ["wheat", "गहू", "गव्हाच्या"],
            "Rice": ["rice", "paddy", "भात", "भाताच्या"],
            "Maize": ["maize", "corn", "मका", "मक्याच्या"],
            "Chickpea": ["chickpea", "gram", "हरभरा", "हरभऱ्याच्या"],
            "Sugarcane": ["sugarcane", "ऊस", "ऊसाच्या"],
            "Turmeric": ["turmeric", "हळद", "हळदीच्या"],
            "Mango": ["mango", "आंबा", "आंब्याच्या"],
            "Papaya": ["papaya", "पपई", "पपईच्या"],
            "Potato": ["potato", "बटाटा", "बटाट्याच्या"],
            "Citrus": ["citrus", "orange", "संत्रा", "मोसंबी"],
            "Ginger": ["ginger", "आले", "आल्याच्या"],
        }

        for crop_name, kw_list in CROP_KEYWORDS.items():
            if any(kw in hint_lower or kw in q_lower or kw in fname_lower for kw in kw_list):
                target_crop = crop_name
                filtered = [d for d in self.diseases_db if d.get("crop_en", "").lower() == crop_name.lower()]
                if filtered:
                    crop_matched_db = filtered
                break

        matched_disease = None
        # Heuristic match strength only (not neural model confidence)
        match_score = 0.45
        match_reason = "default_kb_fallback"

        # Match disease symptom/type inside crop-filtered DB
        is_virus = any(k in q_lower or k in fname_lower for k in ["विषाणू", "virus", "curl", "mosaic", "बोकड्या", "चुरडा", "वांझपणा", "रिंग स्पॉट"])
        is_powdery = any(k in q_lower or k in fname_lower for k in ["भुरी", "powdery", "पांढरी भुकटी", "bhuri"])
        is_bacterial = any(k in q_lower or k in fname_lower for k in ["तेल्या", "bacterial", "blight", "कॅंकर", "canker"])

        if is_virus:
            matched_disease = next((d for d in crop_matched_db if any(k in d.get("name_en", "").lower() or k in d.get("name_mr", "") for k in ["virus", "curl", "mosaic", "बोकड्या", "चुरडा", "विषाणू"])), None)
            match_score = 0.72
            match_reason = "keyword:virus/mosaic"
        elif is_powdery:
            matched_disease = next((d for d in crop_matched_db if "powdery" in d.get("name_en", "").lower() or "भुरी" in d.get("name_mr", "")), None)
            match_score = 0.70
            match_reason = "keyword:powdery"
        elif is_bacterial:
            matched_disease = next((d for d in crop_matched_db if "bacterial" in d.get("name_en", "").lower() or "तेल्या" in d.get("name_mr", "") or "कॅंकर" in d.get("name_mr", "")), None)
            match_score = 0.68
            match_reason = "keyword:bacterial"

        if not matched_disease and crop_matched_db:
            matched_disease = crop_matched_db[0]
            match_score = 0.40 if target_crop else 0.30
            match_reason = "first_kb_entry_for_crop" if target_crop else "first_kb_entry"

        if not matched_disease:
            matched_disease = self.diseases_db[0] if self.diseases_db else {
                "crop_en": target_crop or "General Crop",
                "name_en": "Crop Pest / Disease",
                "name_mr": "पीक रोग व कीड",
                "symptoms_en": "Plant damage / wilting",
                "symptoms_mr": "झाडांची नुकसान / सुकणे",
                "organic_control_mr": "निंबोळी अर्क ५% फवारा",
                "chemical_control_mr": "कॉपर ऑक्सिक्लोराईड २.५ ग्रॅम/लिटर फवारा"
            }
            match_score = 0.25
            match_reason = "empty_or_generic_fallback"

        return {
            "vision_model": self.MODEL_LABEL,
            "vision_mode": self.MODE,
            "is_neural_cv": False,
            "image_bytes_used": not image_unused,
            "disclaimer_en": (
                "Heuristic KB match from text/filename — not a trained leaf-image neural model. "
                "Confirm with a local agri expert before spraying."
            ),
            "disclaimer_mr": (
                "ही केवळ मजकूर/फाइलनाव आधारित ज्ञानाधार जुळणी आहे — प्रशिक्षित पान-प्रतिमा AI मॉडेल नाही. "
                "फवारणीपूर्वी स्थानिक कृषी तज्ञांची खात्री करा."
            ),
            "match_reason": match_reason,
            "filename": filename or "query_hint",
            "detected_crop": matched_disease.get("crop_en", target_crop or "General"),
            "disease_identified_en": matched_disease.get("name_en"),
            "disease_identified_mr": matched_disease.get("name_mr"),
            "confidence_score": match_score,
            "severity": "Unknown (not estimated from image pixels)",
            "symptoms_en": matched_disease.get("symptoms_en", ""),
            "symptoms_mr": matched_disease.get("symptoms_mr", ""),
            "organic_treatment": {
                "en": matched_disease.get("organic_control_en", matched_disease.get("organic_control_mr", "")),
                "mr": matched_disease.get("organic_control_mr", "")
            },
            "chemical_treatment": {
                "en": matched_disease.get("chemical_control_en", matched_disease.get("chemical_control_mr", "")),
                "mr": matched_disease.get("chemical_control_mr", "")
            }
        }


vision_classifier = CropVisionClassifier()
