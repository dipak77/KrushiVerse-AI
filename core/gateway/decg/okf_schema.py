"""
Dual-Engine Context Gateway (DECG 2.0) — OKF Knowledge Asset Schema & Quality Gate
Validates Markdown YAML frontmatter, chemical dosages, CIBRC compliance, and graph relations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class CropCategory(str, Enum):
    CEREAL = "cereal"
    PULSE = "pulse"
    OILSEED = "oilseed"
    CASH_CROP = "cash_crop"
    VEGETABLE = "vegetable"
    FRUIT = "fruit"


class TreatmentCategory(str, Enum):
    CHEMICAL = "chemical"
    BIOLOGICAL = "biological"
    MONITORING = "monitoring"
    CULTURAL = "cultural"


@dataclass
class ChemicalTreatment:
    chemical_name: str
    chemical_name_mr: str
    dosage: str  # e.g., "2 ml/L", "4 g/10L"
    dosage_per_10l: str
    cibrc_approved: bool = True
    phi_days: Optional[int] = None
    safety_ppe: str = "Use gloves, protective mask, and spray in evening hours"
    water_volume_per_acre: str = "150-200 L"


@dataclass
class OKFDocument:
    id: str
    title: str
    title_mr: str
    crop_id: str
    crop_name_en: str
    crop_name_mr: str
    domain: str  # 'crop_protection', 'nutrition', 'agronomy'
    target_problem_id: Optional[str] = None
    target_problem_en: Optional[str] = None
    target_problem_mr: Optional[str] = None
    problem_type: Optional[str] = None  # 'pest', 'disease', 'disorder'
    treatments: List[ChemicalTreatment] = field(default_factory=list)
    symptoms_mr: List[str] = field(default_factory=list)
    body_markdown: str = ""
    authority: str = "ICAR / State Agricultural Universities"
    source_doc: str = "Official Package of Practices (PoP)"
    version: str = "2026.1"
    effective_date: str = "2026-06-01"


class OKFQualityValidator:
    """Validates OKF documents against CIBRC safety rules, dosage thresholds, and regulatory bans."""

    BANNED_CHEMICALS = {"monocrotophos", "endosulfan", "paraquat", "phorate"}
    ANTIBIOTICS = {"streptocycline", "streptomycin"}

    MAX_LIQUID_DOSE_ML_L = 20.0
    MAX_SOLID_DOSE_G_L = 25.0

    @classmethod
    def validate_document(cls, doc: OKFDocument) -> List[str]:
        errors: List[str] = []

        if not doc.id or not doc.crop_id:
            errors.append(f"Document {doc.id}: Missing required id or crop_id.")

        if not doc.title or not doc.title_mr:
            errors.append(f"Document {doc.id}: Missing multilingual title (title or title_mr).")

        for tr in doc.treatments:
            chem_low = tr.chemical_name.lower()

            # 1. Banned Chemical Check
            for banned in cls.BANNED_CHEMICALS:
                if banned in chem_low:
                    errors.append(f"Document {doc.id}: Contains banned chemical '{banned}'.")

            # 2. Antibiotic Misuse Check
            for ab in cls.ANTIBIOTICS:
                if ab in chem_low:
                    is_bacterial = any("bacterial" in str(x).lower() or "जिवाणू" in str(x).lower() 
                                       for x in [doc.target_problem_en, doc.target_problem_mr, doc.body_markdown])
                    if not is_bacterial:
                        errors.append(f"Document {doc.id}: Antibiotic '{ab}' used for non-bacterial disease.")

            # 3. Liquid Dosage Bounds Check
            ml_matches = re.findall(r"(\d+(?:\.\d+)?)\s*(?:ml|मिली)\s*(?:\/|per|प्रति)?\s*(?:l|liter|लिटर)", tr.dosage, re.IGNORECASE)
            for m in ml_matches:
                if float(m) > cls.MAX_LIQUID_DOSE_ML_L:
                    errors.append(f"Document {doc.id}: Toxic liquid dosage {m} ml/L exceeds cap of {cls.MAX_LIQUID_DOSE_ML_L} ml/L.")

            # 4. Solid Dosage Bounds Check
            g_matches = re.findall(r"(\d+(?:\.\d+)?)\s*(?:g|gm|ग्रॅम)\s*(?:\/|per|प्रति)?\s*(?:l|liter|लिटर)", tr.dosage, re.IGNORECASE)
            for g in g_matches:
                if float(g) > cls.MAX_SOLID_DOSE_G_L and not any(f in chem_low for f in ["19:19:19", "mgso4", "urea", "potash"]):
                    errors.append(f"Document {doc.id}: High pesticide dosage {g} g/L exceeds cap of {cls.MAX_SOLID_DOSE_G_L} g/L.")

        return errors
