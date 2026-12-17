"""Unified Evidence Grounding Builder with Neural Sentence-Level Compression.

Combines:
  1. Deterministic Symbolic Agri Math Solver (`solve_agri_math`)
  2. Agronomic Weather-Pest Threshold Tool (`analyze_weather_pest_condition`)
  3. Cross-Lingual Contrastive Bi-Encoder + BM25 Hybrid Search (`hybrid_retriever`)
  4. Sentence-level neural Bi-Encoder + language + specificity reranking so
     even a compact 18M neural reader fits 100% of exact facts inside prompt budget.
"""

from __future__ import annotations

from collections import OrderedDict
import hashlib
import json
from pathlib import Path
import re
from typing import Any

import numpy as np

from core.inference.agri_tools import (
    analyze_weather_pest_condition,
    fetch_live_market_tool,
    scale_acreage_hint,
    solve_agri_math,
)
from core.paths import REPO_ROOT

_RAG_CONTEXT_CACHE: OrderedDict[tuple[str, str, int], dict[str, Any]] = OrderedDict()
_RAG_CACHE_MAX = 256
_USER_GAP_LOG = REPO_ROOT / "data" / "lake" / "gaps" / "user_query_gaps.jsonl"


def log_query_gap_candidate(query: str, reason: str, top_score: float = 0.0) -> bool:
    """Append low-confidence or uncovered live user queries for weekly gap-fill training."""
    q = _clean_text(query)
    if len(q) < 10:
        return False
    try:
        from factory.learning.eval_holdout import is_eval_overlap

        if is_eval_overlap(q, ""):
            return False
    except Exception:
        pass
    _USER_GAP_LOG.parent.mkdir(parents=True, exist_ok=True)
    qid = hashlib.sha1(q.lower().encode("utf-8")).hexdigest()[:12]
    try:
        if _USER_GAP_LOG.exists():
            tail = _USER_GAP_LOG.read_text(encoding="utf-8", errors="ignore").splitlines()[-200:]
            if any(f'"{qid}"' in ln for ln in tail):
                return False
        rec = {
            "qid": qid,
            "query": q,
            "reason": reason,
            "top_score": round(float(top_score), 4),
        }
        with _USER_GAP_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False

_DEV_TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")
_DEV_CHAR_RE = re.compile(r"[\u0900-\u097F]")
_QUANT_RE = re.compile(r"\d+(?:\.\d+)?|%|°c|ml|gm|kg|cm|pmfby|apeda|hanpv|dap|npk|19:19:19", re.I)


def _clean_text(text: str) -> str:
    s = (text or "").translate(_DEV_TO_ASCII)
    return re.sub(r"\s+", " ", s).strip()


def _split_atomic_facts(title: str, content: str) -> list[str]:
    """Split a retrieved KB doc into self-contained, informative evidence sentences."""
    c = _clean_text(content)
    c = re.sub(r"\s*source=.*$", "", c, flags=re.I).strip()
    clean_title = re.sub(r"^(?:Disease & Pest|Crop Guide|Fertilizer Guide|Government Scheme|Irrigation Guide|Mandi Price):\s*", "", _clean_text(title)).strip()

    # Keep market / scheme docs cohesive enough so crop, location, and numbers stay together
    if clean_title and ("Mandi Price" in title or "APMC" in title or "Market price" in c):
        return [f"{_clean_text(title)} — {c[:240]}"]

    parts = re.split(r"(?<=[.।!?])\s+|\s*\n+\s*", c)
    facts: list[str] = []
    seen: set[str] = set()
    for part in parts:
        p = part.strip(" -:/•\"'")
        if p.startswith("(") and p.endswith(")"):
            p = p[1:-1].strip()
        elif p.startswith("("):
            p = p[1:].strip()
        pl = p.lower()
        if len(p) < 24 or "फोटो अपलोड" in p or "checklist" in pl:
            continue
        if pl.startswith(("arrivals ", "date:", "source:", "portal:", "eligibility:")):
            continue
        if len(p) < 60 and any(f in p for f in ("चांगला भाव मिळतो", "उत्पादन वाढते", "अत्यंत महत्त्वाचे आहे")):
            continue
        # Skip thin title-only lead lines when the doc contains richer prose facts
        if len(parts) > 1 and len(p) < 75 and re.match(r"^(?:disease/pest|government scheme|crop guide|fertilizer guide|irrigation guide):", pl):
            continue
        if len(parts) > 1 and not _QUANT_RE.search(p):
            title_norm = re.sub(r"^(?:Disease & Pest|Crop Guide|Fertilizer Guide|Government Scheme|Irrigation Guide):\s*", "", _clean_text(title)).lower()
            if p.lower().rstrip(".?!") == _clean_text(title).lower().rstrip(".?!") or (title_norm and title_norm in pl and len(p) < len(title_norm) + 45):
                continue
            if " / " in p and len(p) < 165 and not any(v in p for v in ("करा", "द्या", "ठेवा", "वापरा", "असतात", "होतो", "अत्यंत महत्त्वाचा", "is ", "are ", "apply", "spray", "avoid")):
                continue
        key = pl[:80]
        if key in seen:
            continue
        seen.add(key)
        facts.append(p)
    if not facts and c:
        facts.append(f"{clean_title}: {c[:240]}" if clean_title else c[:240])
    return facts


