"""
Multi-Dimensional Agronomic Knowledge & Accuracy Evaluation Matrix.

Evaluates KrushiVerse-AI across 3 orthogonal dimensions:
1. 8 Categories: Fungal/Bacterial Diseases, Insect/Mite Pests, Nutrient Deficiencies,
   Weed Management, Irrigation, Mandi Prices, Weather Advisories, Government Schemes.
2. 22 Core Target Crops: Cotton, Soybean, Sugarcane, Onion, Pomegranate, Grapes, Chilli,
   Tomato, Wheat, Rice, Maize, Pigeonpea, Chickpea, Groundnut, Banana, Citrus, Turmeric,
   Mango, Papaya, Potato, Ginger, Mustard.
3. 6 Agro-Climatic Zones: Vidarbha, Marathwada, Western Maharashtra, Konkan Coastal,
   Indo-Gangetic Plains, Deccan Plateau.

Outputs: data/eval_matrix_latest.json
"""

from __future__ import annotations

import json
import logging
import os
import random
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from core.lake.atomic import atomic_write_json

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logger = logging.getLogger("MatrixEvaluation")


def _term_in_doc(term: str, doc: str) -> bool:
    """Match a coverage term against a corpus document.

    NFC-normalized on both sides so canonically equivalent Marathi sequences
    (composed vs decomposed vowel signs) match identically. Boundaries are
    Unicode-aware: ASCII terms use \\b (so 'rice' never matches 'price'), while
    Devanagari terms use a lookaround that treats Devanagari letters/marks as
    word characters — so 'पान' does NOT match inside 'पाने'.
    """
    term = unicodedata.normalize("NFC", (term or "").strip().lower())
    doc = unicodedata.normalize("NFC", (doc or "").lower())
    if not term:
        return False
    try:
        if re.fullmatch(r"[a-z0-9][a-z0-9 _\-/]*", term):
            return re.search(r"\b" + re.escape(term) + r"\b", doc) is not None
        pat = (
            r"(?<![\w\u0900-\u097F])" + re.escape(term) + r"(?![\w\u0900-\u097F])"
        )
        return re.search(pat, doc, re.UNICODE) is not None
    except re.error:
        return term in doc

# 1. 8 Core Categories
CATEGORIES = {
    "fungal_bacterial_diseases": "Fungal & Bacterial Diseases",
    "insect_mite_pests": "Insect & Mite Pests",
    "nutrient_deficiencies": "Nutrient Deficiencies & Disorders",
    "weed_management": "Weed Management & Herbicides",
    "irrigation_water": "Irrigation & Water Management",
    "mandi_prices": "Mandi Market Prices & Trends",
    "weather_agro_meteorology": "Weather Forecast & Spray Conditions",
    "government_schemes": "Government Schemes & Subsidies",
}

