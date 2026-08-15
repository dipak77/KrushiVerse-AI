"""
Flagship JSON RAG for AI Krushi Mitra — speed path (v2.0 - Edge Optimized).

Architecture:
  Query → router
    Identity / Greeting → cache
    Weather → LIVE Open-Meteo only (never this RAG)
    Scheme / Mandi / non-agri knowledge → JSON RAG ~2ms
    Agri → JSON RAG hit → return; miss → neural 18M

No vector DB. Inverted keyword index + scored multi-hit ranking.
"""
from __future__ import annotations

import json
import re
import time
import threading
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ─── 1. MODULE-LEVEL CONSTANTS & REGEX ───────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[2]

# Preferred data locations (first hit wins for each file).
_DATA_CANDIDATES = [
    Path(__file__).resolve().parent / "db",
    REPO_ROOT / "factory" / "rag" / "db",
    REPO_ROOT / "factory" / "data" / "rag",
    Path(__file__).resolve().parents[1] / "data" / "rag",
]

_TOKEN_RE = re.compile(r"[\w\u0900-\u097F]+", re.UNICODE)
_VARIANT_RE = re.compile(r"^variant\s*\d+$", re.IGNORECASE)
_VARIANT_SUFFIX_RE = re.compile(r"\s*Variant\s*\d+\s*$", re.IGNORECASE)

# Static mappings moved out of hot-path
_SYNONYMS = {
    "bollworm": "बोंड अळी", "bond ali": "बोंड अळी", "yellow mosaic": "पिवळा मोझॅक",
    "fertilizer": "खत", "irrigation": "सिंचन", "namo": "नमो शेतकरी", "pm kisan": "pm-kisan"
}
_GENERIC_KW = {"योजना", "scheme", "अर्ज", "खत", "dose", "डोस", "पिक", "crop", "variant"}
_DISTINCTIVE_PHRASES = [
    "नमो शेतकरी", "नमो", "pmfby", "pm-kisan", "pm kisan", "महाडीबीटी", "mahadbt",
    "बोंड अळी", "bollworm", "पिवळा मोझॅक", "yellow mosaic"
]
_INTENT_MAP = {
    "fertilizer": ["खत", "fertilizer", "npk", "युरिया", "dap", "मात्रा"],
    "irrigation": ["सिंचन", "irrigation", "ठिबक"],
    "pest": ["कीड", "अळी", "pest", "bollworm", "बोंड", "माशी"],
    "disease": ["रोग", "disease", "blight", "मोझॅक", "करपा"],
    "spacing": ["अंतर", "spacing", "पेरणी"],
    "harvest": ["काढणी", "कापणी", "harvest"],
}

# ─── 2. FILE & DATA UTILITIES ────────────────────────────────────────
def _find_file(name: str) -> Optional[Path]:
    for base in _DATA_CANDIDATES:
        p = base / name
        if p.is_file():
            return p
    return None

def _load_json(path: Optional[Path]) -> Any:
    if not path: return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _tokens(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 1]