def _select_top_sentences_with_metrics(
    query: str,
    hits: list[dict[str, Any]],
    *,
    max_sentences: int = 3,
    prefer_lang: str | None = None,
) -> tuple[list[str], dict[str, Any]]:
    """Rank sentences across top retrieved docs and also report confidence metrics."""
    from core.taxonomy.aliases import resolve_crops_smart, stem_mr_token
    from products.farmer.knowledge.embeddings import embedding_provider

    q_clean = _clean_text(query)
    if prefer_lang in ("en", "hi", "mr"):
        q_target_lang = prefer_lang
    else:
        try:
            from core.gateway.decg.lang_detect import resolve_content_language

            q_target_lang = resolve_content_language(q_clean)
        except Exception:
            q_target_lang = "mr" if _DEV_CHAR_RE.search(q_clean) else "en"
    q_has_dev = q_target_lang in ("mr", "hi")
    q_crops = set(resolve_crops_smart(q_clean))
    q_toks = {stem_mr_token(t) for t in re.findall(r"[\w\u0900-\u097F]+", q_clean.lower()) if len(t) >= 2}

    candidates: list[tuple[float, str]] = []
    cand_texts: list[str] = []

    for doc_rank, h in enumerate(hits):
        doc = h.get("doc") or {}
        title = str(doc.get("title") or "").strip()
        content = str(doc.get("content") or "").strip()
        if not content:
            continue
        doc_cat = str(doc.get("category") or "")
        doc_bonus = max(0.0, 0.35 - 0.10 * doc_rank)
        if str(doc.get("id") or "").startswith("skill_"):
            doc_bonus -= 0.18
        for sent in _split_atomic_facts(title, content):
            s_toks = {stem_mr_token(t) for t in re.findall(r"[\w\u0900-\u097F]+", sent.lower()) if len(t) >= 2}
            shared = q_toks & s_toks
            overlap = len(shared) / max(1, len(q_toks))
            rare_overlap = len([t for t in shared if len(t) >= 4]) / max(1, len(q_toks))
            dev_cnt = len(_DEV_CHAR_RE.findall(sent))
            lat_cnt = len(re.findall(r"[A-Za-z]", sent))
            if q_has_dev:
                lang_bonus = 0.75 if dev_cnt >= 6 else -0.55
                if lat_cnt > dev_cnt and dev_cnt < 25:
                    lang_bonus -= 0.45
                if q_target_lang == "hi" and any(w in sent for w in (" में ", " का ", " करें", " नहीं", " क्या", " लिए", " पत्तियों")):
                    lang_bonus += 0.55
            else:
                lang_bonus = 0.75 if lat_cnt >= max(10, dev_cnt) else -0.55

            sl = sent.lower()
            ql = q_clean.lower()
            quant_bonus = 0.45 if _QUANT_RE.search(sent) else 0.0

            asks_organic = any(k in ql for k in ("सेंद्रिय", "जैविक", "निंबोळी", "organic", "bio", "nske", "hanpv"))
            asks_control = asks_organic or any(k in ql for k in ("फवारा", "उपाय", "प्रमाण", "डोस", "किती", "कधी", "control", "spray", "dose"))
            ctrl_bonus = 0.40 if (asks_control and any(k in sl for k in ("control:", "organic", "सेंद्रिय", "नियंत्रण", "फवारा", "अर्क", "प्रमाण", "डोस", "उपाय", "hanpv"))) else 0.0
            if asks_organic:
                if any(k in sl for k in ("सेंद्रिय", "जैविक", "निंबोळी अर्क", "nske", "organic", "hanpv", "trichoderma", "शेणखत", "फेरोमोन")):
                    ctrl_bonus += 0.90
                if "निंबोळी अर्क" in ql and "निंबोळी अर्क" in sl:
                    ctrl_bonus += 0.95
                if any(k in sl for k in ("रासायनिक", "chemical", "इमामेक्टिन", "emamectin", "chlorpyrifos", "क्लोरपायरिफॉस", "imidacloprid", "कार्बेन्डाझिम")):
                    ctrl_bonus -= 0.70

            asks_price = any(k in ql for k in ("mandi", "price", "market", "apmc", "भाव", "बाजारभाव", "दर", "रुपये", "rate"))
            price_bonus = 1.15 if (asks_price and any(k in sl for k in ("mandi price", "market price", "apmc", "quintal", "₹", "भाव", "क्विंटल"))) else 0.0

            asks_sowing = any(k in ql for k in ("sowing", "time", "season", "when", "पेरणी", "हंगाम", "कधी"))
            sow_bonus = 0.95 if (asks_sowing and any(k in sl for k in ("sowing", "kharif", "rabi", "june", "july", "october", "पेरणी", "हंगाम", "खरीप", "रब्बी"))) else 0.0

            asks_scheme = any(k in ql for k in ("योजना", "अनुदान", "प्रीमियम", "टक्के", "निर्यात", "नोंदणी", "apeda", "pmfby", "शेततळे", "scheme", "subsidy"))
            scheme_bonus = 0.0
            if asks_scheme:
                if (doc_cat == "Government Scheme" or "government scheme" in title.lower()) and overlap > 0:
                    scheme_bonus += 0.90
                if any(k in sl for k in ("योजना", "अनुदान", "प्रीमियम", "%", "apeda", "pmfby", "शेततळे", "नोंदणी")) and rare_overlap > 0:
                    scheme_bonus += 0.85

            s_crops = set(resolve_crops_smart(f"{title} {sent}"))
            crop_align_bonus = 0.0
            if asks_scheme and overlap > 0 and (doc_cat == "Government Scheme" or "शेततळे" in ql or "pmfby" in ql):
                crop_align_bonus = 0.15 if (q_crops & s_crops) else 0.0
            elif q_crops and s_crops:
                crop_align_bonus = 0.50 if (q_crops & s_crops) else -0.95

            unit_bonus = 0.30 if any(u in q_toks and u in s_toks for u in ("टन", "किलो", "लिटर", "मिली", "ग्रॅम", "टक्के", "दिवस", "दिन", "एकर", "kg", "ml", "ton")) else 0.0

            base_score = (
                doc_bonus
                + 0.70 * overlap
                + 1.25 * rare_overlap
                + lang_bonus
                + quant_bonus
                + ctrl_bonus
                + price_bonus
                + sow_bonus
                + scheme_bonus
                + crop_align_bonus
                + unit_bonus
            )
            display = sent
            if len(sent) < 200:
                short_title = re.sub(r"^(?:Disease & Pest|Crop Guide|Fertilizer Guide|Government Scheme|Irrigation Guide):\s*", "", _clean_text(title))
                m_dev = re.search(r"\(([^)]*[\u0900-\u097F][^)]*)\)", short_title)
                if q_has_dev and m_dev:
                    tag = m_dev.group(1).strip()[:45]
                else:
                    tag = short_title.split("(")[0].strip()[:45]
                if tag and tag.lower() not in sent.lower():
                    display = f"{tag} — {sent}"
            candidates.append((base_score, display[:320]))
            cand_texts.append(display[:320])

    if not candidates:
        return [], {"top_sim": 0.0, "top_ce": 0.0, "top_overlap": 0.0, "low_confidence": True}

    try:
        q_vec = embedding_provider.embed_text(q_clean)
        s_vecs = embedding_provider.embed_batch(cand_texts)
        sims = s_vecs @ q_vec
    except Exception:
        sims = np.zeros(len(candidates), dtype=np.float32)

    # Fast pre-filter to top 12 candidates before CrossReranker for 3x faster latency on CPU/GPU
    order = np.argsort([candidates[i][0] + 0.55 * float(sims[i]) for i in range(len(candidates))])[::-1]
    rerank_indices = [int(i) for i in order[:12]]
    ce_scores = np.zeros(len(candidates), dtype=np.float32)
    try:
        from core.retrieval.reranker import load_cross_reranker

        if not hasattr(_select_top_sentences_with_metrics, "_reranker"):
            _select_top_sentences_with_metrics._reranker = load_cross_reranker()
        reranker = getattr(_select_top_sentences_with_metrics, "_reranker", None)
        if reranker is not None and rerank_indices:
            sub_texts = [cand_texts[i] for i in rerank_indices]
            sub_ce = reranker.score_candidates(q_clean, sub_texts)
            for idx_pos, ce_val in zip(rerank_indices, sub_ce):
                ce_scores[idx_pos] = float(ce_val)
    except Exception:
        pass

    rescored: list[tuple[float, str, float, float, float]] = []
    for (base, disp), sim, ce in zip(candidates, sims, ce_scores):
        s_toks = {stem_mr_token(t) for t in re.findall(r"[\w\u0900-\u097F]+", disp.lower()) if len(t) >= 2}
        ov = len(q_toks & s_toks) / max(1, len(q_toks))
        rescored.append((base + 0.55 * float(sim) + 0.45 * float(ce), disp, ov, float(sim), float(ce)))

    rescored.sort(key=lambda x: x[0], reverse=True)
    selected: list[str] = []
    seen_disp: set[str] = set()
    best_ov, best_sim, best_ce = 0.0, 0.0, 0.0
    for idx_r, (_, disp, ov, sim, ce) in enumerate(rescored):
        if idx_r == 0:
            best_ov, best_sim, best_ce = ov, sim, ce
        if ov == 0.0 and sim < 0.30 and ce < 0.0:
            continue
        sig = disp.lower()[:70]
        if sig in seen_disp:
            continue
        seen_disp.add(sig)
        selected.append(disp)
        if len(selected) >= max_sentences:
            break

    low_conf = (not selected) or (best_ov < 0.12 and best_sim < 0.42 and best_ce < 0.15)
    return selected, {
        "top_sim": round(best_sim, 4),
        "top_ce": round(best_ce, 4),
        "top_overlap": round(best_ov, 4),
        "low_confidence": low_conf,
    }


