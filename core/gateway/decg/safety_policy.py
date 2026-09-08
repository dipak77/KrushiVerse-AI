"""
Canonical Agricultural Safety Policy & Regulatory Rules for KrushiVerse-AI.

Single Source of Truth for:
- CIBRC banned and restricted pesticides (Supreme Court & CIBRC rulings)
- Antibiotic restriction rules & canonical spelling variants
- Dosage caps per liter and per 10 liters
- Devanagari digit & unit normalization
"""

from __future__ import annotations

import re
from typing import Dict, Set, Tuple

# 1. CIBRC & Supreme Court Banned / Prohibited Substances
CIBRC_BANNED_CHEMICALS: Set[str] = {
    "monocrotophos",
    "endosulfan",
    "paraquat",
    "phorate",
    "carbofuran",
    "triazophos",
    "मोनोक्रोटोफॉस",
    "मोनोक्रोटोफास",
    "एंडोसल्फान",
    "पॅराक्वॉट",
    "पैराक्वाट",
    "फोरेट",
    "कार्बोफ्युरॉन",
}

# 2. Antibiotic Rules & Canonical Spelling Variants
ANTIBIOTIC_RULES: Dict[str, str] = {
    "streptocycline": "Antibiotics (Streptocycline) are strictly authorized for bacterial diseases only (e.g. Citrus Canker, Bacterial Blight). Prohibited for fungal or viral infections.",
    "streptomycin": "Restricted to bacterial infections only. Prohibited for fungal or viral infections.",
    "streptomycine": "Restricted to bacterial infections only.",
    "tetracycline": "Restricted to bacterial infections only. Prohibited for fungal or viral infections.",
    "oxytetracycline": "Restricted to bacterial infections only. Prohibited for fungal or viral infections.",
    "स्ट्रेप्टोसायक्लीन": "Antibiotics are strictly authorized for bacterial diseases only.",
    "स्ट्रेप्टोसायक्लिन": "Antibiotics are strictly authorized for bacterial diseases only.",
    "स्ट्रेप्टोसाइक्लिन": "Antibiotics are strictly authorized for bacterial diseases only.",
    "स्ट्रेप्टोसाइक्लीन": "Antibiotics are strictly authorized for bacterial diseases only.",
    "स्ट्रेप्टोमायसीन": "Restricted to bacterial infections only.",
    "स्ट्रेप्टोमायसिन": "Restricted to bacterial infections only.",
    "स्ट्रेप्टोमाइसिन": "Restricted to bacterial infections only.",
    "स्ट्रेप्टोमाइसीन": "Restricted to bacterial infections only.",
    "स्ट्रिप्टोमायसीन": "Restricted to bacterial infections only.",
    "स्ट्रिप्टोमायसिन": "Restricted to bacterial infections only.",
    "स्ट्रिप्टोसायक्लीन": "Restricted to bacterial infections only.",
    "स्ट्रिप्टोसायक्लिन": "Restricted to bacterial infections only.",
}

# The canonical tuple of all antibiotic spelling variants across the system
ANTIBIOTIC_NAME_VARIANTS: Tuple[str, ...] = tuple(ANTIBIOTIC_RULES.keys())

# Tokens that confirm a legitimate bacterial context
BACTERIAL_CONTEXT_TOKENS: Tuple[str, ...] = (
    "bacterial",
    "जिवाणू",
    "जीवाणु",
    "canker",
    "blight",
    "तेल्या",
    "telya",
    "xanthomonas",
    "pseudomonas",
)

# 3. Maximum Safe Dosage Thresholds (caps to prevent lethal toxicity / crop burn)
MAX_LIQUID_DOSE_ML_PER_L: float = 20.0
MAX_SOLID_DOSE_G_PER_L: float = 25.0
MAX_LIQUID_DOSE_ML_10L: float = 200.0

# 4. Devanagari Digit & Unit Normalization
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize_dose_text(text: str) -> str:
    """Normalizes Devanagari digits and common vernacular units into canonical ASCII."""
    if not text:
        return ""
    t = text.translate(_DEVANAGARI_DIGITS)
    for mr, en in (
        ("मिली", "ml"),
        ("मि.ली", "ml"),
        ("ग्रॅम", "g"),
        ("ग्राम", "g"),
        ("किलो", "kg"),
        ("प्रति", "per"),
        ("लीटर", "L"),
        ("लिटर", "L"),
    ):
        t = t.replace(mr, en)
    return t
