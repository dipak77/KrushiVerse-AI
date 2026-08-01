"""
Flagship JSON RAG for AI Krushi Mitra — speed path.

Architecture (from docs/plans/.../grok_code_agent_rag_prompt_pack.md):

  Query → router
    Identity / Greeting → cache
    Weather → LIVE Open-Meteo only (never this RAG)
    Scheme / Mandi / non-agri knowledge → JSON RAG ~20ms
    Agri → JSON RAG hit → return; miss → neural 18M

No vector DB. Inverted keyword index + scored multi-hit ranking.
"""

from __future__ import annotations

import json
import re
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]

# Preferred data locations (first hit wins for each file).
# NOTE: avoid paths matching firebase ignore `**/data/**` for Cloud Functions.
_DATA_CANDIDATES = [
    Path(__file__).resolve().parent / "db",  # factory/rag/db (packaged with functions)
    REPO_ROOT / "factory" / "rag" / "db",
    REPO_ROOT / "factory" / "data" / "rag",
    REPO_ROOT
    / "docs"
    / "plans"
    / "optimised speed using rag syste amd route to rag for non agri query",
    Path(__file__).resolve().parents[1] / "data" / "rag",
]

_TOKEN_RE = re.compile(r"[\w\u0900-\u097F]+", re.UNICODE)


def _find_file(name: str) -> Optional[Path]:
    for base in _DATA_CANDIDATES:
        p = base / name
        if p.is_file():
            return p
    return None


def _load_json(path: Optional[Path]) -> Any:
    if not path:
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _normalize_record(rid: str, rec: dict, domain: str) -> dict:
    """Normalize scheme/agri shapes into one record schema."""
    if not isinstance(rec, dict):
        return {}
    keywords = list(rec.get("keywords") or [])
    # schemes_rag_db.json (5 core) may lack keywords — synthesize
    if not keywords:
        for field in ("title", "direct", "id", "crop", "crop_en", "intent"):
            val = rec.get(field) or (rid if field == "id" else "")
            if val:
                keywords.append(str(val).lower())
        keywords.append(rid.lower())
        # token splits for scheme ids like PMFBY
        keywords.extend(_TOKEN_RE.findall(str(rec.get("title") or rid).lower()))

    # Drop useless generator noise from scoring
    keywords = [
        k.strip().lower()
        for k in keywords
        if k and not re.match(r"^variant\s*\d+$", str(k).strip().lower())
    ]

    direct = str(rec.get("direct") or rec.get("direct_answer") or "").strip()
    direct = re.sub(r"\s*Variant\s*\d+\s*$", "", direct, flags=re.I).strip()

    sections = rec.get("sections") or []
    if not isinstance(sections, list):
        sections = []

    return {
        "id": rec.get("id") or rid,
        "domain": domain,  # scheme | agri | flagship
        "title": rec.get("title")
        or (
            f"{rec.get('crop') or rec.get('crop_en') or 'कृषी'} · {rec.get('intent') or 'सल्ला'}"
        ),
        "direct": direct,
        "sections": sections,
        "keywords": keywords,
        "reference": rec.get("reference") or "AI Krushi Mitra RAG",
        "safety": rec.get("safety") or "",
        "crop": rec.get("crop"),
        "crop_en": rec.get("crop_en"),
        "intent": rec.get("intent") or domain,
        "query_variants": rec.get("query_variants") or [],
        "dose": rec.get("dose"),
    }


def _tokens(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 1]