def _normalize_record(rid: str, rec: dict, domain: str) -> dict:
    if not isinstance(rec, dict): return {}
    
    keywords = list(rec.get("keywords") or [])
    if not keywords:
        for field in ("title", "direct", "id", "crop", "crop_en", "intent"):
            val = rec.get(field) or (rid if field == "id" else "")
            if val: keywords.append(str(val).lower())
        keywords.append(rid.lower())
        keywords.extend(_TOKEN_RE.findall(str(rec.get("title") or rid).lower()))

    keywords = [k.strip().lower() for k in keywords if k and not _VARIANT_RE.match(k)]

    direct = str(rec.get("direct") or rec.get("direct_answer") or "").strip()
    direct = _VARIANT_SUFFIX_RE.sub("", direct).strip()

    # Pre-compute lowercased fields for O(1) lookup speed
    crop = str(rec.get("crop") or "").lower()
    crop_en = str(rec.get("crop_en") or "").lower()
    intent = str(rec.get("intent") or domain).lower()
    
    # Pre-compute a combined blob for distinctive phrase matching
    title = str(rec.get("title") or "")
    keywords_str = " ".join(keywords)
    lower_blob = f"{title} {direct} {keywords_str} {rid}".lower()

    return {
        "id": rec.get("id") or rid,
        "domain": domain,
        "title": rec.get("title") or f"{rec.get('crop') or 'कृषी'} · {intent}",
        "direct": direct,
        "sections": rec.get("sections") if isinstance(rec.get("sections"), list) else [],
        "keywords": keywords,
        "reference": rec.get("reference") or "AI Krushi Mitra RAG",
        "safety": rec.get("safety") or "",
        "dose": rec.get("dose"),
        "crop": crop, "crop_en": crop_en, "intent": intent,
        "_lower_blob": lower_blob, # Hot-path optimization
    }

