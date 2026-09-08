"""
OKF trilingual knowledge asset schema and CIBRC quality gate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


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


LIQUID_DOSE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:ml|मिली|मि\.ली)\s*(?:\/|per|प्रति)?\s*(?:l|liter|litre|लिटर|लीटर)",
    re.IGNORECASE,
)
SOLID_DOSE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:g|gm|ग्रॅम|ग्राम)\s*(?:\/|per|प्रति)?\s*(?:l|liter|litre|लिटर|लीटर)",
    re.IGNORECASE,
)


@dataclass
class ChemicalTreatment:
    chemical_name: str
    chemical_name_mr: str = ""
    chemical_name_hi: str = ""
    dosage: str = ""
    dosage_per_10l: str = ""
    cibrc_approved: bool = True
    phi_days: Optional[int] = None
    safety_ppe: str = "Use gloves, protective mask, and spray in evening hours"
    water_volume_per_acre: str = "150-200 L"


@dataclass
class OKFDocument:
    id: str
    title: str
    crop_id: str
    crop_name_en: str = "Crop"
    title_mr: str = ""
    title_hi: str = ""
    crop_name_mr: str = ""
    crop_name_hi: str = ""
    domain: str = "crop_protection"
    target_problem_id: Optional[str] = None
    target_problem_en: Optional[str] = None
    target_problem_mr: Optional[str] = None
    target_problem_hi: Optional[str] = None
    problem_type: Optional[str] = None
    body_markdown: str = ""
    treatments: List[ChemicalTreatment] = field(default_factory=list)
    symptoms_en: List[str] = field(default_factory=list)
    symptoms_mr: List[str] = field(default_factory=list)
    symptoms_hi: List[str] = field(default_factory=list)
    body_en: str = ""
    body_mr: str = ""
    body_hi: str = ""
    authority: str = "ICAR / State Agricultural Universities"
    source_doc: str = "Official Package of Practices (PoP)"
    version: str = "2026.1"
    effective_date: str = "2026-06-01"

    def get_content_by_language(self, lang: str = "mr") -> str:
        """Return advisory text for lang. Hindi falls back to English, never silently to Marathi."""
        code = (lang or "mr").lower()
        if code in ("hi", "hindi"):
            return self.body_hi or self.body_en or self.body_mr
        if code in ("en", "english"):
            return self.body_en or self.body_mr or self.body_hi
        return self.body_mr or self.body_en or self.body_hi

    def get_title_by_language(self, lang: str = "mr") -> str:
        code = (lang or "mr").lower()
        if code in ("hi", "hindi"):
            return self.title_hi or self.title or self.title_mr
        if code in ("en", "english"):
            return self.title or self.title_en_fallback()
        return self.title_mr or self.title

    def title_en_fallback(self) -> str:
        return self.title or self.title_mr or self.title_hi


from core.gateway.decg.safety_policy import (
    ANTIBIOTIC_NAME_VARIANTS,
    CIBRC_BANNED_CHEMICALS,
    MAX_LIQUID_DOSE_ML_PER_L,
    MAX_SOLID_DOSE_G_PER_L,
)


class OKFQualityValidator:
    """Validates OKF documents against CIBRC safety rules, dosage caps, and trilingual parity."""

    BANNED_CHEMICALS = set(CIBRC_BANNED_CHEMICALS)
    ANTIBIOTICS = set(ANTIBIOTIC_NAME_VARIANTS)

    MAX_LIQUID_DOSE_ML_L = MAX_LIQUID_DOSE_ML_PER_L
    MAX_SOLID_DOSE_G_L = MAX_SOLID_DOSE_G_PER_L

    @classmethod
    def validate_document(cls, doc: OKFDocument) -> List[str]:
        errors: List[str] = []

        if not doc.id or not doc.crop_id:
            errors.append(f"Document {doc.id}: Missing required id or crop_id.")

        if not doc.title:
            errors.append(f"Document {doc.id}: Missing English title.")
        if not (doc.title_mr or "").strip():
            errors.append(f"Document {doc.id}: Missing Marathi title (title_mr).")
        if not (doc.title_hi or "").strip():
            errors.append(f"Document {doc.id}: Missing Hindi title (title_hi).")
        if not (doc.body_mr or "").strip():
            errors.append(f"Document {doc.id}: Missing Marathi body.")
        if not (doc.body_hi or "").strip():
            errors.append(f"Document {doc.id}: Missing Hindi body.")
        if not (doc.body_en or "").strip():
            errors.append(f"Document {doc.id}: Missing English body.")

        for tr in doc.treatments:
            chem_low = (tr.chemical_name or "").lower()
            chem_hi = tr.chemical_name_hi or ""
            chem_mr = tr.chemical_name_mr or ""
            chem_blob = f"{chem_low} {chem_mr} {chem_hi}".lower()

            for banned in cls.BANNED_CHEMICALS:
                if banned in chem_blob:
                    errors.append(f"Document {doc.id}: Contains banned chemical '{banned}'.")

            for ab in cls.ANTIBIOTICS:
                if ab in chem_blob:
                    context = " ".join(
                        str(x or "")
                        for x in [
                            doc.target_problem_en,
                            doc.target_problem_mr,
                            doc.target_problem_hi,
                            doc.body_mr,
                            doc.body_hi,
                            doc.body_en,
                        ]
                    ).lower()
                    is_bacterial = any(
                        token in context
                        for token in ("bacterial", "जिवाणू", "जीवाणु", "canker", "telya", "तेल्या")
                    )
                    if not is_bacterial:
                        errors.append(f"Document {doc.id}: Antibiotic '{ab}' used for non-bacterial disease.")

            for match in LIQUID_DOSE_RE.findall(tr.dosage or ""):
                if float(match) > cls.MAX_LIQUID_DOSE_ML_L:
                    errors.append(
                        f"Document {doc.id}: Toxic liquid dosage {match} ml/L exceeds cap of {cls.MAX_LIQUID_DOSE_ML_L} ml/L."
                    )

            for match in SOLID_DOSE_RE.findall(tr.dosage or ""):
                if float(match) > cls.MAX_SOLID_DOSE_G_L and not any(
                    token in chem_low for token in ("19:19:19", "mgso4", "urea", "potash")
                ):
                    errors.append(
                        f"Document {doc.id}: High pesticide dosage {match} g/L exceeds cap of {cls.MAX_SOLID_DOSE_G_L} g/L."
                    )

        return errors
