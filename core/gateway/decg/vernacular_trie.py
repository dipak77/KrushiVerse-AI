"""
Dual-Engine Context Gateway (DECG 2.0) — Vernacular Agri Trie & Normalizer
High-performance in-memory prefix trie and exact matching dictionary for Marathi, Hindi, and English.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple


class VernacularAgriTrie:
    """Fast entity extraction and keyword normalization engine for multilingual agriculture domain (MR, HI, EN)."""

    DEFAULT_ENTITIES = [
        # --- Crops (Marathi, Hindi, English) ---
        ("कापूस", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("कपाशी", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("कपास", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("cotton", "cotton", "crop", "Cotton"),
        ("सोयाबीन", "soybean", "crop", "Soybean / सोयाबीन"),
        ("soybean", "soybean", "crop", "Soybean"),
        ("सोया", "soybean", "crop", "Soybean"),
        ("ऊस", "sugarcane", "crop", "Sugarcane / ऊस / गन्ना"),
        ("गन्ना", "sugarcane", "crop", "Sugarcane / ऊस / गन्ना"),
        ("sugarcane", "sugarcane", "crop", "Sugarcane"),
        ("टोमॅटो", "tomato", "crop", "Tomato / टोमॅटो / टमाटर"),
        ("टमाटर", "tomato", "crop", "Tomato / टोमॅटो / टमाटर"),
        ("tomato", "tomato", "crop", "Tomato"),
        ("मका", "maize", "crop", "Maize / मका / मक्का"),
        ("मक्का", "maize", "crop", "Maize / मका / मक्का"),
        ("भुट्टा", "maize", "crop", "Maize / मका / मक्का"),
        ("maize", "maize", "crop", "Maize"),
        ("corn", "maize", "crop", "Maize"),
        ("कांदा", "onion", "crop", "Onion / कांदा / प्याज"),
        ("प्याज", "onion", "crop", "Onion / कांदा / प्याज"),
        ("onion", "onion", "crop", "Onion"),
        ("द्राक्ष", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("द्राक्षे", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("अंगूर", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("grapes", "grape", "crop", "Grape"),
        ("डाळिंब", "pomegranate", "crop", "Pomegranate / डाळिंब / अनार"),
        ("अनार", "pomegranate", "crop", "Pomegranate / डाळिंब / अनार"),
        ("pomegranate", "pomegranate", "crop", "Pomegranate"),
        ("तूर", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("अरहर", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("तुअर", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("tur", "tur", "crop", "Pigeon Pea"),
        ("गहू", "wheat", "crop", "Wheat / गहू / गेहूं"),
        ("गेहूं", "wheat", "crop", "Wheat / गहू / गेहूं"),
        ("गेहू", "wheat", "crop", "Wheat / गहू / गेहूं"),
        ("wheat", "wheat", "crop", "Wheat"),
        ("भात", "rice", "crop", "Rice / भात / धान / चावल"),
        ("धान", "rice", "crop", "Rice / भात / धान / चावल"),
        ("चावल", "rice", "crop", "Rice / भात / धान / चावल"),
        ("rice", "rice", "crop", "Rice"),
        ("केळी", "banana", "crop", "Banana / केळी / केला"),
        ("केला", "banana", "crop", "Banana / केळी / केला"),
        ("banana", "banana", "crop", "Banana"),
        ("हरभरा", "chickpea", "crop", "Chickpea / हरभरा / चना"),
        ("चना", "chickpea", "crop", "Chickpea / हरभरा / चना"),

        # --- Pests & Diseases (Marathi, Hindi, English) ---
        ("गुलाबी बोंडअळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("गुलाबी बोंड अळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("बोंड अळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("बोंडअळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("गुलाबी सुंडी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("गुलाबी इल्ली", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("सुंडी", "pink_bollworm", "pest", "Bollworm / सुंडी / अळी"),
        ("pink bollworm", "pink_bollworm", "pest", "Pink Bollworm"),
        ("अमेरिकन बोंडअळी", "american_bollworm", "pest", "American Bollworm"),
        ("अमेरिकन सुंडी", "american_bollworm", "pest", "American Bollworm"),
        ("पिवळा मोझॅक", "yellow_mosaic", "disease", "Yellow Mosaic Virus / पिवळा मोझॅक / पीला मोजेक"),
        ("पीला मोजेक", "yellow_mosaic", "disease", "Yellow Mosaic Virus / पिवळा मोझॅक / पीला मोजेक"),
        ("मोजेक", "yellow_mosaic", "disease", "Mosaic Virus"),
        ("yellow mosaic", "yellow_mosaic", "disease", "Yellow Mosaic Virus"),
        ("मोझॅक", "yellow_mosaic", "disease", "Mosaic"),
        ("पांढरी माशी", "whitefly", "pest", "Whitefly / पांढरी माशी / सफेद मक्खी"),
        ("सफेद मक्खी", "whitefly", "pest", "Whitefly / पांढरी माशी / सफेद मक्खी"),
        ("whitefly", "whitefly", "pest", "Whitefly"),
        ("मावा", "aphids", "pest", "Aphids / मावा / माहू"),
        ("माहू", "aphids", "pest", "Aphids / मावा / माहू"),
        ("चेपा", "aphids", "pest", "Aphids / मावा / चेपा"),
        ("aphids", "aphids", "pest", "Aphids"),
        ("तुडतुडे", "jassids", "pest", "Jassids / तुडतुडे / हरा तेला"),
        ("हरा तेला", "jassids", "pest", "Jassids / तुडतुडे / हरा तेला"),
        ("jassids", "jassids", "pest", "Jassids"),
        ("फुलकिडे", "thrips", "pest", "Thrips / फुलकिडे / थ्रिप्स"),
        ("थ्रिप्स", "thrips", "pest", "Thrips / फुलकिडे / थ्रिप्स"),
        ("thrips", "thrips", "pest", "Thrips"),
        ("करपा", "blight", "disease", "Blight / करपा / झुलसा"),
        ("झुलसा", "blight", "disease", "Blight / करपा / झुलसा"),
        ("blight", "blight", "disease", "Blight"),
        ("भुरी", "powdery_mildew", "disease", "Powdery Mildew / भुरी / छाछिया"),
        ("छाछिया", "powdery_mildew", "disease", "Powdery Mildew / भुरी / छाछिया"),
        ("चूर्णिल आसिता", "powdery_mildew", "disease", "Powdery Mildew / भुरी / छाछिया"),
        ("powdery mildew", "powdery_mildew", "disease", "Powdery Mildew"),
        ("केवडा", "downy_mildew", "disease", "Downy Mildew"),
        ("तुलासिता", "downy_mildew", "disease", "Downy Mildew"),
        ("downy mildew", "downy_mildew", "disease", "Downy Mildew"),
        ("तांबेरा", "rust", "disease", "Rust / तांबेरा / रतुआ"),
        ("रतुआ", "rust", "disease", "Rust / तांबेरा / रतुआ"),
        ("rust", "rust", "disease", "Rust"),
        ("लाल्या", "leaf_reddening", "disorder", "Leaf Reddening / लाल्या / लाल पत्ती"),
        ("लाल पत्ती", "leaf_reddening", "disorder", "Leaf Reddening / लाल्या / लाल पत्ती"),
        ("leaf reddening", "leaf_reddening", "disorder", "Leaf Reddening"),
        ("फळकूज", "fruit_rot", "disease", "Fruit Rot / फल सड़न"),
        ("फल सड़न", "fruit_rot", "disease", "Fruit Rot / फल सड़न"),
        ("मर रोग", "wilt", "disease", "Wilt / मर रोग / उकठा"),
        ("उकठा", "wilt", "disease", "Wilt / मर रोग / उकठा"),
        ("wilt", "wilt", "disease", "Wilt"),
        ("तेल्या", "bacterial_blight_pomegranate", "disease", "Bacterial Blight (Telya) / तेल्या रोग"),
        ("तेल्या रोग", "bacterial_blight_pomegranate", "disease", "Bacterial Blight (Telya) / तेल्या रोग"),

        # --- Agrochemicals & Fertilizers ---
        ("युरिया", "urea", "fertilizer", "Urea (46% N)"),
        ("यूरिया", "urea", "fertilizer", "Urea (46% N)"),
        ("urea", "urea", "fertilizer", "Urea"),
        ("डीएपी", "dap", "fertilizer", "DAP (18-46-0)"),
        ("dap", "dap", "fertilizer", "DAP"),
        ("एमओपी", "mop", "fertilizer", "MOP Potash"),
        ("पोटाश", "mop", "fertilizer", "Potash"),
        ("potash", "mop", "fertilizer", "Potash"),
        ("खाद", "fertilizer", "fertilizer", "Fertilizer / खाद / खत"),
        ("19:19:19", "npk_19_19_19", "fertilizer", "Water Soluble 19:19:19"),
        ("प्रोफेनोफॉस", "profenofos", "chemical", "Profenofos 50% EC"),
        ("profenofos", "profenofos", "chemical", "Profenofos 50% EC"),
        ("इमामेक्टिन", "emamectin_benzoate", "chemical", "Emamectin Benzoate 5% SG"),
        ("emamectin", "emamectin_benzoate", "chemical", "Emamectin Benzoate 5% SG"),
        ("थायमेथॉक्झाम", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("थायमेथोक्सम", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("thiamethoxam", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("स्ट्रेप्टोसायक्लिन", "streptocycline", "chemical", "Streptocycline Bactericide"),
        ("streptocycline", "streptocycline", "chemical", "Streptocycline Bactericide"),
        ("फिप्रोनिल", "fipronil", "chemical", "Fipronil 5% SC"),
        ("fipronil", "fipronil", "chemical", "Fipronil 5% SC"),

        # --- Operational & Intent Keywords (MR, HI, EN) ---
        ("हवामान", "weather", "intent_tag", "Weather"),
        ("मौसम", "weather", "intent_tag", "Weather"),
        ("weather", "weather", "intent_tag", "Weather"),
        ("पाऊस", "rain", "intent_tag", "Rain"),
        ("बारिश", "rain", "intent_tag", "Rain"),
        ("rain", "rain", "intent_tag", "Rain"),
        ("भाव", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("बाजारभाव", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("मंडी भाव", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("दर", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("दाम", "mandi_price", "intent_tag", "Mandi Market Price"),
        ("rate", "mandi_price", "intent_tag", "Market Price"),
        ("price", "mandi_price", "intent_tag", "Market Price"),
        ("mandi", "mandi_price", "intent_tag", "Mandi Rate"),
        ("खत व्यवस्थापन", "fertilizer_mgmt", "intent_tag", "Fertilizer Schedule"),
        ("खाद प्रबंधन", "fertilizer_mgmt", "intent_tag", "Fertilizer Schedule"),
        ("पाणी नियोजन", "irrigation_mgmt", "intent_tag", "Irrigation Schedule"),
        ("सिंचाई प्रबंधन", "irrigation_mgmt", "intent_tag", "Irrigation Schedule"),
        ("बियाणे प्रमाण", "seed_rate", "intent_tag", "Seed Rate"),
        ("बीज दर", "seed_rate", "intent_tag", "Seed Rate"),
        ("लागवड अंतर", "spacing", "intent_tag", "Crop Spacing"),
        ("पौधों की दूरी", "spacing", "intent_tag", "Crop Spacing"),
        ("दूरी", "spacing", "intent_tag", "Crop Spacing"),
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
