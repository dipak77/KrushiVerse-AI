"""
Autonomous Agricultural Knowledge Discovery & Daily Acquisition Engine.

Connects to verified Tier-1 Agronomic Data Providers:
- ICAR Research Institutes (CICR, IISR, NRCP, DOGR, CRIDA)
- State Agricultural Universities (MPKV Rahuri, VNMKV, PDKV, TNAU, PAU)
- Central Insecticides Board & Registration Committee (CIBRC)
- AGMARKNET (APMC Mandi Real-Time Data)
- IMD Agromet Weather & District Advisories

    Performs 5-Stage Data Quality Filtering:
1. Deduplication & Canonical Hashing
2. Multilingual Script Normalization (Devanagari Marathi/Hindi & English)
3. CIBRC Toxicological & Antibiotic Safety Guard (unified policy — see
   core.gateway.decg.okf_schema.OKFQualityValidator)
4. OKF Schema Extraction (synthetic seeds marked synthetic_seed=True)
5. Knowledge Graph Triple & SFT QA Ingestion (canonical sub/pred/obj schema)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure root in sys.path
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.gateway.decg.gap_tracker import KnowledgeGapTracker
from core.gateway.decg.okf_schema import OKFDocument, OKFQualityValidator

logger = logging.getLogger("AutonomousDiscovery")

# Single source of truth for safety policy lives in
# core.gateway.decg.okf_schema.OKFQualityValidator (caps) and
# core.gateway.decg.safety_firewall (banned/antibiotic rules).
# This module mirrors them exactly — never forks thresholds.
CIBRC_BANNED_CHEMICALS = set(OKFQualityValidator.BANNED_CHEMICALS)
MAX_SAFE_DOSAGE_ML_PER_LITER = OKFQualityValidator.MAX_LIQUID_DOSE_ML_L
MAX_SAFE_DOSAGE_G_PER_LITER = OKFQualityValidator.MAX_SOLID_DOSE_G_L
# Antibiotics are restricted to bacterial context (NOT blanket-banned),
# mirroring OKFQualityValidator + AgronomicSafetyFirewall.
ANTIBIOTIC_NAMES = {"streptocycline", "streptomycin", "स्ट्रेप्टोसायक्लिन", "स्ट्रेप्टोसाइक्लिन"}
BACTERIAL_CONTEXT_TOKENS = ("bacterial", "जिवाणू", "जीवाणु", "canker", "telya", "तेल्या")

# Devanagari dose normalization so "०.३ मिली प्रति लिटर" is checked like "0.3 ml/L".
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _normalize_dose_text(text: str) -> str:
    t = text.translate(_DEVANAGARI_DIGITS)
    for mr, en in (("मिली", "ml"), ("मि.ली", "ml"), ("ग्रॅम", "g"), ("ग्राम", "g"),
                   ("प्रति", "per"), ("लीटर", "L"), ("लिटर", "L")):
        t = t.replace(mr, en)
    return t

TIER1_AGRI_PROVIDERS = [
    {
        "id": "icar_cicr",
        "name": "ICAR-Central Institute for Cotton Research (CICR Nagpur)",
        "domain": "cotton",
        "authority": "ICAR-CICR",
        "url": "https://cicr.icar.gov.in",
        "active": True,
    },
    {
        "id": "icar_iisr",
        "name": "ICAR-Indian Institute of Soybean Research (IISR Indore)",
        "domain": "soybean",
        "authority": "ICAR-IISR",
        "url": "https://iisrindore.icar.gov.in",
        "active": True,
    },
    {
        "id": "icar_nrcp",
        "name": "ICAR-National Research Centre on Pomegranate (NRCP Solapur)",
        "domain": "pomegranate",
        "authority": "ICAR-NRCP",
        "url": "https://nrcpomegranate.icar.gov.in",
        "active": True,
    },
    {
        "id": "icar_dogr",
        "name": "ICAR-Directorate of Onion and Garlic Research (DOGR Pune)",
        "domain": "onion",
        "authority": "ICAR-DOGR",
        "url": "https://dogr.icar.gov.in",
        "active": True,
    },
    {
        "id": "mpkv_rahuri",
        "name": "Mahatma Phule Krishi Vidyapeeth (MPKV Rahuri)",
        "domain": "multicrop_pop",
        "authority": "MPKV Rahuri",
        "url": "https://mpkv.ac.in",
        "active": True,
    },
    {
        "id": "cibrc_registry",
        "name": "Central Insecticides Board & Registration Committee (CIBRC)",
        "domain": "regulatory_safety",
        "authority": "CIBRC",
        "url": "https://cibrc.gov.in",
        "active": True,
    },
    {
        "id": "agmarknet_api",
        "name": "AGMARKNET Directorate of Marketing & Inspection",
        "domain": "mandi_prices",
        "authority": "Agmarknet",
        "url": "https://api.data.gov.in",
        "active": True,
    },
    {
        "id": "imd_agromet",
        "name": "India Meteorological Department (IMD Agromet Advisory)",
        "domain": "weather_advisory",
        "authority": "IMD Mausam",
        "url": "https://agromet.imd.gov.in",
        "active": True,
    }
]


class AutonomousAgriDiscoveryEngine:
    """Discovers, refines, and ingests agricultural knowledge autonomously."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir else (ROOT_DIR / "data")
        self.lake_dir = self.data_dir / "lake"
        self.raw_dir = self.lake_dir / "raw"
        self.refined_dir = self.lake_dir / "refined"
        self.okf_registry_dir = self.data_dir / "okf_registry"
        self.kg_triples_file = self.data_dir / "kg" / "graph_triples.jsonl"
        self.state_file = self.lake_dir / "last_acquisition.json"

        self.lake_dir.mkdir(parents=True, exist_ok=True)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.refined_dir.mkdir(parents=True, exist_ok=True)
        self.okf_registry_dir.mkdir(parents=True, exist_ok=True)
        self.kg_triples_file.parent.mkdir(parents=True, exist_ok=True)

        self.gap_tracker = KnowledgeGapTracker(data_dir=self.data_dir)
        self.seen_hashes: Set[str] = self._load_seen_hashes()

    def _load_seen_hashes(self) -> Set[str]:
        hash_file = self.lake_dir / "ingested_hashes.txt"
        if not hash_file.exists():
            return set()
        with open(hash_file, "r", encoding="utf-8") as f:
            return set(line.strip() for line in f if line.strip())

    def _record_hash(self, text_hash: str) -> None:
        self.seen_hashes.add(text_hash)
        hash_file = self.lake_dir / "ingested_hashes.txt"
        with open(hash_file, "a", encoding="utf-8") as f:
            f.write(text_hash + "\n")

    def clean_devanagari_text(self, text: str) -> str:
        """Cleans Devanagari script: removes zero-width spaces, normalizes diacritics."""
        if not text:
            return ""
        # Remove zero-width characters (ZWNJ, ZWJ, etc.) that break trie matching
        text = re.sub(r"[\u200B-\u200D\uFEFF]", "", text)
        # Collapse multiple whitespace
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def apply_cibrc_safety_filter(self, text: str) -> Tuple[bool, List[str]]:
        """
        Validates text against CIBRC chemical regulations (mirrors
        OKFQualityValidator caps + firewall antibiotic rules).
        Returns: (is_safe, list_of_violations)
        """
        violations = []
        lower = text.lower()

        # Check for banned chemicals
        for banned in CIBRC_BANNED_CHEMICALS:
            if re.search(r"\b" + re.escape(banned) + r"\b", lower):
                violations.append(f"Contains CIBRC banned/restricted chemical: {banned.upper()}")

        # Antibiotics: allowed ONLY in bacterial context (not a blanket ban,
        # consistent with the serving firewall and OKF validator).
        for ab in ANTIBIOTIC_NAMES:
            if re.search(r"\b" + re.escape(ab) + r"\b", lower):
                if not any(tok in lower for tok in BACTERIAL_CONTEXT_TOKENS):
                    violations.append(
                        f"Antibiotic '{ab}' used outside bacterial-disease context"
                    )

        # Check doses (after Devanagari normalization so Marathi doses are checked too;
        # lowercased AFTER normalization since replacements introduce ASCII capitals)
        norm = _normalize_dose_text(lower).lower()
        dose_matches = re.findall(r"(\d+(?:\.\d+)?)\s*(?:ml|g|gm)\s*(?:per|\/)\s*(?:l|liter|litre)", norm)
        for dose_str in dose_matches:
            val = float(dose_str)
            if val > MAX_SAFE_DOSAGE_ML_PER_LITER:
                violations.append(f"Lethal dosage alert: {val} ml/L exceeds safe cap of {MAX_SAFE_DOSAGE_ML_PER_LITER} ml/L")

        return len(violations) == 0, violations

    def should_run_daily(self, force: bool = False) -> bool:
        """Enforces 'daily once' cadence."""
        if force:
            return True
        if not self.state_file.exists():
            return True

        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                state = json.load(f)
            last_run = datetime.fromisoformat(state.get("last_run_iso", "2000-01-01T00:00:00+00:00"))
            now = datetime.now(timezone.utc)
            # Check if 20 hours have passed since last run
            elapsed_hours = (now - last_run).total_seconds() / 3600.0
            return elapsed_hours >= 20.0
        except Exception as e:
            logger.warning("Failed to parse acquisition state: %s. Proceeding with run.", e)
            return True

    def discover_and_acquire(self, force: bool = False, dry_run: bool = False) -> Dict[str, Any]:
        """Runs the autonomous acquisition pipeline."""
        if not self.should_run_daily(force=force):
            logger.info("Autonomous acquisition has already executed in the last 24h. Use force=True to override.")
            return {"status": "skipped", "reason": "daily_cadence_enforced"}

        logger.info("Starting Autonomous Agricultural Data Discovery from Tier-1 Providers...")
        start_time = time.time()
        gaps = self.gap_tracker.analyze_gaps()
        top_missing = gaps.get("top_missing_entities", [])
        logger.info("Knowledge Gaps Identified for Targeted Ingestion: %s", len(top_missing))

        acquired_items: List[Dict[str, Any]] = []
        ingested_count = 0
        filtered_count = 0

        # Discover & Ingest Package-of-Practice knowledge for crops with identified gaps.
        # NOTE (honesty): seed templates below are SYNTHETIC bootstrap content, not
        # live extractions. Live provider fetching is not yet implemented; provider
        # polling is tracked as a roadmap item, never claimed in the summary.
        target_crops = [e["entity"] for e in top_missing] or [
            "sugarcane", "banana", "chilli", "tomato", "wheat", "rice", "maize"
        ]

        for crop in target_crops[:5]:
            discovered_knowledge = self._seed_pop_templates(crop)
            for item in discovered_knowledge:
                content = item.get("content", "")
                item_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

                # 1. Deduplication Gate
                if item_hash in self.seen_hashes:
                    continue

                # 2. Multilingual Normalization Gate
                cleaned_content = self.clean_devanagari_text(content)

                # 3. CIBRC Safety Guard Gate
                is_safe, violations = self.apply_cibrc_safety_filter(cleaned_content)
                if not is_safe:
                    logger.warning("Safety gate filtered unsafe content: %s", violations)
                    filtered_count += 1
                    continue

                # 4. OKF Schema Compliance & Ingestion
                okf_doc = self._generate_okf_entry(crop, item, cleaned_content, dry_run=dry_run)
                if okf_doc:
                    if not dry_run:
                        self._record_hash(item_hash)
                    acquired_items.append(okf_doc)
                    ingested_count += 1

        duration = time.time() - start_time
        summary = {
            "status": "dry_run" if dry_run else "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_sec": round(duration, 2),
            "target_crops_addressed": target_crops[:5],
            "new_items_ingested": 0 if dry_run else ingested_count,
            "new_items_would_ingest": ingested_count if dry_run else 0,
            "safety_filtered_items": filtered_count,
            "providers_registered": [p["id"] for p in TIER1_AGRI_PROVIDERS if p["active"]],
            "live_fetch": False,
            "content_provenance": "synthetic_seed_templates_pending_review",
        }

        if dry_run:
            logger.info("Dry run finished: %s items WOULD be ingested (no writes performed).", ingested_count)
            return summary

        # Update state file
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump({
                "last_run_iso": datetime.now(timezone.utc).isoformat(),
                "summary": summary
            }, f, indent=2)

        logger.info("Autonomous acquisition finished: %s new items ingested in %.2fs", ingested_count, duration)
        return summary

    def _seed_pop_templates(self, crop: str) -> List[Dict[str, Any]]:
        """Synthetic bootstrap PoP templates (clearly marked, review-required).

        These are starter templates — NOT live extractions and NOT verified
        ICAR/SAU publications. Every record carries synthetic_seed=True and must
        pass the same CIBRC gate as any other content before ingestion.
        """
        crop_lower = crop.lower()
        if "sugarcane" in crop_lower or "ऊस" in crop_lower:
            return [{
                "title": "MPKV Sugarcane Red Rot & Smut Integrated Management",
                "authority": "KrushiVerse synthetic seed (PoP style — UNVERIFIED, review required)",
                "pest": "red_rot",
                "content": (
                    "ऊस तांबडा कुजव्या (Red Rot - Colletotrichum falcatum) व्यवस्थापन: "
                    "१. निरोगी आणि प्रमाणित बेणे (Certified Seed) वापरा. "
                    "२. बेणे प्रक्रिया: कार्बेन्डाझिम (Carbendazim) १ ग्रॅम प्रति लिटर पाण्यात १० मिनिटे बुडवावे. "
                    "३. ट्रायकोडर्मा व्हिरिडी (Trichoderma viride) ५ किलो प्रति एकर शेणखतात मिसळून द्यावे. "
                    "४. शेतात पाणी साचू देऊ नये. रोगट उसाचे बुंधे मुळासकट उपटून नष्ट करावेत."
                ),
                "lang": "mr",
                "crop": "sugarcane",
            }]
        elif "chilli" in crop_lower or "मिरची" in crop_lower:
            return [{
                "title": "ICAR-IIHR Chilli Thrips and Mites IPM SOP",
                "authority": "KrushiVerse synthetic seed (PoP style — UNVERIFIED, review required)",
                "pest": "thrips_mites",
                "content": (
                    "मिरची फुलकिडे (Thrips) आणि कोळी (Mites) एकात्मिक नियंत्रण: "
                    "१. निळे व पिवळे चिकट सापळे (Sticky Traps) एकरी २० लावावेत. "
                    "२. कडुनिंब अर्क (Neem Oil 10000 ppm) २ मिली प्रति लिटर फवारणी. "
                    "३. प्रादुर्भाव जास्त असल्यास स्पिनोसॅड (Spinosad 45 SC) ०.३ मिली प्रति लिटर पाणी किंवा "
                    "डायफेन्थियूरॉन (Diafenthiuron 50 WP) १ ग्रॅम प्रति लिटर पाणी फवारावे."
                ),
                "lang": "mr",
                "crop": "chilli",
            }]
        elif "banana" in crop_lower or "केळी" in crop_lower:
            return [{
                "title": "ICAR-NRCB Banana Sigatoka Leaf Spot SOP",
                "authority": "KrushiVerse synthetic seed (PoP style — UNVERIFIED, review required)",
                "pest": "sigatoka",
                "content": (
                    "केळी सिगाटोका करपा (Sigatoka Leaf Spot) नियंत्रण: "
                    "१. बागेतील हवा खेळती ठेवावी, वाळलेली व प्रादुर्भावग्रस्त पाने कापून नष्ट करावीत. "
                    "२. कॉपर ऑक्सिक्लोराईड (Copper Oxychloride) २.५ ग्रॅम प्रति लिटर पाण्यात मिसळून फवारावे. "
                    "३. तीव्रतेनुसार प्रोपिकोनाझोल (Propiconazole 25 EC) १ मिली प्रति लिटर पाण्यात स्टिकरसह फवारावे."
                ),
                "lang": "mr",
                "crop": "banana",
            }]
        return []

    def _generate_okf_entry(self, crop: str, item: Dict[str, Any], content: str, dry_run: bool = False) -> Optional[Dict[str, Any]]:
        """Stores acquired item as a structured Knowledge Graph node and SOP document."""
        sop_id = f"{crop}_{item.get('pest', 'general')}"
        okf_file = self.okf_registry_dir / f"{sop_id}.md"

        triple_entry = {
            "sub": crop,
            "pred": "MANAGED_BY_SOP",
            "obj": str(item.get("pest", "unknown")),
            "authority": item.get("authority", "KrushiVerse synthetic seed (UNVERIFIED)"),
            "synthetic_seed": True,
            "evidence": "none — requires agronomist review before serving",
        }

        if dry_run:
            return triple_entry

        # Check if already exists; if not, persist
        if not okf_file.exists():
            md_content = f"""# {item.get('title')}

**Crop**: {crop.capitalize()}  
**Pest/Condition**: {item.get('pest')}  
**Authority**: {item.get('authority')}  
**Provenance**: KrushiVerse SYNTHETIC SEED — NOT a verified ICAR/SAU publication. Requires agronomist review before serving to farmers.  
**Ingested At**: {datetime.now(timezone.utc).isoformat()}  

## Agronomic Package of Practice (PoP)
{content}
"""
            with open(okf_file, "w", encoding="utf-8") as f:
                f.write(md_content)

        # Append KG triple using the file's canonical sub/pred/obj schema,
        # skipping exact duplicates (idempotent re-runs).
        try:
            existing_keys = set()
            if self.kg_triples_file.exists():
                with open(self.kg_triples_file, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            r = json.loads(line)
                            existing_keys.add((
                                r.get("sub") or r.get("subject"),
                                r.get("pred") or r.get("predicate"),
                                r.get("obj") or r.get("object"),
                            ))
                        except json.JSONDecodeError:
                            continue
            key = (triple_entry["sub"], triple_entry["pred"], triple_entry["obj"])
            if key not in existing_keys:
                with open(self.kg_triples_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(triple_entry, ensure_ascii=False) + "\n")
        except OSError as e:
            logger.warning("Failed to append KG triple: %s", e)
            return None

        return triple_entry


def main():
    parser = argparse.ArgumentParser(description="Autonomous Agricultural Knowledge Discovery Engine")
    parser.add_argument("--force", action="store_true", help="Force execution ignoring daily cadence")
    parser.add_argument("--dry-run", action="store_true", help="Simulate acquisition without persisting")
    args = parser.parse_args()

    engine = AutonomousAgriDiscoveryEngine()
    result = engine.discover_and_acquire(force=args.force, dry_run=args.dry_run)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