class FlagshipRAG:
    def __init__(self) -> None:
        self.records: Dict[str, dict] = {}
        self.inverted: Dict[str, List[str]] = {}
        self.loaded_from: List[str] = []
        self._load_all()

    def _load_all(self) -> None:
        t0 = time.time()
        # Core quality schemes first
        self._ingest_dict(_load_json(_find_file("schemes_rag_db.json")), "scheme")
        self._ingest_dict(
            _load_json(_find_file("schemes_rag_db_expanded.json")), "scheme"
        )
        self._ingest_dict(_load_json(_find_file("agri_rag_db.json")), "agri")
        # Combined flagship (schemes+more) — fill gaps only
        self._ingest_dict(
            _load_json(_find_file("flagship_rag_db_3500.json")), "flagship", fill_only=True
        )
        # Prefer prebuilt keyword index when present, then rebuild missing
        pre = _load_json(_find_file("flagship_rag_keyword_index.json"))
        if isinstance(pre, dict):
            for kw, ids in pre.items():
                k = str(kw).lower().strip()
                if not k or re.match(r"^variant\s*\d+$", k):
                    continue
                bucket = self.inverted.setdefault(k, [])
                for rid in ids or []:
                    if rid in self.records and rid not in bucket:
                        bucket.append(rid)
        self._rebuild_missing_index()
        self.load_ms = int((time.time() - t0) * 1000)

    def _ingest_dict(
        self, data: Any, domain: str, fill_only: bool = False
    ) -> None:
        if not isinstance(data, dict):
            return
        n = 0
        for rid, rec in data.items():
            if fill_only and rid in self.records:
                continue
            norm = _normalize_record(str(rid), rec, domain)
            if not norm.get("direct") and not norm.get("title"):
                continue
            # Prefer higher-quality domain labels over generic flagship fill
            if rid in self.records and fill_only:
                continue
            if rid not in self.records or not fill_only:
                # Don't overwrite scheme/agri with thinner flagship copy
                if rid in self.records and self.records[rid]["domain"] in (
                    "scheme",
                    "agri",
                ):
                    continue
                self.records[rid] = norm
                n += 1
        if n:
            self.loaded_from.append(f"{domain}:{n}")

    def _rebuild_missing_index(self) -> None:
        for rid, rec in self.records.items():
            for kw in rec.get("keywords") or []:
                k = str(kw).lower().strip()
                if not k:
                    continue
                bucket = self.inverted.setdefault(k, [])
                if rid not in bucket:
                    bucket.append(rid)
            # Index title/crop/intent + body tokens so phrases like "बोंड अळी" hit pest cards
            text_blob = " ".join(
                [
                    str(rec.get("crop") or ""),
                    str(rec.get("crop_en") or ""),
                    str(rec.get("intent") or ""),
                    str(rec.get("title") or ""),
                    str(rec.get("direct") or ""),
                    " ".join(
                        str(s.get("content") or "")
                        for s in (rec.get("sections") or [])
                        if isinstance(s, dict)
                    ),
                ]
            )
            for tok in _tokens(text_blob):
                if len(tok) < 3:
                    continue
                if tok in ("variant", "content", "title"):
                    continue
                bucket = self.inverted.setdefault(tok, [])
                if rid not in bucket:
                    bucket.append(rid)
            # Multi-word pest phrases
            for phrase in ("बोंड अळी", "bollworm", "yellow mosaic", "पिवळा मोझॅक", "नमो शेतकरी"):
                if phrase in text_blob.lower() or phrase in (rec.get("direct") or "").lower():
                    bucket = self.inverted.setdefault(phrase, [])
                    if rid not in bucket:
                        bucket.append(rid)

    def lookup(
        self,
        query: str,
        *,
        domain: Optional[str] = None,
        min_score: float = 2.5,
        top_k: int = 3,
    ) -> Optional[Tuple[dict, float, dict]]:
        """
        Returns (record, score, debug) or None.
        domain: scheme | agri | None (any except pure weather — weather never uses RAG)
        """
        q = (query or "").strip()
        if not q:
            return None
        q_low = q.lower()
        # Synonym expansion (EN ↔ MR) for better agri recall
        _SYN = {
            "bollworm": "बोंड अळी",
            "bond ali": "बोंड अळी",
            "yellow mosaic": "पिवळा मोझॅक",
            "fertilizer": "खत",
            "irrigation": "सिंचन",
            "namo": "नमो शेतकरी",
            "pm kisan": "pm-kisan",
        }
        for en, mr in _SYN.items():
            if en in q_low and mr not in q_low:
                q_low = f"{q_low} {mr}"
        q_tokens = set(_tokens(q_low))

        # Candidate gather via inverted index
        cand_scores: Dict[str, float] = {}
        matched_kws: Dict[str, List[str]] = {}

        # 1) multi-word keyword hits (prefer longer phrases)
        phrases = sorted(self.inverted.keys(), key=len, reverse=True)
        for phrase in phrases:
            if len(phrase) < 2:
                continue
            if phrase in q_low:
                weight = 2.0 + min(4.0, len(phrase) / 6.0)
                for rid in self.inverted.get(phrase, [])[:40]:
                    rec = self.records.get(rid)
                    if not rec:
                        continue
                    if domain and rec["domain"] not in (domain, "flagship"):
                        # allow flagship fill for scheme/agri domains
                        if domain == "scheme" and rec["domain"] not in (
                            "scheme",
                            "flagship",
                        ):
                            continue
                        if domain == "agri" and rec["domain"] not in (
                            "agri",
                            "flagship",
                        ):
                            continue
                    cand_scores[rid] = cand_scores.get(rid, 0.0) + weight
                    matched_kws.setdefault(rid, []).append(phrase)

        # 2) token overlap boost
        for tok in q_tokens:
            if tok in self.inverted:
                for rid in self.inverted[tok][:30]:
                    rec = self.records.get(rid)
                    if not rec:
                        continue
                    if domain == "scheme" and rec["domain"] not in (
                        "scheme",
                        "flagship",
                    ):
                        continue
                    if domain == "agri" and rec["domain"] not in ("agri", "flagship"):
                        continue
                    cand_scores[rid] = cand_scores.get(rid, 0.0) + 1.0
                    matched_kws.setdefault(rid, []).append(tok)

        if not cand_scores:
            return None

        # 3) domain / crop / intent soft boosts
        ranked: List[Tuple[str, float]] = []
        generic_kw = {"योजना", "scheme", "अर्ज", "खत", "dose", "डोस", "पिक", "crop", "variant"}
        for rid, score in cand_scores.items():
            rec = self.records[rid]
            if domain == "scheme" and rec["domain"] == "scheme":
                score += 1.5
            if domain == "agri" and rec["domain"] == "agri":
                score += 1.5
            crop = (rec.get("crop") or "").lower()
            crop_en = (rec.get("crop_en") or "").lower()
            if crop and crop in q_low:
                score += 2.5
            if crop_en and crop_en in q_low:
                score += 2.5
            intent = (rec.get("intent") or "").lower()
            intent_map = {
                "fertilizer": ["खत", "fertilizer", "npk", "युरिया", "dap", "मात्रा"],
                "irrigation": ["सिंचन", "irrigation", "ठिबक"],
                "pest": ["कीड", "अळी", "pest", "bollworm", "बोंड", "माशी"],
                "disease": ["रोग", "disease", "blight", "मोझॅक", "करपा"],
                "spacing": ["अंतर", "spacing", "पेरणी"],
                "harvest": ["काढणी", "कापणी", "harvest"],
            }
            for ik, words in intent_map.items():
                if intent == ik and any(w in q_low for w in words):
                    score += 3.0 if ik in ("pest", "disease") else 2.0
            # Distinctive multi-word / brand phrases
            blob = " ".join(
                [
                    str(rec.get("title") or ""),
                    str(rec.get("direct") or ""),
                    " ".join(rec.get("keywords") or []),
                    str(rec.get("id") or ""),
                ]
            ).lower()
            distinctive = [
                "नमो शेतकरी",
                "नमो",
                "pmfby",
                "pm-kisan",
                "pm kisan",
                "महाडीबीटी",
                "mahadbt",
                "बोंड अळी",
                "bollworm",
                "पिवळा मोझॅक",
                "yellow mosaic",
            ]
            for phrase in distinctive:
                if phrase in q_low and phrase in blob:
                    score += 5.0 + min(3.0, len(phrase) / 4.0)
            # Penalize hits that only matched generic keywords
            matched = set(matched_kws.get(rid, []))
            if matched and matched.issubset(generic_kw):
                score -= 2.5
            # Prefer non-"variant" template noise
            if "variant" in (rec.get("direct") or "").lower():
                score -= 2.0
            # denser keyword coverage
            uniq = len(matched)
            score += min(3.0, uniq * 0.35)
            ranked.append((rid, score))

        ranked.sort(key=lambda x: x[1], reverse=True)
        best_id, best_score = ranked[0]
        if best_score < min_score:
            return None

        rec = self.records[best_id]
        debug = {
            "score": round(best_score, 2),
            "matched": matched_kws.get(best_id, [])[:8],
            "top": [
                {"id": i, "score": round(s, 2), "domain": self.records[i]["domain"]}
                for i, s in ranked[:top_k]
            ],
            "n_records": len(self.records),
            "n_keywords": len(self.inverted),
            "load_ms": getattr(self, "load_ms", 0),
            "loaded_from": self.loaded_from,
        }
        return rec, best_score, debug


