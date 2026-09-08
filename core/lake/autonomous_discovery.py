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
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

# Ensure root in sys.path
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.gateway.decg.gap_tracker import KnowledgeGapTracker
from core.gateway.decg.okf_schema import OKFDocument, OKFQualityValidator
from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
from core.lake.atomic import append_jsonl, append_locked, atomic_write_json, atomic_write_text, read_jsonl

logger = logging.getLogger("AutonomousDiscovery")

# Single source of truth for safety policy lives in
# core.gateway.decg.okf_schema.OKFQualityValidator (caps) and
# core.gateway.decg.safety_firewall (banned/antibiotic rules).
# This module mirrors them exactly — never forks thresholds.
CIBRC_BANNED_CHEMICALS = set(OKFQualityValidator.BANNED_CHEMICALS)
MAX_SAFE_DOSAGE_ML_PER_LITER = OKFQualityValidator.MAX_LIQUID_DOSE_ML_L
MAX_SAFE_DOSAGE_G_PER_LITER = OKFQualityValidator.MAX_SOLID_DOSE_G_L
# Antibiotics are restricted to bacterial context (NOT blanket-banned),
# mirroring OKFQualityValidator + AgronomicSafetyFirewall. The variant set is
# the canonical firewall registry (prod-grace: a private copy here previously
# missed spellings, e.g. स्ट्रेप्टोसायक्लीन).
ANTIBIOTIC_NAMES = set(AgronomicSafetyFirewall.ANTIBIOTIC_NAME_VARIANTS)
BACTERIAL_CONTEXT_TOKENS = ("bacterial", "जिवाणू", "जीवाणु", "canker", "telya", "तेल्या")

# Devanagari dose normalization so "०.३ मिली प्रति लिटर" is checked like "0.3 ml/L".
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _normalize_dose_text(text: str) -> str:
    t = text.translate(_DEVANAGARI_DIGITS)
    for mr, en in (("मिली", "ml"), ("मि.ली", "ml"), ("ग्रॅम", "g"), ("ग्राम", "g"),
                   ("किलो", "kg"), ("प्रति", "per"), ("लीटर", "L"), ("लिटर", "L")):
        t = t.replace(mr, en)
    return t


def _safe_slug(s: str) -> str:
    """Filesystem-safe slug that PRESERVES Devanagari (unlike NFKD+ASCII strips
    which collapse every Marathi name to 'unknown' and collide)."""
    s = unicodedata.normalize("NFC", s or "").lower().strip()
    s = re.sub(r"[^a-z0-9_\-\u0900-\u097F]+", "_", s).strip("_")
    # Collapse runs but keep at least the shape; fall back only when empty.
    s = re.sub(r"_+", "_", s)
    return s or "unknown"


# Matches "<value> <ml|g|gm> per|/ [<denom>] <l|liter|...>" — denom captured so
# "10 ml per 10 liters" normalizes to 1.0 ml/L instead of tripping the cap.
_DOSE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(ml|g|gm)\s*(?:per|\/)\s*(\d+(?:\.\d+)?)?\s*(l|liter|litre|ltr|lt)s?\b",
    re.IGNORECASE,
)
# Per-area units cannot be judged by per-liter caps — they must not pass silently.
_AREA_DOSE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(ml|g|gm|kg)\s*(?:per|\/)\s*(acre|ekar|एकर)",
    re.IGNORECASE,
)


