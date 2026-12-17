"""Lightweight Autonomous Multi-Agent Coordinator for KrushiVerse-AI.

Orchestrates 4 specialized runtime roles over the verified PyTorch MiniLMPro + RAG stack:
  1. MemoryAgent         — Loads persistent farm/session profile & resolves follow-ups.
  2. RetrieverToolAgent  — Executes hybrid Bi-Encoder/CrossReranker search + agri_tools.
  3. NeuralReasonerAgent — Runs grounded MiniLMPro inference (or Phase-A router for chat/weather).
  4. VerifierGapAgent    — Validates dosage/safety via DataQualityGate & logs missing gaps.
"""

from __future__ import annotations

import time
from typing import Any

from core.inference.grounded_rag import build_grounded_context, log_query_gap_candidate
from products.farmer.llm.memory_store import user_memory_store


def run_multi_agent_chat(
    generator: Any,
    query: str,
    *,
    session_id: str = "qa_portal_default",
    engine_mode: str = "rag_neural",
    max_tokens: int = 350,
    temperature: float = 0.25,
    language: str = "auto",
    previous_query: str | None = None,
) -> dict[str, Any]:
    """Execute the 4-agent grounded pipeline for interactive chat & QA testing."""
    from core.inference.standalone_generator import classify_chat_intent

    t0 = time.time()
    q = (query or "").strip()
    trace: list[dict[str, Any]] = []

    # 1. MemoryAgent — Load session, extract implicit farm profile on turn 1, & resolve follow-ups
    mem = user_memory_store.get_or_create_session(session_id)
    effective_q = q
    lang_override = language
    q_low = q.lower()
    anchor_prev = (previous_query or mem.last_query or "").strip()
    is_followup = bool(
        anchor_prev
        and len(q.split()) <= 12
        and any(k in q_low for k in ("above", "refine", "english", "marathi", "hindi", "explain", "translate", "यावर", "इंग्रजी", "मराठी", "पुन्हा"))
    )
    if is_followup:
        effective_q = anchor_prev
        if any(k in q_low for k in ("english", "इंग्रजी")):
            lang_override = "en"
        elif any(k in q_low for k in ("marathi", "मराठी")):
            lang_override = "mr"
        elif any(k in q_low for k in ("hindi", "हिंदी")):
            lang_override = "hi"
    else:
        try:
            imp_loc, imp_ac, imp_crops = user_memory_store._extract_implicit_profile(q)
            if imp_loc:
                mem.location = imp_loc
            if imp_ac and imp_ac > 0:
                mem.acres = imp_ac
            for cp in imp_crops:
                if cp and cp not in mem.primary_crops:
                    mem.primary_crops.append(cp)
        except Exception:
            pass

    profile_summary = user_memory_store.build_memory_context_prompt(session_id)
    trace.append({
        "agent": "MemoryAgent",
        "followup_resolved": is_followup,
        "effective_query": effective_q,
        "lang_override": lang_override,
        "session_crops": list(mem.primary_crops),
        "location": mem.location,
        "acres": mem.acres,
    })

    # 2. RetrieverToolAgent — Route non-agri safely, else gather cached grounded evidence + tools
    chat_intent = classify_chat_intent(effective_q)
    use_rag = engine_mode == "rag_neural"
    rag_res: dict[str, Any] = {
        "context_text": "",
        "citations": [],
        "tools_used": [],
        "has_evidence": False,
        "low_confidence": False,
        "confidence": 1.0,
        "cache_hit": False,
    }
    force_neural = not (use_rag and chat_intent in ("greeting", "thanks", "identity", "weather"))
    # If farmer asks about symptoms/spray/leaf scan without naming the crop, anchor using recent Vision diagnosis
    retrieval_q = effective_q
    if mem.last_vision_diagnosis and any(k in effective_q.lower() for k in ("रोग", "फवारणी", "औषध", "उपाय", "पाना", "फोटो", "leaf", "disease", "spray", "treatment", "scan")):
        diag_crop = mem.last_vision_diagnosis.split("(")[0].replace("_", " ").strip()
        if diag_crop and diag_crop.lower() not in effective_q.lower():
            retrieval_q = f"{diag_crop} {effective_q}".strip()

    session_profile = {
        "location": mem.location,
        "acres": mem.acres,
        "crops": list(mem.primary_crops),
        "last_vision_diagnosis": mem.last_vision_diagnosis,
    }
    if use_rag and force_neural:
        pref = lang_override if lang_override in ("en", "hi", "mr") else None
        rag_res = build_grounded_context(
            retrieval_q,
            top_k=3,
            prefer_lang=pref,
            log_gaps=True,
            session_profile=session_profile,
        )

    trace.append({
        "agent": "RetrieverToolAgent",
        "intent": chat_intent,
        "tools_used": rag_res.get("tools_used") or [],
        "evidence_found": bool(rag_res.get("has_evidence")),
        "low_confidence": bool(rag_res.get("low_confidence")),
        "confidence": rag_res.get("confidence"),
        "citation_count": len(rag_res.get("citations") or []),
        "cache_hit": bool(rag_res.get("cache_hit")),
    })

    # 3. NeuralReasonerAgent — Inject session memory after [1] evidence & run bounded decode
    rag_ctx = rag_res.get("context_text") or None
    if force_neural and profile_summary and rag_ctx:
        rag_ctx = f"{rag_ctx}\n{profile_summary}"
    elif force_neural and profile_summary and not use_rag:
        rag_ctx = profile_summary

    eff_max_toks = int(max_tokens or 350)
    if use_rag and rag_ctx and len(rag_ctx.splitlines()) == 1:
        eff_max_toks = min(eff_max_toks, 180)

    gen_res = generator.generate_chat_response(
        effective_q,
        max_tokens=eff_max_toks,
        temperature=float(temperature or 0.25),
        force_neural=force_neural,
        language=lang_override,
        rag_context=rag_ctx if force_neural else None,
    )
    ans_text = str(gen_res.get("answer") or "")
    think_text = str(gen_res.get("think") or "")
    trace.append({
        "agent": "NeuralReasonerAgent",
        "mode": gen_res.get("mode"),
        "gen_tokens": int(gen_res.get("gen_tokens") or 0),
        "neural_used": bool(gen_res.get("neural_used")),
    })

    # 4. VerifierGapAgent — Safety check + Smart Abstain Clarification + session update + missing-gap capture
    dose_ok = True
    dose_note = "ok"
    try:
        from products.farmer.agents.data_quality_gate import DataQualityGate

        dose_ok, dose_note = DataQualityGate().gate3_dose_range(ans_text)
    except Exception:
        pass

    abstained_or_clarified = False
    if (
        use_rag
        and force_neural
        and rag_res.get("low_confidence")
        and float(rag_res.get("confidence") or 0.0) < 0.28
        and not (rag_res.get("tools_used") or [])
        and "KVK" not in ans_text
    ):
        ans_text = (
            ans_text.rstrip()
            + "\n\n⚠️ **स्पष्टता सूचना (Low Confidence):** अचूक सल्ल्यासाठी कृपया पिकाचे नाव, जिल्हा व रोगाची लक्षणे स्पष्ट लिहा किंवा जवळच्या कृषी विज्ञान केंद्राशी (KVK) संपर्क साधा."
        )
        abstained_or_clarified = True

    gap_logged = False
    if use_rag and force_neural and (not rag_res.get("has_evidence") or rag_res.get("low_confidence") or not dose_ok or "could not generate" in ans_text.lower()):
        reason = (
            "missing_evidence" if not rag_res.get("has_evidence")
            else ("low_confidence_retrieval" if rag_res.get("low_confidence") else f"verify_flag:{dose_note}")
        )
        gap_logged = log_query_gap_candidate(
            effective_q,
            reason=reason,
            top_score=float(rag_res.get("confidence") or 0.0),
        )

    user_memory_store.update_session(
        session_id,
        query=effective_q,
        response_summary=ans_text[:220],
    )
    trace.append({
        "agent": "VerifierGapAgent",
        "dose_ok": dose_ok,
        "dose_note": dose_note,
        "abstained_or_clarified": abstained_or_clarified,
        "gap_logged": gap_logged,
    })

    ckpt_name = str(gen_res.get("checkpoint_loaded") or "checkpoint_sft_final.pt").split("\\")[-1].split("/")[-1]
    if not force_neural:
        route_used = str(gen_res.get("mode") or f"chat_router:{chat_intent}")
    elif use_rag:
        route_used = f"rag-neural-pt ({ckpt_name})"
    else:
        route_used = f"raw-neural-pt ({ckpt_name})"

    return {
        "query": q,
        "effective_query": effective_q,
        "answer": ans_text,
        "think": think_text,
        "route_used": route_used,
        "neural_used": bool(gen_res.get("neural_used")),
        "gen_tokens": int(gen_res.get("gen_tokens") or 0),
        "checkpoint_loaded": gen_res.get("checkpoint_loaded"),
        "device": gen_res.get("device"),
        "citations": rag_res.get("citations") or [],
        "tools_used": rag_res.get("tools_used") or [],
        "evidence_preview": rag_ctx or "",
        "memory_context": profile_summary,
        "agent_trace": trace,
        "gap_logged": gap_logged,
        "latency_ms": max(1, int((time.time() - t0) * 1000)),
    }