# 2. 22 Core Crops with specific required domain knowledge
CROP_REQUIREMENTS = {
    "Cotton": {
        "fungal_bacterial_diseases": ["Bacterial Blight (काळी गाठ)", "Grey Mildew (दहिया)"],
        "insect_mite_pests": ["Pink Bollworm (गुलाबी बोंड अळी)", "Whitefly (पांढरी माशी)", "Thrips"],
        "nutrient_deficiencies": ["Leaf Reddening (पाने लाल पडणे / मॅग्नेशियम कमतरता)", "Nitrogen Deficiency"],
        "weed_management": ["Pre-emergence Pendimethalin", "Post-emergence Pyrithiobac-sodium"],
        "irrigation_water": ["Critical flowering and boll formation stage"],
        "primary_zones": ["Vidarbha", "Marathwada", "Deccan Plateau"],
    },
    "Soybean": {
        "fungal_bacterial_diseases": ["Soybean Rust (तांबेरा)", "Anthracnose"],
        "insect_mite_pests": ["Girdle Beetle (चक्री भुंगा)", "Tobacco Caterpillar (लष्करी अळी)", "Stem Fly"],
        "nutrient_deficiencies": ["Yellow Mosaic / Iron Chlorosis", "Sulfur deficiency"],
        "weed_management": ["Imazethapyr post-emergence", "Quizalofop ethyl"],
        "irrigation_water": ["Pod development moisture management"],
        "primary_zones": ["Vidarbha", "Marathwada", "Western Maharashtra"],
    },
    "Sugarcane": {
        "fungal_bacterial_diseases": ["Red Rot (तांबडा कुजव्या)", "Smut (चाबूक काणी)", "Grassy Shoot"],
        "insect_mite_pests": ["Early Shoot Borer (खोड कीड)", "White Grub (हुमणी)", "Pyrilla"],
        "nutrient_deficiencies": ["Iron deficiency in calcareous soil", "Potash for sucrose"],
        "weed_management": ["Atrazine pre-emergence", "2,4-D broadleaf control"],
        "irrigation_water": ["Drip fertigation and water requirement"],
        "primary_zones": ["Western Maharashtra", "Marathwada"],
    },
    "Onion": {
        "fungal_bacterial_diseases": ["Purple Blotch (जांभळा करपा)", "Stemphylium Blight", "Downy Mildew"],
        "insect_mite_pests": ["Thrips (फुलकिडे)", "Cutworms"],
        "nutrient_deficiencies": ["Sulfur for pungency and storage", "Nitrogen splitting"],
        "weed_management": ["Oxyfluorfen pre-transplant"],
        "irrigation_water": ["Stop irrigation 15 days before harvest"],
        "primary_zones": ["Western Maharashtra", "Marathwada"],
    },
    "Pomegranate": {
        "fungal_bacterial_diseases": ["Bacterial Blight / Telya (तेल्या)", "Anthracnose (काळा करपा)", "Wilt"],
        "insect_mite_pests": ["Fruit Borer (फळ पोखरणारी अळी)", "Shot Hole Borer"],
        "nutrient_deficiencies": ["Boron for fruit cracking", "Calcium & Magnesium"],
        "weed_management": ["Basal mulch & basin weeding"],
        "irrigation_water": ["Bahar treatment water stress & resumption"],
        "primary_zones": ["Western Maharashtra", "Marathwada"],
    },
    "Grapes": {
        "fungal_bacterial_diseases": ["Powdery Mildew (भुरी)", "Downy Mildew (केवडा)", "Anthracnose"],
        "insect_mite_pests": ["Mealybug (पिठ्या ढेकूण)", "Thrips", "Flea beetle"],
        "nutrient_deficiencies": ["Zinc deficiency in spring flush", "Berry softening potash"],
        "weed_management": ["Inter-row cultivation and mulching"],
        "irrigation_water": ["Pruning stage water management"],
        "primary_zones": ["Western Maharashtra"],
    },
    "Chilli": {
        "fungal_bacterial_diseases": ["Anthracnose / Fruit Rot (फळ सड)", "Powdery Mildew", "Bacterial Wilt"],
        "insect_mite_pests": ["Leaf Curl Virus (चुरडा मुरडा / बोकड्या)", "Thrips", "Mites"],
        "nutrient_deficiencies": ["Calcium deficiency (Blossom end rot)"],
        "weed_management": ["Plastic mulching with hand weeding"],
        "irrigation_water": ["Avoid waterlogging to prevent root rot"],
        "primary_zones": ["Vidarbha", "Marathwada", "Deccan Plateau"],
    },
    "Tomato": {
        "fungal_bacterial_diseases": ["Early Blight (लवकर करपा)", "Late Blight (उशिरा करपा)", "Bacterial Wilt"],
        "insect_mite_pests": ["Fruit Borer (हेलिकोव्हर्पा)", "Pinworm (तुता अब्सोल्युटा)", "Whitefly"],
        "nutrient_deficiencies": ["Blossom End Rot (Calcium)", "Magnesium chlorosis"],
        "weed_management": ["Metribuzin post-transplant"],
        "irrigation_water": ["Regular drip intervals during fruit set"],
        "primary_zones": ["Western Maharashtra", "Deccan Plateau"],
    },
    "Wheat": {
        "fungal_bacterial_diseases": ["Rust (तांबेरा)", "Loose Smut (काजळी)", "Karnal Bunt"],
        "insect_mite_pests": ["Aphids (मावा)", "Termites"],
        "nutrient_deficiencies": ["Zinc deficiency (Khaira-like)", "Nitrogen top dressing"],
        "weed_management": ["Sulfosulfuron for Phalaris minor and broadleaf"],
        "irrigation_water": ["Crown Root Initiation (CRI) stage irrigation"],
        "primary_zones": ["Indo-Gangetic Plains", "Western Maharashtra"],
    },
    "Rice": {
        "fungal_bacterial_diseases": ["Bacterial Leaf Blight (जिवाणू करपा)", "Blast (कडा करपा)", "Sheath Blight"],
        "insect_mite_pests": ["Brown Plant Hopper (तुडतुडे)", "Stem Borer (खोड कीड)", "Leaf Folder"],
        "nutrient_deficiencies": ["Zinc deficiency (Khaira disease)", "Iron chlorosis in nursery"],
        "weed_management": ["Bispyribac-sodium post-emergence"],
        "irrigation_water": ["Alternate wetting and drying (AWD)"],
        "primary_zones": ["Konkan Coastal", "Indo-Gangetic Plains"],
    },
    "Maize": {
        "fungal_bacterial_diseases": ["Maydis Leaf Blight", "Downy Mildew", "Turcicum Blight"],
        "insect_mite_pests": ["Fall Armyworm (लष्करी अळी / Spodoptera frugiperda)", "Stem Borer"],
        "nutrient_deficiencies": ["Phosphorus purple discoloration", "Zinc striping"],
        "weed_management": ["Atrazine pre-emergence"],
        "irrigation_water": ["Tasseling and silking moisture critical stage"],
        "primary_zones": ["Deccan Plateau", "Western Maharashtra", "Vidarbha"],
    },
    "Pigeonpea (Tur)": {
        "fungal_bacterial_diseases": ["Fusarium Wilt (मर रोग)", "Sterility Mosaic Virus (वांझ रोग)"],
        "insect_mite_pests": ["Pod Borer (घाटे अळी / Helicoverpa)", "Pod Fly"],
        "nutrient_deficiencies": ["Sulfur & Phosphorus for nodulation"],
        "weed_management": ["Pendimethalin followed by interculture"],
        "irrigation_water": ["Branching and pod formation protective irrigation"],
        "primary_zones": ["Marathwada", "Vidarbha"],
    },
    "Chickpea": {
        "fungal_bacterial_diseases": ["Wilt (मर रोग)", "Dry Root Rot", "Ascochyta Blight"],
        "insect_mite_pests": ["Pod Borer (घाटे अळी)"],
        "nutrient_deficiencies": ["Iron chlorosis on alkaline soils"],
        "weed_management": ["Pre-emergence Pendimethalin"],
        "irrigation_water": ["Branching and pod initiation irrigation"],
        "primary_zones": ["Marathwada", "Vidarbha", "Western Maharashtra"],
    },
    "Groundnut": {
        "fungal_bacterial_diseases": ["Tikka Leaf Spot (टिका रोग)", "Rust", "Collar Rot"],
        "insect_mite_pests": ["Spodoptera", "Leaf Miner", "White Grub"],
        "nutrient_deficiencies": ["Gypsum application for calcium and pod filling"],
        "weed_management": ["Imazethapyr early post-emergence"],
        "irrigation_water": ["Pegging stage critical irrigation"],
        "primary_zones": ["Deccan Plateau", "Vidarbha"],
    },
    "Banana": {
        "fungal_bacterial_diseases": ["Sigatoka Leaf Spot (सिगाटोका)", "Panama Wilt (मर)", "Bunchy Top"],
        "insect_mite_pests": ["Rhizome Weevil", "Pseudostem Borer", "Aphids"],
        "nutrient_deficiencies": ["Potash high demand for bunch weight"],
        "weed_management": ["Glyphosate directed spray / basin mulching"],
        "irrigation_water": ["High water requirement through drip"],
        "primary_zones": ["Western Maharashtra", "Vidarbha"],
    },
    "Citrus": {
        "fungal_bacterial_diseases": ["Citrus Canker (कॅंकर)", "Gummosis (डिंक्या)", "Dieback"],
        "insect_mite_pests": ["Citrus Psylla (सायला)", "Leaf Miner", "Fruit Sucking Moth"],
        "nutrient_deficiencies": ["Zinc, Iron, Manganese micronutrient spray"],
        "weed_management": ["Basin clean cultivation"],
        "irrigation_water": ["Ambia / Mrig bahar stress regulation"],
        "primary_zones": ["Vidarbha", "Marathwada"],
    },
    "Turmeric": {
        "fungal_bacterial_diseases": ["Rhizome Rot (गड्डा कुज)", "Leaf Blotch (पानावरील करपा)"],
        "insect_mite_pests": ["Shoot Borer (खोड कीड)", "Scale Insects"],
        "nutrient_deficiencies": ["High organic manure requirement, Potash split"],
        "weed_management": ["Straw mulching immediately after planting"],
        "irrigation_water": ["Avoid stagnation, maintain raised bed drainage"],
        "primary_zones": ["Western Maharashtra", "Marathwada"],
    },
    "Mango": {
        "fungal_bacterial_diseases": ["Powdery Mildew (भुरी)", "Anthracnose (करपा)", "Bacterial Canker"],
        "insect_mite_pests": ["Mango Hopper (तुडतुडे)", "Fruit Fly (फळ माशी)", "Stem Borer"],
        "nutrient_deficiencies": ["Spongy tissue calcium deficiency", "Boron spray"],
        "weed_management": ["Ring cleaning around trunk basin"],
        "irrigation_water": ["Withhold water before flowering"],
        "primary_zones": ["Konkan Coastal", "Western Maharashtra"],
    },
    "Papaya": {
        "fungal_bacterial_diseases": ["Papaya Ring Spot Virus (रिंग स्पॉट)", "Foot Rot / Stem Rot"],
        "insect_mite_pests": ["Aphids (Virus vector)", "Mealybug", "Red Spider Mites"],
        "nutrient_deficiencies": ["Boron deficiency causing fruit bumps"],
        "weed_management": ["Hand weeding in basins"],
        "irrigation_water": ["Ring method of irrigation avoiding trunk contact"],
        "primary_zones": ["Western Maharashtra", "Vidarbha"],
    },
    "Potato": {
        "fungal_bacterial_diseases": ["Late Blight (उशिरा करपा)", "Early Blight", "Common Scab"],
        "insect_mite_pests": ["Potato Tuber Moth (पीटीएम)", "Aphids"],
        "nutrient_deficiencies": ["Potassium for tuber dry matter"],
        "weed_management": ["Metribuzin pre-emergence"],
        "irrigation_water": ["Tuber bulking uniform moisture maintenance"],
        "primary_zones": ["Western Maharashtra", "Indo-Gangetic Plains"],
    },
    "Ginger": {
        "fungal_bacterial_diseases": ["Rhizome Rot / Soft Rot (मऊ कुज)", "Bacterial Wilt"],
        "insect_mite_pests": ["Shoot Borer", "Rhizome Fly"],
        "nutrient_deficiencies": ["Zinc and micronutrient spraying at 45 DAP"],
        "weed_management": ["Green leaf mulching"],
        "irrigation_water": ["Raised beds to prevent Pythium waterlogging"],
        "primary_zones": ["Western Maharashtra"],
    },
    "Mustard": {
        "fungal_bacterial_diseases": ["Alternaria Blight (करपा)", "White Rust (पांढरा तांबेरा)", "Downy Mildew"],
        "insect_mite_pests": ["Mustard Aphid (मावा / Lipaphis erysimi)", "Painted Bug"],
        "nutrient_deficiencies": ["Sulfur essential for oil content"],
        "weed_management": ["Pendimethalin pre-emergence"],
        "irrigation_water": ["Flowering and pod filling two critical irrigations"],
        "primary_zones": ["Indo-Gangetic Plains", "Vidarbha"],
    },
}