def _extract_doses(norm_text: str) -> Iterator[Tuple[float, str]]:
    """Yield (per_liter_value, unit) with ml/g kept SEPARATE for per-unit caps."""
    for m in _DOSE_RE.finditer(norm_text):
        val = float(m.group(1))
        unit = m.group(2).lower()
        unit = "g" if unit == "gm" else unit
        denom = float(m.group(3)) if m.group(3) else 1.0
        if denom <= 0:
            continue
        yield val / denom, unit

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
        # v2: synthetic seeds land in staging/ — never beside verified SOPs.
        # Eval and retraining read verified/ (+legacy root files) unless
        # include_synthetic=True is passed explicitly.
        self.staging_dir = self.okf_registry_dir / "staging"
        self.verified_dir = self.okf_registry_dir / "verified"
        self.kg_triples_file = self.data_dir / "kg" / "graph_triples.jsonl"
        self.state_file = self.lake_dir / "last_acquisition.json"

        self.lake_dir.mkdir(parents=True, exist_ok=True)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.refined_dir.mkdir(parents=True, exist_ok=True)
        self.okf_registry_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.verified_dir.mkdir(parents=True, exist_ok=True)
        self.kg_triples_file.parent.mkdir(parents=True, exist_ok=True)

        self.gap_tracker = KnowledgeGapTracker(data_dir=self.data_dir)
        self.seen_hashes: Set[str] = self._load_seen_hashes()

        from core.lake.providers import AgmarknetProvider, IMDAgrometProvider, ICARProvider
        self.providers = [
            ICARProvider(),
            IMDAgrometProvider(),
            AgmarknetProvider(),
        ]

    def _document_identity(self, crop: str, item: Dict[str, Any]) -> str:
        """Version-independent document identity (F10).

        crop+pest alone collides across markets and revisions. Mandi records
        identify by market/commodity/variety/date; advisories by crop+topic.
        The content hash versions the record separately (see _generate_okf_entry).
        """
        pest = str(item.get("pest") or "general")
        source_key = self._source_identity(item)
        if pest == "mandi_price" or item.get("market"):
            parts = [
                str(crop),
                "mandi",
                str(item.get("market") or "unknown_market"),
                str(item.get("commodity") or crop),
                str(item.get("variety") or ""),
                str(item.get("arrival_date") or ""),
                source_key,
            ]
            return "_".join(p for p in parts if p)
        # Provider, record, time window and district are part of identity.
        # Two authorities can publish identical wording; collapsing one by
        # content erases corroboration and invalidates later provenance audits.
        return f"{crop}_{pest}_{source_key}"

    @staticmethod
    def _source_identity(item: Dict[str, Any]) -> str:
        """Stable, content-independent identity for a provider record."""
        record_id = str(item.get("source_record_id") or item.get("record_id") or item.get("bulletin_id") or "")
        source_url = str(item.get("source_url") or "")
        has_record_locator = bool(
            record_id
            or (source_url and any(item.get(k) for k in ("issued_at", "district", "market", "arrival_date")))
        )
        identity = {
            "provider_id": str(item.get("provider_id") or item.get("provider") or ""),
            "source_url": source_url,
            "source_record_id": record_id,
            "issued_at": str(item.get("issued_at") or ""),
            "valid_until": str(item.get("valid_until") or ""),
            "district": str(item.get("district") or ""),
            "market": str(item.get("market") or ""),
            "commodity": str(item.get("commodity") or ""),
            "variety": str(item.get("variety") or ""),
            "arrival_date": str(item.get("arrival_date") or ""),
            # A headline can change in a revision. Use it only when the
            # provider offered no stable locator for the underlying record.
            "title": "" if has_record_locator else str(item.get("title") or ""),
        }
        encoded = json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:12]

    def _ingest_identity_hash(self, item: Dict[str, Any], cleaned_content: str) -> str:
        """Deduplicate exact retries, while keeping identical content from distinct sources."""
        payload = f"{self._source_identity(item)}\0{cleaned_content}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _resolve_staging_file(self, sop_id: str, version_hash: str | None = None) -> Path:
        """Slug the SOP id Devanagari-safely and prove the result stays inside
        staging/ — farmer-derived entity names must never escape the directory
        (path traversal via '../../evil').

        F10: files are VERSIONED ({slug}_{sha8}.md). A revised bulletin is a
        new version — history is superseded, never overwritten or discarded.
        Identical content maps to the identical file (idempotent re-runs).
        """
        slug = _safe_slug(sop_id)
        name = f"{slug}_{version_hash}.md" if version_hash else f"{slug}.md"
        candidate = (self.staging_dir / name).resolve()
        base = self.okf_registry_dir.resolve()
        if candidate != base and base not in candidate.parents:
            raise ValueError(f"staging path escapes registry dir: {sop_id!r}")
        return candidate

    def _load_seen_hashes(self) -> Set[str]:
        hash_file = self.lake_dir / "ingested_hashes.txt"
        if not hash_file.exists():
            return set()
        with open(hash_file, "r", encoding="utf-8") as f:
            return set(line.strip() for line in f if line.strip())

    def _record_hash(self, text_hash: str) -> None:
        self.seen_hashes.add(text_hash)
        append_locked(self.lake_dir / "ingested_hashes.txt", text_hash)

    def clean_devanagari_text(self, text: str) -> str:
        """Cleans Devanagari script: NFC-normalizes, removes zero-width spaces."""
        if not text:
            return ""
        # NFC first: canonically equivalent sequences (e.g. decomposed vowel
        # signs) must hash and match identically everywhere Marathi appears.
        text = unicodedata.normalize("NFC", text)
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

        # Check doses with per-unit caps (ml vs g judged separately) after
        # Devanagari normalization (lowercased AFTER normalization since
        # replacements introduce ASCII capitals).
        norm = _normalize_dose_text(lower).lower()
        for per_l, unit in _extract_doses(norm):
            cap = MAX_SAFE_DOSAGE_ML_PER_LITER if unit == "ml" else MAX_SAFE_DOSAGE_G_PER_LITER
            if per_l > cap:
                violations.append(
                    f"Lethal dosage alert: {per_l:g} {unit}/L exceeds safe cap of {cap:g} {unit}/L"
                )
        # Per-area doses (per acre) cannot be validated against per-liter caps —
        # block for human review instead of passing silently.
        for m in _AREA_DOSE_RE.finditer(norm):
            violations.append(
                f"Unverifiable per-area dosage '{m.group(0).strip()}' — requires agronomist review, blocked from auto-ingest"
            )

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

        live_fetched = False
        mode_counts = {"live_api": 0, "published_document": 0, "curated_static": 0, "synthetic": 0}
        for crop in target_crops[:5]:
            discovered_knowledge = []
            for p in self.providers:
                try:
                    p_items = p.fetch_knowledge(crop)
                    if p_items:
                        discovered_knowledge.extend(p_items)
                except Exception as exc:
                    logger.warning("Provider %s failed for %s: %s", getattr(p, 'provider_id', 'unknown'), crop, exc)

            if not discovered_knowledge:
                discovered_knowledge = self._seed_pop_templates(crop)

            # F09: mode accounting covers every item (provider output AND
            # synthetic seeds). Only live_api counts as a live fetch.
            for it in discovered_knowledge:
                mode = str((it or {}).get("acquisition_mode") or "curated_static")
                if mode not in mode_counts:
                    mode = "curated_static"
                it["acquisition_mode"] = mode
                mode_counts[mode] += 1
                if mode == "live_api":
                    live_fetched = True

            for item in discovered_knowledge:
                content = item.get("content", "")

                # 2. Multilingual Normalization Gate (BEFORE hashing so ZWJ /
                # normalization variants of the same text dedup correctly).
                cleaned_content = self.clean_devanagari_text(content)
                item_hash = self._ingest_identity_hash(item, cleaned_content)

                # 1. Deduplication Gate
                if item_hash in self.seen_hashes:
                    continue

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
        static_count = mode_counts["curated_static"] + mode_counts["published_document"]
        if live_fetched and static_count:
            provenance = "mixed_live_and_static"
        elif live_fetched:
            provenance = "verified_providers"
        else:
            provenance = "synthetic_seed_templates_pending_review"
        summary = {
            "status": "dry_run" if dry_run else "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_sec": round(duration, 2),
            "target_crops_addressed": target_crops[:5],
            "new_items_ingested": 0 if dry_run else ingested_count,
            "new_items_would_ingest": ingested_count if dry_run else 0,
            "safety_filtered_items": filtered_count,
            "providers_registered": [p["id"] for p in TIER1_AGRI_PROVIDERS if p["active"]],
            "live_fetch": live_fetched,
            "acquisition_modes": mode_counts,
            "content_provenance": provenance,
        }

        if dry_run:
            logger.info("Dry run finished: %s items WOULD be ingested (no writes performed).", ingested_count)
            return summary

        # Update state file (crash-safe atomic write)
        atomic_write_json(self.state_file, {
            "last_run_iso": datetime.now(timezone.utc).isoformat(),
            "summary": summary
        })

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
                "acquisition_mode": "synthetic",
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
                "acquisition_mode": "synthetic",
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
                "acquisition_mode": "synthetic",
            }]
        return []

    def _generate_okf_entry(self, crop: str, item: Dict[str, Any], content: str, dry_run: bool = False) -> Optional[Dict[str, Any]]:
        """Stores acquired item as a structured Knowledge Graph node and SOP document.

        Synthetic seeds land in staging/ with status:draft — never beside
        verified SOPs. The filename is slugged and proven to stay inside
        staging/ (farmer-derived entity names are untrusted input).

        F10: every version is preserved ({slug}_{content_sha8}.md) with a
        versions-index entry carrying provenance (mode, source URL, fetch
        time). A revised bulletin supersedes — it never deletes history, and
        exact retries resolve to the same file (idempotent).
        """
        sop_id = self._document_identity(crop, item)
        version_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:8]
        okf_file = self._resolve_staging_file(sop_id, version_hash)
        fetched_at = str(item.get("fetched_at") or datetime.now(timezone.utc).isoformat())
        acquisition_mode = str(item.get("acquisition_mode") or "curated_static")
        source_url = str(item.get("source_url") or "")
        source_identity = self._source_identity(item)
        source_record_id = str(item.get("source_record_id") or item.get("record_id") or item.get("bulletin_id") or "")
        issued_at = str(item.get("issued_at") or "")
        valid_until = str(item.get("valid_until") or "")
        district = str(item.get("district") or "")
        synthetic_seed = bool(item.get("acquisition_mode") == "synthetic" or "synthetic" in str(item.get("authority", "")).lower())

        triple_entry = {
            "sub": crop,
            "pred": "MANAGED_BY_SOP",
            "obj": str(item.get("pest", "unknown")),
            "authority": item.get("authority", "KrushiVerse synthetic seed (UNVERIFIED)"),
            "synthetic_seed": synthetic_seed,
            "evidence": "none — requires agronomist review before serving",
            # F10: provenance reaches the original record, not just the class.
            "acquisition_mode": acquisition_mode,
            "source_url": source_url,
            "fetched_at": fetched_at,
            "source_identity": source_identity,
            "source_record_id": source_record_id or None,
            "issued_at": issued_at or None,
            "valid_until": valid_until or None,
            "district": district or None,
            "content_sha8": version_hash,
        }

        if dry_run:
            return triple_entry

        # New content version → new file (history preserved). Identical
        # content → same file (idempotent). Never skip-then-mark-seen: the
        # seen-hash gate upstream already dedups exact repeats.
        if synthetic_seed:
            provenance = "KrushiVerse SYNTHETIC SEED — NOT a verified ICAR/SAU publication. Requires agronomist review before serving to farmers."
        elif acquisition_mode == "live_api":
            provenance = "Provider-supplied live record — pending agronomist review; not yet serving eligible."
        elif acquisition_mode == "published_document":
            provenance = "Published provider document — pending agronomist review; not yet serving eligible."
        else:
            provenance = "Curated static source — pending agronomist review; not yet serving eligible."

        if not okf_file.exists():
            md_content = f"""# {item.get('title')}

**Crop**: {crop.capitalize()}
**Pest/Condition**: {item.get('pest')}
**Authority**: {item.get('authority')}
**Acquisition**: {acquisition_mode}
**Source URL**: {source_url or 'n/a'}
**Source Record ID**: {source_record_id or 'n/a'}
**Issued At**: {issued_at or 'n/a'}
**Valid Until**: {valid_until or 'n/a'}
**District**: {district or 'n/a'}
**Fetched At**: {fetched_at}
**Content SHA8**: {version_hash}
**Provenance**: {provenance}
**Status**: draft
**Ingested At**: {datetime.now(timezone.utc).isoformat()}

## Agronomic Package of Practice (PoP)
{content}
"""
            atomic_write_text(okf_file, md_content)
            # Versions index: which file is which revision of which document.
            try:
                append_jsonl(
                    self.staging_dir / "versions.jsonl",
                    {
                        "sop_id": sop_id,
                        "version": version_hash,
                        "file": okf_file.name,
                        "acquisition_mode": acquisition_mode,
                        "source_url": source_url,
                        "source_identity": source_identity,
                        "source_record_id": source_record_id or None,
                        "issued_at": issued_at or None,
                        "valid_until": valid_until or None,
                        "district": district or None,
                        "fetched_at": fetched_at,
                        "ingested_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
            except OSError as e:
                logger.warning("Failed to append version index: %s", e)

        # Append KG triple using the file's canonical sub/pred/obj schema,
        # versioned so a revised bulletin is a NEW triple version (history
        # preserved); exact (sub, pred, obj, version) retries stay idempotent.
        try:
            existing_keys = set()
            if self.kg_triples_file.exists():
                for r in read_jsonl(self.kg_triples_file):
                    existing_keys.add((
                        r.get("sub") or r.get("subject"),
                        r.get("pred") or r.get("predicate"),
                        r.get("obj") or r.get("object"),
                        r.get("content_sha8"),
                        r.get("source_identity"),
                    ))
            key = (triple_entry["sub"], triple_entry["pred"], triple_entry["obj"], version_hash, source_identity)
            if key not in existing_keys:
                append_jsonl(self.kg_triples_file, triple_entry)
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