# ─── 3. HIGH-PERFORMANCE RAG ENGINE ──────────────────────────────────
class FlagshipRAG:
    def __init__(self) -> None:
        self.records: Dict[str, dict] = {}
        self.inverted: Dict[str, List[str]] = defaultdict(list)
        self.phrases_desc: List[str] = [] # Pre-sorted multi-word phrases
        self.loaded_from: List[str] = []
        self.load_ms = 0
        self._load_all()

    def _load_all(self) -> None:
        t0 = time.perf_counter()
        self._ingest_dict(_load_json(_find_file("schemes_rag_db.json")), "scheme")
        self._ingest_dict(_load_json(_find_file("schemes_rag_db_expanded.json")), "scheme")
        self._ingest_dict(_load_json(_find_file("agri_rag_db.json")), "agri")
        self._ingest_dict(_load_json(_find_file("flagship_rag_db_3500.json")), "flagship", fill_only=True)
        
        # Load prebuilt keyword index if available
        pre = _load_json(_find_file("flagship_rag_keyword_index.json"))
        if isinstance(pre, dict):
            for kw, ids in pre.items():
                k = str(kw).lower().strip()
                if not k or _VARIANT_RE.match(k): continue
                for rid in ids or []:
                    if rid in self.records and rid not in self.inverted[k]:
                        self.inverted[k].append(rid)
                        
        self._rebuild_missing_index()
        
        # CRITICAL FIX: Sort phrases ONCE during init, not on every query
        self.phrases_desc = sorted(
            [k for k in self.inverted.keys() if len(k) >= 2 and " " in k], 
            key=len, reverse=True
        )
        self.load_ms = int((time.perf_counter() - t0) * 1000)

    def _ingest_dict(self, data: Any, domain: str, fill_only: bool = False) -> None:
        if not isinstance(data, dict): return
        n = 0
        for rid, rec in data.items():
            if fill_only and rid in self.records: continue
            norm = _normalize_record(str(rid), rec, domain)
            if not norm.get("direct") and not norm.get("title"): continue
            
            if rid in self.records:
                if fill_only: continue
                if self.records[rid]["domain"] in ("scheme", "agri"): continue
                
            self.records[rid] = norm
            n += 1
        if n: self.loaded_from.append(f"{domain}:{n}")

    def _rebuild_missing_index(self) -> None:
        for rid, rec in self.records.items():
            for kw in rec.get("keywords") or []:
                k = str(kw).lower().strip()
                if k: self.inverted[k].append(rid)
                
            text_blob = " ".join([
                rec.get("crop", ""), rec.get("crop_en", ""), rec.get("intent", ""),
                rec.get("title", ""), rec.get("direct", ""),
                " ".join(str(s.get("content") or "") for s in rec.get("sections", []) if isinstance(s, dict))
            ]).lower()
            
            for tok in _tokens(text_blob):
                if len(tok) >= 3 and tok not in ("variant", "content", "title"):
                    if rid not in self.inverted[tok]:
                        self.inverted[tok].append(rid)
                        
            for phrase in ("बोंड अळी", "bollworm", "yellow mosaic", "पिवळा मोझॅक", "नमो शेतकरी"):
                if phrase in text_blob or phrase in rec.get("direct", "").lower():
                    if rid not in self.inverted[phrase]:
                        self.inverted[phrase].append(rid)

    def lookup(self, query: str, *, domain: Optional[str] = None, min_score: float = 2.5, top_k: int = 3) -> Optional[Tuple[dict, float, dict]]:
        q = (query or "").strip()
        if not q: return None
        
        q_low = q.lower()
        for en, mr in _SYNONYMS.items():
            if en in q_low and mr not in q_low:
                q_low = f"{q_low} {mr}"
                
        q_tokens = set(_tokens(q_low))
        cand_scores: Dict[str, float] = defaultdict(float)
        matched_kws: Dict[str, List[str]] = defaultdict(list)

        # 1) Multi-word phrase hits (O(1) lookup using pre-sorted list)
        for phrase in self.phrases_desc:
            if phrase in q_low:
                weight = 2.0 + min(4.0, len(phrase) / 6.0)
                for rid in self.inverted.get(phrase, [])[:40]:
                    rec = self.records.get(rid)
                    if not rec: continue
                    if domain and rec["domain"] not in (domain, "flagship"): continue
                    cand_scores[rid] += weight
                    matched_kws[rid].append(phrase)

        # 2) Token overlap boost
        for tok in q_tokens:
            if tok in self.inverted:
                for rid in self.inverted[tok][:30]:
                    rec = self.records.get(rid)
                    if not rec: continue
                    if domain == "scheme" and rec["domain"] not in ("scheme", "flagship"): continue
                    if domain == "agri" and rec["domain"] not in ("agri", "flagship"): continue
                    cand_scores[rid] += 1.0
                    matched_kws[rid].append(tok)

        if not cand_scores: return None

        # 3) Scoring & Ranking
        ranked: List[Tuple[str, float]] = []
        for rid, score in cand_scores.items():
            rec = self.records[rid]
            if domain == "scheme" and rec["domain"] == "scheme": score += 1.5
            if domain == "agri" and rec["domain"] == "agri": score += 1.5
            
            if rec["crop"] and rec["crop"] in q_low: score += 2.5
            if rec["crop_en"] and rec["crop_en"] in q_low: score += 2.5
            
            for ik, words in _INTENT_MAP.items():
                if rec["intent"] == ik and any(w in q_low for w in words):
                    score += 3.0 if ik in ("pest", "disease") else 2.0
                    
            for phrase in _DISTINCTIVE_PHRASES:
                if phrase in q_low and phrase in rec["_lower_blob"]:
                    score += 5.0 + min(3.0, len(phrase) / 4.0)
                    
            matched = set(matched_kws[rid])
            if matched and matched.issubset(_GENERIC_KW): score -= 2.5
            if "variant" in rec.get("direct", "").lower(): score -= 2.0
            
            score += min(3.0, len(matched) * 0.35)
            ranked.append((rid, score))

        ranked.sort(key=lambda x: x[1], reverse=True)
        best_id, best_score = ranked[0]
        if best_score < min_score: return None

        rec = self.records[best_id]
        debug = {
            "score": round(best_score, 2), "matched": matched_kws[best_id][:8],
            "top": [{"id": i, "score": round(s, 2), "domain": self.records[i]["domain"]} for i, s in ranked[:top_k]],
            "n_records": len(self.records), "n_keywords": len(self.inverted),
            "load_ms": self.load_ms, "loaded_from": self.loaded_from,
        }
        return rec, best_score, debug

# ─── 4. THREAD-SAFE SINGLETON & PAYLOAD BUILDER ─────────────────────
_RAG: Optional[FlagshipRAG] = None
_RAG_LOCK = threading.Lock()