_RAG: Optional[FlagshipRAG] = None


def get_flagship_rag() -> FlagshipRAG:
    global _RAG
    if _RAG is None:
        _RAG = FlagshipRAG()
    return _RAG


def record_to_premium(
    rec: dict,
    *,
    score: float,
    debug: dict,
    latency_ms: int,
    route: str,
) -> dict:
    sections = []
    for sec in rec.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        sections.append(
            {
                "title": sec.get("title") or "तपशील",
                "content": sec.get("content") or "",
                "color": sec.get("color") or "green",
                "icon": sec.get("icon") or "📌",
                "badge": sec.get("badge"),
            }
        )
    if rec.get("safety"):
        sections.append(
            {
                "title": "⚠️ सुरक्षा",
                "content": rec["safety"],
                "color": "amber",
                "icon": "🛡️",
            }
        )
    if rec.get("dose"):
        sections.insert(
            0,
            {
                "title": "🧪 डोस",
                "content": str(rec["dose"]),
                "color": "amber",
                "icon": "💉",
                "badge": "Dose",
            },
        )

    domain = rec.get("domain") or "rag"
    intent = "scheme" if domain in ("scheme", "flagship") and route == "scheme" else (
        "agri_advisory" if route == "agri" else "general"
    )
    if route == "scheme":
        intent = "scheme"
        type_name = "scheme"
    elif route == "agri":
        intent = "agri_advisory"
        type_name = "agri_advisory"
    else:
        intent = "general"
        type_name = "general"

    direct = rec.get("direct") or ""
    raw = direct
    if sections:
        # keep answer readable
        extra = "\n".join(
            f"{s.get('icon','')} {s.get('title')}: {s.get('content')}" for s in sections[:4]
        )
        raw = f"{direct}\n\n{extra}".strip()

    return {
        "title": rec.get("title") or "AI Krushi Mitra",
        "direct_answer": direct,
        "type": type_name,
        "sections": sections,
        "reference": rec.get("reference") or "Flagship JSON RAG",
        "raw_clean": raw,
        "meta": {
            "intent": intent,
            "confidence": min(0.98, 0.75 + score / 20.0),
            "latency_ms": latency_ms,
            "latency_class": "fast",
            "cache_hit": True,
            "device": "json-rag",
            "mode": f"rag_{route}",
            "neural": False,
            "model_name": "flagship-json-rag",
            "source": "flagship_rag",
            "rag_id": rec.get("id"),
            "rag_score": score,
            "rag_domain": domain,
            "crop": rec.get("crop"),
            "tokens": max(40, len(raw.split())),
            "rag_debug": {
                "matched": debug.get("matched"),
                "top": debug.get("top"),
                "n_records": debug.get("n_records"),
            },
        },
    }