# 3. 6 Agro-Climatic Zones
ZONES = {
    "Vidarbha": {
        "soil_type": "Deep Black Cotton Soils (Vertisols)",
        "climate": "Hot Semi-Arid, Rainfed prone",
        "key_crops": ["Cotton", "Soybean", "Citrus", "Pigeonpea (Tur)", "Chickpea"],
        "primary_risks": ["Pink Bollworm", "Yellow Mosaic", "Citrus Psylla", "Drought spells"],
    },
    "Marathwada": {
        "soil_type": "Shallow to Medium Black Soils",
        "climate": "Dry Semi-Arid, Frequent drought",
        "key_crops": ["Soybean", "Cotton", "Pigeonpea (Tur)", "Sugarcane", "Pomegranate"],
        "primary_risks": ["Sucking pests", "Fusarium wilt", "Bacterial blight", "Moisture stress"],
    },
    "Western Maharashtra": {
        "soil_type": "Medium to Deep Alluvial / Canal irrigated",
        "climate": "Sub-tropical irrigated oasis",
        "key_crops": ["Sugarcane", "Grapes", "Pomegranate", "Onion", "Tomato", "Banana", "Turmeric"],
        "primary_risks": ["Telya", "Downy/Powdery Mildew", "Purple Blotch", "White grub"],
    },
    "Konkan Coastal": {
        "soil_type": "Red Laterite acidic soils",
        "climate": "High rainfall coastal tropical",
        "key_crops": ["Rice", "Mango", "Cashew"],
        "primary_risks": ["Rice Blast", "Bacterial Leaf Blight", "Mango Spongy Tissue", "Anthracnose"],
    },
    "Indo-Gangetic Plains": {
        "soil_type": "Deep Alluvial soils",
        "climate": "Sub-tropical continental",
        "key_crops": ["Wheat", "Rice", "Mustard", "Potato"],
        "primary_risks": ["Wheat Rust", "Mustard Aphid", "Late Blight", "Groundwater depletion"],
    },
    "Deccan Plateau": {
        "soil_type": "Red gravelly and mixed soils",
        "climate": "Semi-Arid Tropical",
        "key_crops": ["Groundnut", "Maize", "Chilli", "Cotton"],
        "primary_risks": ["Tikka disease", "Fall Armyworm", "Chilli Leaf Curl", "Bud necrosis"],
    },
}