def get_flagship_rag() -> FlagshipRAG:
    global _RAG
    if _RAG is None:
        with _RAG_LOCK:
            if _RAG is None:
                _RAG = FlagshipRAG()
    return _RAG

def record_to_premium(rec: dict, *, score: float, debug: dict, latency_ms: int, route: str) -> dict:
    sections = []
    for sec in rec.get("sections") or []:
        if not isinstance(sec, dict): continue
        sections.append({
            "title": sec.get("title") or "तपशील", "content": sec.get("content") or "",
            "color": sec.get("color") or "green", "icon": sec.get("icon") or "📌", "badge": sec.get("badge"),
        })
        
    if rec.get("safety"):
        sections.append({"title": "⚠️ सुरक्षा", "content": rec["safety"], "color": "amber", "icon": "🛡️"})
    if rec.get("dose"):
        sections.insert(0, {"title": "🧪 डोस", "content": str(rec["dose"]), "color": "amber", "icon": "💉", "badge": "Dose"})

    domain = rec.get("domain") or "rag"
    intent = "scheme" if route == "scheme" else ("agri_advisory" if route == "agri" else "general")
    type_name = intent if intent != "agri_advisory" else "agri_advisory"

    direct = rec.get("direct") or ""
    raw = direct
    if sections:
        extra = "\n".join(f"{s.get('icon','')} {s.get('title')}: {s.get('content')}" for s in sections[:4])
        raw = f"{direct}\n\n{extra}".strip()

    return {
        "title": rec.get("title") or "AI Krushi Mitra", "direct_answer": direct, "type": type_name,
        "sections": sections, "reference": rec.get("reference") or "Flagship JSON RAG", "raw_clean": raw,
        "meta": {
            "intent": intent, "confidence": min(0.98, 0.75 + score / 20.0), "latency_ms": latency_ms,
            "latency_class": "fast", "cache_hit": True, "device": "json-rag", "mode": f"rag_{route}",
            "neural": False, "model_name": "flagship-json-rag", "source": "flagship_rag",
            "rag_id": rec.get("id"), "rag_score": score, "rag_domain": domain, "crop": rec.get("crop"),
            "tokens": max(40, len(raw.split())),
            "rag_debug": {"matched": debug.get("matched"), "top": debug.get("top"), "n_records": debug.get("n_records")},
        },
    }

def rag_chat_response(query: str, *, route: str = "auto", min_score: float = 2.5) -> Optional[Dict[str, Any]]:
    t0 = time.perf_counter()
    rag = get_flagship_rag()

    domain = None
    if route == "scheme": domain = "scheme"
    elif route == "agri": domain = "agri"
    elif route == "general": 
        domain = None
        min_score = max(min_score, 3.0)

    hit = rag.lookup(query, domain=domain, min_score=min_score)
    if not hit and route == "auto":
        hit = rag.lookup(query, domain="scheme", min_score=min_score)
        if hit: route = "scheme"
        else:
            hit = rag.lookup(query, domain="agri", min_score=min_score)
            if hit: route = "agri"
            
    if not hit: return None

    rec, score, debug = hit
    if route == "auto":
        route = "scheme" if rec.get("domain") in ("scheme", "flagship") else "agri"

    latency = int((time.perf_counter() - t0) * 1000)
    premium = record_to_premium(rec, score=score, debug=debug, latency_ms=latency, route=route)
    answer = premium.get("raw_clean") or premium.get("direct_answer") or ""
    
    return {
        "answer": answer, "answer_clean": answer, "premium": premium, "latency_ms": latency,
        "device": "json-rag", "mode": premium["meta"]["mode"], "gen_tokens": premium["meta"].get("tokens", 60),
        "think": f"Flagship JSON RAG route={route} id={rec.get('id')} score={score:.2f} matched={debug.get('matched')}"
    }