def rag_chat_response(
    query: str,
    *,
    route: str = "auto",
    min_score: float = 2.5,
) -> Optional[Dict[str, Any]]:
    """
    Build full chat JSON payload from RAG hit, or None.
    route: auto | scheme | agri | general
    """
    t0 = time.time()
    rag = get_flagship_rag()

    domain = None
    if route == "scheme":
        domain = "scheme"
    elif route == "agri":
        domain = "agri"
    elif route == "general":
        domain = None  # search all non-weather knowledge
        min_score = max(min_score, 3.0)

    hit = rag.lookup(query, domain=domain, min_score=min_score)
    if not hit:
        # auto: try scheme then agri
        if route == "auto":
            hit = rag.lookup(query, domain="scheme", min_score=min_score)
            if hit:
                route = "scheme"
            else:
                hit = rag.lookup(query, domain="agri", min_score=min_score)
                if hit:
                    route = "agri"
        if not hit:
            return None

    rec, score, debug = hit
    # infer route from domain if auto
    if route == "auto":
        route = "scheme" if rec.get("domain") in ("scheme", "flagship") else "agri"

    latency = int((time.time() - t0) * 1000)
    premium = record_to_premium(
        rec, score=score, debug=debug, latency_ms=latency, route=route
    )
    answer = premium.get("raw_clean") or premium.get("direct_answer") or ""
    return {
        "answer": answer,
        "answer_clean": answer,
        "premium": premium,
        "latency_ms": latency,
        "device": "json-rag",
        "mode": premium["meta"]["mode"],
        "gen_tokens": premium["meta"].get("tokens", 60),
        "think": (
            f"Flagship JSON RAG route={route} id={rec.get('id')} "
            f"score={score:.2f} matched={debug.get('matched')} "
            f"records={debug.get('n_records')} load_ms={debug.get('load_ms')}"
        ),
    }
