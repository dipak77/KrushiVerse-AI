"""
Dual-Engine Context Gateway (DECG 2.0) — Phase 4: Agronomic Safety Firewall
Enforces zero-hallucination dosage bounds, CIBRC chemical label rules, and pathogen-chemical compliance.
"""

from __future__ import annotations

import logging
import re
from typing import List, Tuple

from core.gateway.decg.types import RetrievedDocument, SafetyViolation

logger = logging.getLogger("DECG_SafetyFirewall")


class AgronomicSafetyFirewall:
    """
    Evaluates retrieved knowledge chunks and generated suggestions against strict
    agronomic and regulatory safety rules.
    """

    BANNED_OR_RESTRICTED_CHEMICALS = {
        "monocrotophos": "Banned for use on vegetables and pulses by CIBRC.",
        "मोनोक्रोटोफॉस": "Banned for use on vegetables and pulses by CIBRC.",
        "endosulfan": "Completely banned in India under Supreme Court ruling.",
        "एंडोसल्फान": "Completely banned in India under Supreme Court ruling.",
        "paraquat": "Highly toxic; restricted strictly to certified non-crop plantation use.",
        "phorate": "Banned/restricted high-toxicity granule; prohibited on short-cycle vegetables.",
    }

    ANTIBIOTIC_RULES = {
        "streptocycline": "Antibiotics (Streptocycline) are strictly authorized for bacterial diseases only (e.g. Citrus Canker, Bacterial Blight). Prohibited for fungal or viral infections.",
        "streptomycin": "Restricted to bacterial infections only.",
        "स्ट्रेप्टोसायक्लिन": "Antibiotics are strictly authorized for bacterial diseases only.",
        "स्ट्रेप्टोसाइक्लिन": "Antibiotics are strictly authorized for bacterial diseases only.",
    }

    # Max safe threshold per liter of water
    MAX_LIQUID_DOSE_ML_PER_L = 20.0
    MAX_SOLID_DOSE_G_PER_L = 25.0

    def __init__(self):
        # Regex patterns for dosage extraction
        unit_l = r"(?:l|liter|litre|लिटर|लीटर)"
        self.ml_per_l_pattern = re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:ml|मिली|मि\.ली)\s*(?:per|\/|प्रति)?\s*{unit_l}",
            re.IGNORECASE,
        )
        self.g_per_l_pattern = re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:g|gm|ग्रॅम|ग्राम)\s*(?:per|\/|प्रति)?\s*{unit_l}",
            re.IGNORECASE,
        )
        self.ml_per_10l_pattern = re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:ml|मिली)\s*(?:per|\/|प्रति)?\s*10\s*{unit_l}",
            re.IGNORECASE,
        )

    def validate_document(self, doc: RetrievedDocument) -> Tuple[bool, List[SafetyViolation]]:
        """
        Validates a retrieved document chunk against all safety gates.
        Returns (is_valid, list_of_violations).
        """
        violations: List[SafetyViolation] = []
        content_low = doc.content.lower()

        # 1. Banned Chemical Check
        for chem, reason in self.BANNED_OR_RESTRICTED_CHEMICALS.items():
            if chem in content_low:
                violations.append(
                    SafetyViolation(
                        code="BANNED_CHEMICAL_VIOLATION",
                        description=f"Prohibited chemical '{chem}' found in {doc.id}: {reason}",
                        severity="CRITICAL",
                        flagged_token=chem,
                        action_taken="DROPPED"
                    )
                )

        # 2. Antibiotic Misuse Check
        for antibiotic, rule in self.ANTIBIOTIC_RULES.items():
            if antibiotic in content_low:
                # If associated with viral (mosaic) or fungal (mildew, rust, blight) without bacterial mention
                is_viral_or_fungal = any(
                    k in content_low for k in ["mosaic", "मोझॅक", "मोजेक", "virus", "भुरी", "mildew", "rust", "तांबेरा"]
                )
                has_bacterial = any(
                    k in content_low for k in ["bacterial", "जिवाणू", "जीवाणु", "canker", "blight", "तेल्या"]
                )
                if is_viral_or_fungal and not has_bacterial:
                    violations.append(
                        SafetyViolation(
                            code="ANTIBIOTIC_MISUSE",
                            description=f"Antibiotic '{antibiotic}' improperly prescribed for non-bacterial disease: {rule}",
                            severity="CRITICAL",
                            flagged_token=antibiotic,
                            action_taken="DROPPED"
                        )
                    )

        # 3. Dosage Bounds Check (Liquid ml/L)
        for match in self.ml_per_l_pattern.finditer(content_low):
            val = float(match.group(1))
            if val > self.MAX_LIQUID_DOSE_ML_PER_L:
                violations.append(
                    SafetyViolation(
                        code="LETHAL_OVERDOSE_LIQUID",
                        description=f"Hazardous liquid dosage detected: {val} ml/L exceeds safe cap of {self.MAX_LIQUID_DOSE_ML_PER_L} ml/L.",
                        severity="CRITICAL",
                        flagged_token=f"{val} ml/L",
                        action_taken="DROPPED"
                    )
                )

        # 4. Dosage Bounds Check (Solid g/L)
        for match in self.g_per_l_pattern.finditer(content_low):
            val = float(match.group(1))
            # Distinguish foliar macro-fertilizers (e.g., 19:19:19 @ 10g/L) vs high-concentration toxic chemicals
            if val > self.MAX_SOLID_DOSE_G_PER_L and not any(f in content_low for f in ["19:19:19", "12:61:00", "00:52:34", "mgso4", "urea"]):
                violations.append(
                    SafetyViolation(
                        code="LETHAL_OVERDOSE_SOLID",
                        description=f"Hazardous solid pesticide dosage detected: {val} g/L exceeds safe cap of {self.MAX_SOLID_DOSE_G_PER_L} g/L.",
                        severity="CRITICAL",
                        flagged_token=f"{val} g/L",
                        action_taken="DROPPED"
                    )
                )

        # 5. Dosage Bounds Check (ml / 10L)
        for match in self.ml_per_10l_pattern.finditer(content_low):
            val = float(match.group(1))
            if val > (self.MAX_LIQUID_DOSE_ML_PER_L * 10):  # > 200 ml / 10L
                violations.append(
                    SafetyViolation(
                        code="LETHAL_OVERDOSE_10L",
                        description=f"Hazardous spray dosage: {val} ml / 10L exceeds safety limit.",
                        severity="CRITICAL",
                        flagged_token=f"{val} ml/10L",
                        action_taken="DROPPED"
                    )
                )

        is_valid = len(violations) == 0
        return is_valid, violations

    def filter_documents(self, documents: List[RetrievedDocument]) -> Tuple[List[RetrievedDocument], List[SafetyViolation]]:
        """
        Filters a list of retrieved documents, discarding any unsafe or non-compliant chunks.
        """
        safe_docs = []
        all_violations = []

        for doc in documents:
            is_valid, violations = self.validate_document(doc)
            if is_valid:
                doc.dosage_verified = True
                safe_docs.append(doc)
            else:
                all_violations.extend(violations)
                logger.warning(f"Discarding unsafe document chunk '{doc.id}' due to {len(violations)} safety violations.")

        return safe_docs, all_violations