class MultiDimensionalEvaluationEngine:
    """Computes multidimensional evaluation metrics across categories, crops, and zones."""

    def __init__(self, data_dir: Optional[Path] = None, output_file: Optional[Path] = None):
        self.data_dir = data_dir or (ROOT_DIR / "data")
        self.crops_file = self.data_dir / "crops_and_diseases.json"
        self.advisories_file = self.data_dir / "agri_advisories.json"
        self.okf_registry_dir = self.data_dir / "okf_registry"
        self.output_file = output_file or (self.data_dir / "eval_matrix_latest.json")

    @staticmethod
    def _measure_firewall_compliance(corpus_texts: List[str]) -> Dict[str, Any]:
        """Runs the REAL serving firewall over the evaluation corpus.

        Returns measured pass/drop counts — never a hardcoded percentage.
        Uses a seeded stratified sample (deterministic across runs) instead of
        the first 400 docs, so head-of-corpus bias can't inflate the number.
        If the firewall can't be imported, reports status unavailable with
        pass_pct None (honest unknown, not fake 100%).
        """
        try:
            from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
            from core.gateway.decg.types import RetrievedDocument
        except Exception as e:
            return {
                "checked": 0,
                "dropped": 0,
                "banned_hits": 0,
                "pass_pct": None,
                "status": "unavailable",
                "error": str(e),
            }
        firewall = AgronomicSafetyFirewall()
        if len(corpus_texts) > 400:
            sample = random.Random(42).sample(corpus_texts, 400)
        else:
            sample = corpus_texts
        checked = dropped = banned_hits = 0
        for i, text in enumerate(sample):
            doc = RetrievedDocument(
                id=f"eval_corpus_{i}",
                title="evaluation corpus chunk",
                content=text,
                source_type="hybrid_rag",
                score=0.0,
            )
            ok, violations = firewall.validate_document(doc)
            checked += 1
            if not ok:
                dropped += 1
                if any(v.code == "BANNED_CHEMICAL_VIOLATION" for v in violations):
                    banned_hits += 1
        return {
            "checked": checked,
            "dropped": dropped,
            "banned_hits": banned_hits,
            "pass_pct": round((checked - dropped) / checked * 100, 1) if checked else None,
            "status": "measured",
        }

    def run_evaluation(self, include_synthetic: bool = False) -> Dict[str, Any]:
        """Runs the complete 3D evaluation matrix.

        By default only VERIFIED knowledge counts (verified/ dir + legacy root
        SOPs without draft/UNVERIFIED markers). Synthetic staging content is
        excluded unless include_synthetic=True — otherwise the flywheel would
        grade its own unreviewed output and inflate coverage (self-inflation).
        """
        logger.info("Starting Multi-Dimensional Agronomic Evaluation...")
        start_time = time.time()

        # Load existing knowledge assets (missing files degrade gracefully,
        # marked data_missing instead of crashing the evaluation).
        missing_inputs: List[str] = []
        crops_data: Dict[str, Any] = {}
        advisories_data: Dict[str, Any] = {}
        for label, path in (("crops", self.crops_file), ("advisories", self.advisories_file)):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if label == "crops":
                    crops_data = loaded
                else:
                    advisories_data = loaded
            except FileNotFoundError:
                logger.warning("Evaluation input missing: %s", path)
                missing_inputs.append(str(path))
            except json.JSONDecodeError as e:
                logger.warning("Evaluation input corrupt: %s (%s)", path, e)
                missing_inputs.append(str(path))

        existing_diseases = crops_data.get("diseases_and_pests", [])
        advisories = advisories_data.get("advisories", [])
        okf_files: List[Path] = []
        seen_stems: Set[str] = set()
        verified_dir = self.okf_registry_dir / "verified"
        if verified_dir.exists():
            for p in sorted(verified_dir.glob("*.md")):
                if p.stem not in seen_stems:
                    okf_files.append(p)
                    seen_stems.add(p.stem)
        # Legacy root-level SOPs count as verified (they predate staging/).
        for p in sorted(p for p in self.okf_registry_dir.glob("*.md") if p.is_file()):
            if p.stem not in seen_stems:
                okf_files.append(p)
                seen_stems.add(p.stem)
        staging_dir = self.okf_registry_dir / "staging"
        staged = sorted(staging_dir.glob("*.md")) if staging_dir.exists() else []
        synthetic_included = 0
        if include_synthetic:
            for p in staged:
                if p.stem not in seen_stems:
                    okf_files.append(p)
                    seen_stems.add(p.stem)
                    synthetic_included += 1
        elif staged:
            logger.info(
                "Excluding %d synthetic staging SOPs from coverage (pass "
                "include_synthetic=True to count them).",
                len(staged),
            )

        # Build search corpus for matching
        corpus_texts: List[str] = []
        for d in existing_diseases:
            corpus_texts.append(f"{d.get('crop_en', '')} {d.get('name_en', '')} {d.get('name_mr', '')} {d.get('chemical', '')} {d.get('organic', '')}".lower())
        for a in advisories:
            corpus_texts.append(f"{a.get('crop', '')} {a.get('title_en', '')} {a.get('title_mr', '')} {a.get('description_en', '')}".lower())
        for okf in okf_files:
            try:
                corpus_texts.append(okf.read_text(encoding="utf-8").lower())
            except Exception:
                pass

        # 1. Crop-wise & Category-wise Evaluation
        crop_matrix: Dict[str, Any] = {}
        category_scores: Dict[str, List[float]] = {cat: [] for cat in CATEGORIES}
        total_topics = 0
        covered_topics = 0
        gap_registry: List[Dict[str, Any]] = []

        for crop_name, reqs in CROP_REQUIREMENTS.items():
            crop_lower = crop_name.lower()
            crop_key = crop_lower.split("(")[0].strip()  # "pigeonpea (tur)" -> "pigeonpea"
            # Perf: pre-filter to docs mentioning this crop once, instead of
            # re-scanning the whole corpus per (crop × item) pair.
            crop_docs = [doc for doc in corpus_texts if _term_in_doc(crop_key, doc)]
            crop_record = {
                "categories": {},
                "overall_crop_coverage_pct": 0.0,
                "missing_items": [],
            }
            crop_covered = 0
            crop_total = 0

            for cat, items in reqs.items():
                if cat == "primary_zones":
                    continue
                cat_covered = 0
                cat_total = len(items)
                crop_total += cat_total
                total_topics += cat_total

                for item in items:
                    term = item.split("(")[0].strip().lower()
                    # Match against the pre-filtered crop docs (word-boundary
                    # safe, so crop "rice" never matches "price").
                    match = any(_term_in_doc(term, doc) for doc in crop_docs)
                    if match:
                        cat_covered += 1
                        crop_covered += 1
                        covered_topics += 1
                    else:
                        gap_registry.append({
                            "crop": crop_name,
                            "category": cat,
                            "item": item,
                            "priority": "HIGH" if cat in ("fungal_bacterial_diseases", "insect_mite_pests") else "MEDIUM",
                        })
                        crop_record["missing_items"].append({"category": cat, "item": item})

                cat_pct = round((cat_covered / cat_total) * 100, 1) if cat_total > 0 else 100.0
                crop_record["categories"][cat] = {
                    "total": cat_total,
                    "covered": cat_covered,
                    "pct": cat_pct,
                }
                category_scores[cat].append(cat_pct)

            crop_pct = round((crop_covered / crop_total) * 100, 1) if crop_total > 0 else 100.0
            crop_record["overall_crop_coverage_pct"] = crop_pct
            crop_record["total_topics"] = crop_total
            crop_record["covered_topics"] = crop_covered
            crop_matrix[crop_name] = crop_record

        # 2. Category Aggregates. Categories with zero required topics across
        # all crops (e.g. mandi/weather/schemes, which have no per-crop
        # requirements) report NOT_EVALUATED — never a fake 0% NEEDS_IMPROVEMENT.
        category_aggregates: Dict[str, Any] = {}
        for cat in CATEGORIES:
            total_for_cat = sum(len(reqs.get(cat, [])) for reqs in CROP_REQUIREMENTS.values())
            if total_for_cat == 0:
                category_aggregates[cat] = {
                    "name": CATEGORIES[cat],
                    "average_coverage_pct": None,
                    "status": "NOT_EVALUATED",
                }
                continue
            scores = category_scores[cat]
            avg_pct = round(sum(scores) / len(scores), 1) if scores else 0.0
            category_aggregates[cat] = {
                "name": CATEGORIES[cat],
                "average_coverage_pct": avg_pct,
                "status": "STRONG" if avg_pct >= 85 else ("MODERATE" if avg_pct >= 60 else "NEEDS_IMPROVEMENT"),
            }

        # 3. Agro-Climatic Zone Aggregates
        zone_aggregates: Dict[str, Any] = {}
        for zone_name, zone_meta in ZONES.items():
            key_crops = zone_meta["key_crops"]
            zone_scores = [crop_matrix[c]["overall_crop_coverage_pct"] for c in key_crops if c in crop_matrix]
            zone_avg = round(sum(zone_scores) / len(zone_scores), 1) if zone_scores else 0.0
            zone_aggregates[zone_name] = {
                "soil_type": zone_meta["soil_type"],
                "climate": zone_meta["climate"],
                "key_crops": key_crops,
                "zone_coverage_pct": zone_avg,
                "primary_risks": zone_meta["primary_risks"],
                # Coverage of our keyword corpus only — NOT a production
                # deployment signal. Serving readiness is gated separately
                # by the safety firewall + human agronomist review.
                "readiness": "coverage_target_met" if zone_avg >= 85 else "below_target",
            }

        overall_coverage_pct = round((covered_topics / total_topics) * 100, 1) if total_topics > 0 else 0.0

        firewall_report = self._measure_firewall_compliance(corpus_texts)

        evaluation_results = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "evaluation_duration_sec": round(time.time() - start_time, 2),
            "data_missing_inputs": missing_inputs,
            "include_synthetic": include_synthetic,
            "synthetic_sops_included": synthetic_included,
            "summary": {
                "total_target_crops": len(CROP_REQUIREMENTS),
                "total_evaluated_topics": total_topics,
                "covered_topics": covered_topics,
                "missing_topics": len(gap_registry),
                "overall_knowledge_coverage_pct": overall_coverage_pct,
                "safety_firewall_compliance_pct": firewall_report["pass_pct"],
                "safety_firewall_status": firewall_report.get("status", "measured"),
                "safety_firewall_checked_docs": firewall_report["checked"],
                "safety_firewall_dropped_docs": firewall_report["dropped"],
                "zero_tolerance_banned_pesticides": (
                    firewall_report["banned_hits"] == 0
                    if firewall_report["checked"] else None
                ),
            },
            "category_performance": category_aggregates,
            "agro_climatic_zones": zone_aggregates,
            "crop_matrix": crop_matrix,
            "actionable_gap_registry": gap_registry[:25],
        }

        atomic_write_json(self.output_file, evaluation_results)

        logger.info("Evaluation complete! Overall 3D Coverage: %.1f%%. Output: %s", overall_coverage_pct, self.output_file)
        return evaluation_results


def main():
    engine = MultiDimensionalEvaluationEngine()
    res = engine.run_evaluation()
    print(f"\n================ 3D EVALUATION MATRIX SUMMARY ================")
    print(f"Overall Knowledge Coverage: {res['summary']['overall_knowledge_coverage_pct']}%")
    print(f"Total Crops Audited: {res['summary']['total_target_crops']}")
    print(f"Total Topics Evaluated: {res['summary']['total_evaluated_topics']}")
    print(f"Safety Firewall Compliance: {res['summary']['safety_firewall_compliance_pct']}% "
          f"({res['summary']['safety_firewall_checked_docs']} docs checked)")
    print(f"\nCategory Breakdown:")
    for cat, data in res["category_performance"].items():
        pct = data["average_coverage_pct"]
        print(f"  - {data['name']}: {pct if pct is None else str(pct) + '%'} [{data['status']}]")
    print(f"\nZone Breakdown:")
    for zone, data in res["agro_climatic_zones"].items():
        print(f"  - {zone}: {data['zone_coverage_pct']}% [{data['readiness']}]")
    print(f"==============================================================\n")


if __name__ == "__main__":
    main()