def _select_top_sentences(query: str, hits: list[dict[str, Any]], *, max_sentences: int = 3, prefer_lang: str | None = None) -> list[str]:
    """Rank sentences across top retrieved docs by Bi-Encoder similarity, query overlap, and specificity."""
    selected, _ = _select_top_sentences_with_metrics(
        query,
        hits,
        max_sentences=max_sentences,
        prefer_lang=prefer_lang,
    )
    return selected


def build_grounded_context(
    query: str,
    *,
    top_k: int = 3,
    prefer_lang: str | None = None,
    log_gaps: bool = False,
    session_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Retrieve ranked hybrid evidence + deterministic/live tool verification for `rag_neural`."""
    try:
        from core.inference.standalone_generator import classify_chat_intent

        if classify_chat_intent(query) in ("greeting", "thanks", "identity", "weather"):
            return {
                "query": query,
                "context_text": "",
                "citations": [],
                "tools_used": [],
                "has_evidence": False,
                "low_confidence": False,
                "confidence": 1.0,
                "cache_hit": False,
            }
    except Exception:
        pass

    prof = session_profile or {}
    s_loc = str(prof.get("location") or "").strip()
    s_acres = prof.get("acres")
    s_crops = ",".join(str(c) for c in (prof.get("crops") or []))
    prof_sig = f"{s_loc.lower()}|{s_acres or ''}|{s_crops.lower()}"

    cache_key = (_clean_text(query).lower(), str(prefer_lang or "auto"), int(top_k), prof_sig)
    cached = _RAG_CONTEXT_CACHE.get(cache_key)
    if cached is not None:
        _RAG_CONTEXT_CACHE.move_to_end(cache_key)
        return {**cached, "cache_hit": True}

    blocks: list[str] = []
    citations: list[dict[str, Any]] = []
    tools_used: list[str] = []

    math_res = solve_agri_math(query)
    if math_res:
        blocks.append(f"[1] Verified Calculation: {math_res['evidence_text']}")
        tools_used.append("agri_math_tool")

    market_res = fetch_live_market_tool(query, session_location=s_loc or None)
    if market_res:
        blocks.append(f"[{len(blocks) + 1}] {market_res['evidence_text']}")
        tools_used.append("live_market_tool")
        citations.append({
            "id": f"market_tool_{market_res.get('acquisition_mode', 'feed')}",
            "title": f"Mandi Tool: {market_res.get('crop') or 'Crop'} @ {market_res.get('district') or 'Maharashtra'}",
            "source": market_res.get("acquisition_mode") or "market_feed",
            "crop": market_res.get("crop") or "",
            "rrf_score": 1.0,
        })

    wx_pest = analyze_weather_pest_condition(query)
    if wx_pest:
        blocks.append(f"[{len(blocks) + 1}] Weather-Pest Analysis: {wx_pest}")
        tools_used.append("weather_pest_tool")

    top_rrf = 0.0
    sent_metrics: dict[str, Any] = {"top_sim": 0.0, "top_ce": 0.0, "top_overlap": 0.0, "low_confidence": True}
    try:
        from products.farmer.knowledge.hybrid_search import hybrid_retriever

        hits = hybrid_retriever.hybrid_search(query, top_k=max(top_k, 4))
        for h in hits[:top_k]:
            doc = h.get("doc") or {}
            rrf = round(float(h.get("rrf_score") or 0.0), 5)
            top_rrf = max(top_rrf, rrf)
            citations.append(
                {
                    "id": doc.get("id"),
                    "title": str(doc.get("title") or "").strip(),
                    "source": doc.get("source") or "ICAR/SAU KB",
                    "crop": doc.get("crop") or "",
                    "rrf_score": rrf,
                }
            )
        sent_budget = 1 if (math_res or market_res) else 3
        top_sents, sent_metrics = _select_top_sentences_with_metrics(
            query,
            hits,
            max_sentences=sent_budget,
            prefer_lang=prefer_lang,
        )
        for sent in top_sents:
            blocks.append(f"[{len(blocks) + 1}] {sent}")
    except Exception:
        pass

    acre_hint = scale_acreage_hint(query, float(s_acres) if s_acres else None)
    if acre_hint and len(blocks) < 3:
        blocks.append(f"[{len(blocks) + 1}] {acre_hint}")
        tools_used.append("acreage_memory_tool")

    context_text = "\n".join(blocks[:3]).strip()
    tool_grounded = bool(math_res or market_res or wx_pest)
    low_confidence = (not context_text) or (not tool_grounded and bool(sent_metrics.get("low_confidence")))
    confidence = 1.0 if tool_grounded else round(
        min(1.0, max(0.0, 0.5 * float(sent_metrics.get("top_sim") or 0.0) + 0.5 * max(0.0, float(sent_metrics.get("top_overlap") or 0.0)))),
        4,
    )

    if log_gaps and low_confidence:
        reason = "no_relevant_evidence" if not context_text else "low_confidence_retrieval"
        log_query_gap_candidate(query, reason, top_score=confidence or top_rrf)

    result = {
        "query": query,
        "context_text": context_text,
        "citations": citations,
        "tools_used": tools_used,
        "has_evidence": bool(context_text),
        "low_confidence": low_confidence,
        "confidence": confidence,
        "metrics": sent_metrics,
        "cache_hit": False,
    }
    _RAG_CONTEXT_CACHE[cache_key] = result
    if len(_RAG_CONTEXT_CACHE) > _RAG_CACHE_MAX:
        _RAG_CONTEXT_CACHE.popitem(last=False)
    return result
