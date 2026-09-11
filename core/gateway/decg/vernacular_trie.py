"""
DECG Vernacular Trie ULTIMATE v4 - Best Merge
Fixes: zero-width, casefold, boundary with Marathi inflections, thread-safe, longest-match
"""
from __future__ import annotations

import threading
import unicodedata
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
import re

_INVISIBLE_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_WS_RE = re.compile(r"\s+")

def _normalize(text: str) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFC", text.strip())
    t = _INVISIBLE_RE.sub("", t)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Cf")
    # casefold for Latin, preserve Devanagari
    t = "".join(ch.casefold() if ord(ch) < 128 else ch for ch in t)
    return _WS_RE.sub(" ", t).strip()

def _is_latin_term(s: str) -> bool:
    return s.isascii() and any(c.isalpha() for c in s)

@dataclass(frozen=True)
class TrieEntry:
    term: str
    normalized_term: str
    entity_id: str
    entity_type: str
    canonical_name: str
    metadata: Dict[str, Any] = field(default_factory=dict)

class _Node:
    __slots__ = ("children","fail","outputs")
    def __init__(self):
        self.children: Dict[str,_Node]={}
        self.fail: Optional[_Node]=None
        self.outputs: List[TrieEntry]=[]

class VernacularAgriTrie:
    """Thread-safe Aho-Corasick with Marathi inflection-aware boundaries - ULTIMATE"""

    DEFAULT_ENTITIES: List[Tuple[str, str, str, str]] = [
        ("कापूस", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("कपाशी", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("कपास", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("कापसा", "cotton", "crop", "Cotton / कापूस / कपास"),
        ("cotton", "cotton", "crop", "Cotton"),
        ("kapus", "cotton", "crop", "Cotton"),
        ("kapashi", "cotton", "crop", "Cotton"),
        ("सोयाबीन", "soybean", "crop", "Soybean / सोयाबीन"),
        ("soybean", "soybean", "crop", "Soybean"),
        ("soyabean", "soybean", "crop", "Soybean"),
        ("सोया", "soybean", "crop", "Soybean"),
        ("soya", "soybean", "crop", "Soybean"),
        ("ऊस", "sugarcane", "crop", "Sugarcane / ऊस / गन्ना"),
        ("उसा", "sugarcane", "crop", "Sugarcane / ऊस / गन्ना"),
        ("गन्ना", "sugarcane", "crop", "Sugarcane / ऊस / गन्ना"),
        ("sugarcane", "sugarcane", "crop", "Sugarcane"),
        ("टोमॅटो", "tomato", "crop", "Tomato / टोमॅटो / टमाटर"),
        ("टमाटर", "tomato", "crop", "Tomato / टोमॅटो / टमाटर"),
        ("tomato", "tomato", "crop", "Tomato"),
        ("मका", "maize", "crop", "Maize / मका / मक्का"),
        ("मक्या", "maize", "crop", "Maize / मका / मक्का"),
        ("मक्का", "maize", "crop", "Maize / मका / मक्का"),
        ("भुट्टा", "maize", "crop", "Maize / मका / मक्का"),
        ("maize", "maize", "crop", "Maize"),
        ("corn", "maize", "crop", "Maize"),
        ("कांदा", "onion", "crop", "Onion / कांदा / प्याज"),
        ("कांद्या", "onion", "crop", "Onion / कांदा / प्याज"),
        ("प्याज", "onion", "crop", "Onion / कांदा / प्याज"),
        ("onion", "onion", "crop", "Onion"),
        ("kanda", "onion", "crop", "Onion"),
        ("द्राक्ष", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("द्राक्षे", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("द्राक्षा", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("अंगूर", "grape", "crop", "Grape / द्राक्ष / अंगूर"),
        ("grapes", "grape", "crop", "Grape"),
        ("grape", "grape", "crop", "Grape"),
        ("डाळिंब", "pomegranate", "crop", "Pomegranate / डाळिंब / अनार"),
        ("डाळिंबा", "pomegranate", "crop", "Pomegranate / डाळिंब / अनार"),
        ("अनार", "pomegranate", "crop", "Pomegranate / डाळिंब / अनार"),
        ("pomegranate", "pomegranate", "crop", "Pomegranate"),
        ("dalimb", "pomegranate", "crop", "Pomegranate"),
        ("तूर", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("तुरी", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("अरहर", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("तुअर", "tur", "crop", "Pigeon Pea / तूर / अरहर"),
        ("tur", "tur", "crop", "Pigeon Pea"),
        ("गहू", "wheat", "crop", "Wheat / गहू / गेहूं"),
        ("गव्हा", "wheat", "crop", "Wheat / गहू / गेहूं"),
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
        ("हरभऱ्या", "chickpea", "crop", "Chickpea / हरभरा / चना"),
        ("चना", "chickpea", "crop", "Chickpea / हरभरा / चना"),
        ("chickpea", "chickpea", "crop", "Chickpea"),
        ("गुलाबी बोंडअळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("गुलाबी बोंड अळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("बोंड अळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("बोंडअळी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("गुलाबी सुंडी", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("गुलाबी इल्ली", "pink_bollworm", "pest", "Pink Bollworm / गुलाबी बोंडअळी / गुलाबी सुंडी"),
        ("pink bollworm", "pink_bollworm", "pest", "Pink Bollworm"),
        ("sundi", "pink_bollworm", "pest", "Bollworm"),
        ("अमेरिकन बोंडअळी", "american_bollworm", "pest", "American Bollworm"),
        ("अमेरिकन सुंडी", "american_bollworm", "pest", "American Bollworm"),
        ("american bollworm", "american_bollworm", "pest", "American Bollworm"),
        ("सुंडी", "pink_bollworm", "pest", "Bollworm / सुंडी / अळी"),
        ("पिवळा मोझॅक", "yellow_mosaic", "disease", "Yellow Mosaic Virus / पिवळा मोझॅक / पीला मोजेक"),
        ("पीला मोजेक", "yellow_mosaic", "disease", "Yellow Mosaic Virus / पिवळा मोझॅक / पीला मोजेक"),
        ("मोजेक", "yellow_mosaic", "disease", "Mosaic Virus"),
        ("yellow mosaic", "yellow_mosaic", "disease", "Yellow Mosaic Virus"),
        ("मोझॅक", "yellow_mosaic", "disease", "Mosaic"),
        ("mozek", "yellow_mosaic", "disease", "Mosaic"),
        ("पांढरी माशी", "whitefly", "pest", "Whitefly / पांढरी माशी / सफेद मक्खी"),
        ("सफेद मक्खी", "whitefly", "pest", "Whitefly / पांढरी माशी / सफेद मक्खी"),
        ("whitefly", "whitefly", "pest", "Whitefly"),
        ("safed makkhi", "whitefly", "pest", "Whitefly"),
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
        ("लाल पान", "leaf_reddening", "disorder", "Leaf Reddening / लाल्या / लाल पत्ती"),
        ("leaf reddening", "leaf_reddening", "disorder", "Leaf Reddening"),
        ("फळकूज", "fruit_rot", "disease", "Fruit Rot / फल सड़न"),
        ("फल सड़न", "fruit_rot", "disease", "Fruit Rot / फल सड़न"),
        ("मर रोग", "wilt", "disease", "Wilt / मर रोग / उकठा"),
        ("उकठा", "wilt", "disease", "Wilt / मर रोग / उकठा"),
        ("wilt", "wilt", "disease", "Wilt"),
        ("तेल्या", "bacterial_blight_pomegranate", "disease", "Bacterial Blight (Telya) / तेल्या रोग"),
        ("तेल्या रोग", "bacterial_blight_pomegranate", "disease", "Bacterial Blight (Telya) / तेल्या रोग"),
        ("युरिया", "urea", "fertilizer", "Urea (46% N)"),
        ("यूरिया", "urea", "fertilizer", "Urea (46% N)"),
        ("urea", "urea", "fertilizer", "Urea"),
        ("डीएपी", "dap", "fertilizer", "DAP (18-46-0)"),
        ("dap", "dap", "fertilizer", "DAP"),
        ("एमओपी", "mop", "fertilizer", "MOP Potash"),
        ("पोटाश", "mop", "fertilizer", "Potash"),
        ("potash", "mop", "fertilizer", "Potash"),
        ("खाद", "fertilizer", "fertilizer", "Fertilizer / खाद / खत"),
        ("खत", "fertilizer", "fertilizer", "Fertilizer / खाद / खत"),
        ("19:19:19", "npk_19_19_19", "fertilizer", "Water Soluble 19:19:19"),
        ("प्रोफेनोफॉस", "profenofos", "chemical", "Profenofos 50% EC"),
        ("profenofos", "profenofos", "chemical", "Profenofos 50% EC"),
        ("इमामेक्टिन", "emamectin_benzoate", "chemical", "Emamectin Benzoate 5% SG"),
        ("emamectin", "emamectin_benzoate", "chemical", "Emamectin Benzoate 5% SG"),
        ("थायमेथॉक्झाम", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("थायमेथोक्सम", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("thiamethoxam", "thiamethoxam", "chemical", "Thiamethoxam 25% WG"),
        ("स्ट्रेप्टोसायक्लिन", "streptocycline", "chemical", "Streptocycline Bactericide"),
        ("स्ट्रेप्टोसाइक्लिन", "streptocycline", "chemical", "Streptocycline Bactericide"),
        ("streptocycline", "streptocycline", "chemical", "Streptocycline Bactericide"),
        ("फिप्रोनिल", "fipronil", "chemical", "Fipronil 5% SC"),
        ("fipronil", "fipronil", "chemical", "Fipronil 5% SC"),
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
        ("कीमत", "mandi_price", "intent_tag", "Mandi Market Price"),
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

    def __init__(self, load_default: bool = True) -> None:
        self._entries: List[TrieEntry] = []
        self._term_map: Dict[str, List[TrieEntry]] = defaultdict(list)
        self._root = _Node()
        self._built = False
        self._lock = threading.RLock()
        if load_default:
            self._load_defaults()

    def _load_defaults(self) -> None:
        for term, eid, etype, canon in self.DEFAULT_ENTITIES:
            self.add_term(term, eid, etype, canon)

    def add_term(
        self,
        term: str,
        entity_id: str,
        entity_type: str,
        canonical_name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not term or not term.strip():
            return
        norm = _normalize(term)
        if not norm:
            return
        entry = TrieEntry(
            term=term,
            normalized_term=norm,
            entity_id=entity_id,
            entity_type=entity_type,
            canonical_name=canonical_name,
            metadata=metadata or {},
        )
        with self._lock:
            self._entries.append(entry)
            self._term_map[norm].append(entry)
            self._built = False

    def build(self) -> None:
        with self._lock:
            self._build_unlocked()

    def _build_unlocked(self) -> None:
        if self._built:
            return
        self._root = _Node()
        for norm, ents in self._term_map.items():
            node = self._root
            for ch in norm:
                if ch not in node.children:
                    node.children[ch] = _Node()
                node = node.children[ch]
            node.outputs.extend(ents)
        q: deque[_Node] = deque()
        for child in self._root.children.values():
            child.fail = self._root
            q.append(child)
        while q:
            cur = q.popleft()
            for ch, child in cur.children.items():
                f = cur.fail
                while f and ch not in f.children:
                    f = f.fail
                child.fail = f.children[ch] if f and ch in f.children else self._root
                child.outputs.extend(child.fail.outputs)
                q.append(child)
        self._built = True

    def _has_word_boundary(self, text: str, start: int, end: int, is_latin: bool) -> bool:
        if not is_latin:
            return True
        before = text[start - 1] if start > 0 else " "
        after = text[end] if end < len(text) else " "
        if before.isalnum() and before.isascii():
            return False
        if after.isalnum() and after.isascii():
            return False
        return True

    def extract_entities(self, text: str) -> List[Dict[str, Any]]:
        """Longest-match entity spans as dicts (entity_id, entity_type, canonical_name)."""
        if not text or not text.strip():
            return []
        norm_text = _normalize(text)
        if not norm_text:
            return []

        with self._lock:
            self._build_unlocked()
            root = self._root
            results: List[Tuple[int, int, TrieEntry]] = []
            node = root
            for i, ch in enumerate(norm_text):
                while node is not root and ch not in node.children:
                    node = node.fail or root
                node = node.children.get(ch, root)
                if not node.outputs:
                    continue
                for ent in node.outputs:
                    length = len(ent.normalized_term)
                    start = i - length + 1
                    end = i + 1
                    if start < 0:
                        continue
                    if not self._has_word_boundary(norm_text, start, end, _is_latin_term(ent.normalized_term)):
                        continue
                    results.append((start, end, ent))

        results.sort(key=lambda item: (item[0], -(item[1] - item[0])))
        occupied: List[Tuple[int, int]] = []
        filtered: List[Dict[str, Any]] = []
        for start, end, ent in results:
            if any(not (end <= os or start >= oe) for os, oe in occupied):
                continue
            occupied.append((start, end))
            filtered.append(
                {
                    "entity_id": ent.entity_id,
                    "entity_type": ent.entity_type,
                    "canonical_name": ent.canonical_name,
                    "matched_tokens": ent.term,
                    "matched_term": ent.term,
                    "start_idx": start,
                    "end_idx": end,
                    "metadata": ent.metadata,
                }
            )
        filtered.sort(key=lambda item: item["start_idx"])
        return filtered

    def normalize_and_expand_query(self, query: str) -> Tuple[str, List[Dict[str, Any]]]:
        entities = self.extract_entities(query)
        seen: Set[Tuple[str, str]] = set()
        crops: List[str] = []
        pests: List[str] = []
        intents: List[str] = []
        for ent in entities:
            key = (ent["entity_type"], ent["entity_id"])
            if key in seen:
                continue
            seen.add(key)
            if ent["entity_type"] == "crop":
                crops.append(ent["canonical_name"])
            elif ent["entity_type"] in ("pest", "disease", "disorder", "fertilizer", "chemical"):
                pests.append(ent["canonical_name"])
            elif ent["entity_type"] == "intent_tag":
                intents.append(ent["canonical_name"])
        expansion: List[str] = []
        if crops:
            expansion.append(f"[Crop: {', '.join(dict.fromkeys(crops))}]")
        if pests:
            expansion.append(f"[Problem: {', '.join(dict.fromkeys(pests))}]")
        if intents:
            expansion.append(f"[Domain: {', '.join(dict.fromkeys(intents))}]")
        norm_q = f"{query} {' '.join(expansion)}" if expansion else query
        return norm_q, entities
