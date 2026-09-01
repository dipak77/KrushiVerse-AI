"""
Dual-Engine Context Gateway (DECG 2.0) — Vernacular Agri Trie & Normalizer
High-performance in-memory prefix trie and exact matching dictionary for Marathi, Hindi, and English.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple


class VernacularAgriTrie:
    """Fast entity extraction and keyword normalization engine for multilingual agriculture domain."""

    DEFAULT_ENTITIES = [
        # Crops
        ("कापूस", "cotton", "crop", "कपाशी / Cotton"),
        ("कपाशी", "cotton", "crop", "कपाशी / Cotton"),
        ("cotton", "cotton", "crop", "Cotton"),
        ("सोयाबीन", "soybean", "crop", "सोयाबीन / Soybean"),
        ("soybean", "soybean", "crop", "Soybean"),
        ("सोया", "soybean", "crop", "Soybean"),
        ("ऊस", "sugarcane", "crop", "ऊस / Sugarcane"),
        ("sugarcane", "sugarcane", "crop", "Sugarcane"),
        ("टोमॅटो", "tomato", "crop", "टोमॅटो / Tomato"),
        ("tomato", "tomato", "crop", "Tomato"),
        ("मका", "maize", "crop", "मका / Maize"),
        ("maize", "maize", "crop", "Maize"),
        ("corn", "maize", "crop", "Maize"),
        ("कांदा", "onion", "crop", "कांदा / Onion"),
        ("onion", "onion", "crop", "Onion"),
        ("द्राक्ष", "grape", "crop", "द्राक्ष / Grape"),
        ("द्राक्षे", "grape", "crop", "द्राक्ष / Grape"),
        ("grapes", "grape", "crop", "Grape"),
        ("डाळिंब", "pomegranate", "crop", "डाळिंब / Pomegranate"),
        ("pomegranate", "pomegranate", "crop", "Pomegranate"),
        ("तूर", "tur", "crop", "तूर / Pigeon Pea"),
        ("tur", "tur", "crop", "Pigeon Pea"),
        ("गहू", "wheat", "crop", "गहू / Wheat"),
        ("wheat", "wheat", "crop", "Wheat"),
        ("भात", "rice", "crop", "भात / Rice"),
        ("धान", "rice", "crop", "Rice / Paddy"),
        ("rice", "rice", "crop", "Rice"),
        ("केळी", "banana", "crop", "केळी / Banana"),
        ("banana", "banana", "crop", "Banana"),
        ("हरभरा", "chickpea", "crop", "हरभरा / Chickpea"),
        ("चना", "chickpea", "crop", "चना / Gram"),

        # Pests & Diseases
        ("गुलाबी बोंडअळी", "pink_bollworm", "pest", "Pink Bollworm"),
        ("गुलाबी बोंड अळी", "pink_bollworm", "pest", "Pink Bollworm"),
        ("बोंड अळी", "pink_bollworm", "pest", "Pink Bollworm"),
        ("बोंडअळी", "pink_bollworm", "pest", "Pink Bollworm"),
        ("pink bollworm", "pink_bollworm", "pest", "Pink Bollworm"),
        ("अमेरिकन बोंडअळी", "american_bollworm", "pest", "American Bollworm"),
        ("पिवळा मोझॅक", "yellow_mosaic", "disease", "Yellow Mosaic Virus"),
        ("yellow mosaic", "yellow_mosaic", "disease", "Yellow Mosaic Virus"),
        ("मोझॅक", "yellow_mosaic", "disease", "Mosaic"),
        ("पांढरी माशी", "whitefly", "pest", "Whitefly"),
        ("whitefly", "whitefly", "pest", "Whitefly"),
        ("मावा", "aphids", "pest", "Aphids"),
        ("aphids", "aphids", "pest", "Aphids"),
        ("तुडतुडे", "jassids", "pest", "Jassids / Leafhoppers"),
        ("jassids", "jassids", "pest", "Jassids"),
        ("फुलकिडे", "thrips", "pest", "Thrips"),
        ("थ्रिप्स", "thrips", "pest", "Thrips"),
        ("thrips", "thrips", "pest", "Thrips"),
        ("करपा", "blight", "disease", "Blight / Anthracnose"),
        ("blight", "blight", "disease", "Blight"),
        ("भुरी", "powdery_mildew", "disease", "Powdery Mildew"),
        ("powdery mildew", "powdery_mildew", "disease", "Powdery Mildew"),
        ("केवडा", "downy_mildew", "disease", "Downy Mildew"),
        ("downy mildew", "downy_mildew", "disease", "Downy Mildew"),
        ("तांबेरा", "rust", "disease", "Rust Disease"),
        ("rust", "rust", "disease", "Rust"),
        ("लाल्या", "leaf_reddening", "disorder", "Magnesium Deficiency / Leaf Reddening"),
        ("leaf reddening", "leaf_reddening", "disorder", "Leaf Reddening"),
        ("फळकूज", "fruit_rot", "disease", "Fruit Rot"),
        ("मर रोग", "wilt", "disease", "Wilt Disease"),
        ("wilt", "wilt", "disease", "Wilt"),

        # Agrochemicals & Fertilizers
        ("युरिया", "urea", "fertilizer", "Urea (46% N)"),
        ("urea", "urea", "fertilizer", "Urea"),
        ("डीएपी", "dap", "fertilizer", "DAP (18-46-0)"),
        ("dap", "dap", "fertilizer", "DAP"),
        ("एमओपी", "mop", "fertilizer", "MOP Potash"),
        ("potash", "mop", "fertilizer", "Potash"),
        ("19:19:19", "npk_19_19_19", "fertilizer", "Water Soluble 19:19:19"),
        ("12:61:00", "npk_12_61_00", "fertilizer", "Mono Ammonium Phosphate"),
        ("00:52:34", "npk_00_52_34", "fertilizer", "Mono Potassium Phosphate"),
        ("00:00:50", "npk_00_00_50", "fertilizer", "Sulphate of Potash"),
        ("प्रोफेनोफॉस", "profenofos", "chemical", "Profenofos 50% EC"),
        ("profenofos", "profenofos", "chemical", "Profenofos 50% EC"),
        ("इमामेक्टिन", "emamectin_benzoate", "chemical", "Emamectin Benzoate 5% SG"),
        ("emamectin", "emamectin_benzoate", "chemical", "Emamectin Benzoate 5% SG"),
        ("थायमेथॉक्झाम", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("thiamethoxam", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("क्लोरोपायरीफॉस", "chlorpyrifos", "chemical", "Chlorpyrifos 20% EC"),
        ("chlorpyrifos", "chlorpyrifos", "chemical", "Chlorpyrifos 20% EC"),
        ("साफ बुरशीनाशक", "saaf_fungicide", "chemical", "Saaf (Carbendazim + Mancozeb)"),
        ("साफ", "saaf_fungicide", "chemical", "Saaf (Carbendazim + Mancozeb)"),

        # Operational & Volatile Intents
        ("हवामान", "weather", "intent_tag", "Weather Forecast"),
        ("पाऊस", "rain", "intent_tag", "Rainfall"),
        ("weather", "weather", "intent_tag", "Weather"),
        ("rain", "rain", "intent_tag", "Rain"),
        ("भाव", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("बाजारभाव", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("दर", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("price", "mandi_price", "intent_tag", "Market Price"),
        ("mandi", "mandi_price", "intent_tag", "Mandi Rate"),
        ("खत व्यवस्थापन", "fertilizer_mgmt", "intent_tag", "Fertilizer Schedule"),
        ("पाणी नियोजन", "irrigation_mgmt", "intent_tag", "Irrigation Schedule"),
        ("बियाणे प्रमाण", "seed_rate", "intent_tag", "Seed Rate"),
        ("लागवड अंतर", "spacing", "intent_tag", "Crop Spacing"),
        ("अंतर", "spacing", "intent_tag", "Crop Spacing"),
    ]

    def __init__(self):
        self.entries: List[Dict[str, Any]] = []
        self._load_default_entities()

    def _normalize_text(self, text: str) -> str:
        """Standardize Unicode, diacritics, and lowercase ASCII."""
        normalized = unicodedata.normalize("NFKC", text.strip())
        return normalized.lower()

    def insert(self, term: str, entity_id: str, entity_type: str, canonical_name: str, metadata: Optional[Dict[str, Any]] = None):
        """Insert a phrase into the dictionary."""
        clean_term = self._normalize_text(term)
        if not clean_term:
            return

        self.entries.append({
            "term": clean_term,
            "length": len(clean_term),
            "entity_id": entity_id,
            "entity_type": entity_type,
            "canonical_name": canonical_name,
            "metadata": metadata or {}
        })
        # Keep sorted by longest term first for greedy matching
        self.entries.sort(key=lambda e: e["length"], reverse=True)

    def _load_default_entities(self):
        for term, ent_id, ent_type, canon in self.DEFAULT_ENTITIES:
            self.insert(term, ent_id, ent_type, canon)

    def extract_entities(self, text: str) -> List[Dict[str, Any]]:
        """
        Longest-match substring entity extraction over the input text.
        Returns extracted entities with type, canonical name, and matched text.
        """
        norm_text = self._normalize_text(text)
        matched_entities = []
        occupied_spans: List[Tuple[int, int]] = []

        for entry in self.entries:
            term = entry["term"]
            start = 0
            while True:
                idx = norm_text.find(term, start)
                if idx == -1:
                    break

                end = idx + len(term)
                # Check overlap with existing spans
                overlaps = any(not (end <= s or idx >= e) for s, e in occupied_spans)
                if not overlaps:
                    occupied_spans.append((idx, end))
                    matched_entities.append({
                        "entity_id": entry["entity_id"],
                        "entity_type": entry["entity_type"],
                        "canonical_name": entry["canonical_name"],
                        "matched_tokens": term,
                        "start_idx": idx,
                        "end_idx": end,
                        "metadata": entry["metadata"],
                    })

                start = idx + 1

        # Sort entities by start_idx
        matched_entities.sort(key=lambda m: m["start_idx"])
        return matched_entities

    def normalize_and_expand_query(self, query: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Expands vernacular keywords with canonical entity tags for downstream matching.
        """
        entities = self.extract_entities(query)
        crops = []
        pests = []
        intents = []

        for ent in entities:
            e_type = ent["entity_type"]
            c_name = ent["canonical_name"]
            if e_type == "crop":
                if c_name not in crops:
                    crops.append(c_name)
            elif e_type in ["pest", "disease", "disorder"]:
                if c_name not in pests:
                    pests.append(c_name)
            elif e_type == "intent_tag":
                if c_name not in intents:
                    intents.append(c_name)

        expansion = []
        if crops:
            expansion.append(f"[Crop: {', '.join(crops)}]")
        if pests:
            expansion.append(f"[Problem: {', '.join(pests)}]")
        if intents:
            expansion.append(f"[Domain: {', '.join(intents)}]")

        if expansion:
            normalized_query = f"{query} {' '.join(expansion)}"
        else:
            normalized_query = query

        return normalized_query, entities
