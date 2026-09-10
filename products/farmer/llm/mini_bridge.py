"""Bridge platform synthesizer / API to Mini inference chain (Sprint 16 / FP-9)."""

from __future__ import annotations

import re
from typing import Any

from products.farmer.config import settings


_ANTIBIOTIC_RX = None  # built lazily from the canonical registry (see below)


def _antibiotic_rx():
    """Canonical antibiotic matcher shared with the safety firewall and graph
    arbiter — built from ANTIBIOTIC_NAME_VARIANTS so spelling coverage cannot
    drift between layers (prod-grace: each layer previously missed variants
    the others caught)."""
    global _ANTIBIOTIC_RX
    if _ANTIBIOTIC_RX is None:
        from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall

        variants = sorted(
            AgronomicSafetyFirewall.ANTIBIOTIC_NAME_VARIANTS, key=len, reverse=True
        )
        _ANTIBIOTIC_RX = re.compile(
            "(?i)(" + "|".join(re.escape(v) for v in variants) + ")"
        )
    return _ANTIBIOTIC_RX


def _sanitize_antibiotic(answer: str, agent_outputs: dict[str, Any] | None, *, language: str = "mr") -> tuple[str, bool]:
    """Strip antibiotic sentences hallucinated for non-bacterial diseases.

    The 18M model occasionally recommends Streptocycline/Streptomycin for viral,
    fungal, or pest problems (e.g. chilli leaf curl virus). Antibiotics are only
    legitimate for bacterial diseases, so when the agent resolved a positively
    non-bacterial KB disease, drop those sentences and append a correction note
    (worded to avoid the banned strings themselves). Bacterial or unclassified
    diagnoses are left untouched.
    """
    if not answer or not _antibiotic_rx().search(answer):
        return answer, False
    d = (agent_outputs or {}).get("disease") or {}
    if not isinstance(d, dict) or d.get("disease_id") in (None, "needs_photo", "healthy"):
        return answer, False
    from products.farmer.vision.disease_classifier import DISEASE_PATTERNS

    name = f"{d.get('disease_identified_en') or ''} {d.get('disease_identified_mr') or ''}"
    is_bacterial = any(p.search(name) for p in DISEASE_PATTERNS.get("bacterial", []))
    non_bact_pats = [
        p
        for key in ("virus", "powdery", "bollworm")
        for p in DISEASE_PATTERNS.get(key, [])
    ]
    if is_bacterial or not any(p.search(name) for p in non_bact_pats):
        return answer, False
    kept = [s for s in re.split(r"(?<=[।.!\n])", answer) if not _antibiotic_rx().search(s)]
    stripped = "".join(kept).strip()
    if language in ("mr", "marathi", "hi", "hindi"):
        note = (
            "⚠️ **सुरक्षा दुरुस्ती:** प्रतिजैविके (antibiotics) बुरशीजन्य, विषाणूजन्य व "
            "किडींच्या रोगांवर प्रभावी नाहीत — ती केवळ जिवाणूजन्य रोगांसाठी, तज्ञांच्या "
            "सल्ल्यानेच वापरावीत. उत्तरातील असंबद्ध प्रतिजैविक शिफारस वगळण्यात आली आहे."
        )
        fallback = (
            "या रोगासाठी प्रतिजैविक शिफारस नाही. रोगाची लक्षणे व सेंद्रिय उपायांसाठी "
            "वरील तज्ञ शिफारशी पहा किंवा स्थानिक कृषी तज्ञांचा सल्ला घ्या."
        )
    else:
        note = (
            "⚠️ **Safety correction:** Antibiotics are not effective against fungal, viral, "
            "or pest damage — only for bacterial diseases under expert advice. An irrelevant "
            "antibiotic recommendation was removed from the answer above."
        )
        fallback = (
            "No antibiotic is recommended for this condition. See the expert advisory above "
            "for symptoms and organic measures, or consult a local agronomist."
        )
    if language in ("hi", "hindi"):
        note = "⚠️ **सुरक्षा सुधार:** असंबंधित एंटीबायोटिक सिफारिश हटा दी गई है। किसी उपचार से पहले स्थानीय कृषि विशेषज्ञ से समस्या की पुष्टि कराएं।"
        fallback = "इस स्थिति के लिए एंटीबायोटिक की सलाह नहीं दी जा रही है। स्थानीय कृषि विशेषज्ञ से सलाह लें।"
    # Never restore rejected text to satisfy a length threshold (R4): if nothing
    # safe remains, return the correction plus a non-antibiotic fallback.
    if len(stripped) < 100:
        return f"{fallback}\n\n{note}", True
    return f"{stripped}\n\n{note}", True


def agent_outputs_to_notes(agent_outputs: dict[str, Any] | None, *, max_notes: int = 8) -> list[str]:
    """Flatten specialist agent outputs into clear advisory notes for LLM synthesis."""
    notes: list[str] = []
    if not agent_outputs:
        return notes
    for key, val in agent_outputs.items():
        if key in {"advanced_rag", "vision"}:
            continue
        if isinstance(val, dict):
            if key == "disease":
                d_name = val.get("disease_identified_mr") or val.get("disease_identified_en")
                if d_name:
                    notes.append(f"रोग निदान: {d_name}")
                sym = val.get("symptoms_mr") or val.get("symptoms_en")
                if sym:
                    notes.append(f"लक्षणे: {sym}")
                org_tx = (val.get("organic_treatment") or {}).get("mr") or (val.get("organic_treatment") or {}).get("en")
                if org_tx:
                    notes.append(f"सेंद्रिय उपाय: {org_tx}")
                chem_tx = (val.get("chemical_treatment") or {}).get("mr") or (val.get("chemical_treatment") or {}).get("en")
                if chem_tx:
                    notes.append(f"रासायनिक उपाय: {chem_tx}")
                continue

            if key == "weather":
                temp = val.get("temperature_c")
                rh = val.get("relative_humidity_pct")
                rain = val.get("rainfall_mm_24h")
                if temp is not None:
                    notes.append(f"हवामान: तापमान {temp}°C, आर्द्रता {rh}%, पाऊस {rain} मिमी")
                if val.get("weather_alerts"):
                    for alert in val["weather_alerts"]:
                        notes.append(f"हवामान इशारे: {alert}")
                continue

            if key == "fertilizer":
                sched = val.get("application_schedule_mr") or val.get("organic_manure_recommendation")
                if sched:
                    notes.append(f"खत व्यवस्थापन: {sched}")
                continue

            for sk in ("guidance_mr", "guidance_en", "summary_mr", "summary_en", "message"):
                if val.get(sk) and not str(val[sk]).startswith("agent="):
                    notes.append(f"{key}: {val[sk]}")
                    break
        if len(notes) >= max_notes:
            break
    return notes[:max_notes]


def _resolved_disease_names(agent_outputs: dict[str, Any] | None) -> list[str]:
    """Marathi + English disease names when the agent resolved a specific KB disease.

    Used as a decisive injection gate: if the neural answer lacks every resolved
    name, the advisory notes must be appended (fixes nondeterministic neural
    text dropping the disease name across knowledge_coverage tests).
    """
    d = (agent_outputs or {}).get("disease") or {}
    if not isinstance(d, dict):
        return []
    if d.get("disease_id") in (None, "needs_photo", "healthy"):
        return []
    names: list[str] = []
    for k in ("disease_identified_mr", "disease_identified_en"):
        v = (d.get(k) or "").strip()
        if v and v.lower() not in ("unknown", "crop disease"):
            names.append(v)
    return names


def _needs_disease_inject(answer: str, agent_notes: list[str], agent_outputs: dict[str, Any] | None) -> bool:
    """True when the answer must be augmented with agent advisory notes."""
    if not agent_notes:
        return False
    d_out = (agent_outputs or {}).get("disease")
    if not d_out or not isinstance(d_out, dict) or d_out.get("disease_id") in (None, "needs_photo", "healthy"):
        return False
    if len(answer) < 100:
        return True
    answer_lower = answer.lower()
    required = _resolved_disease_names(agent_outputs)
    if required:
        # Decisive: a resolved disease must be named, not merely hinted at.
        if not any(nm.lower() in answer_lower for nm in required):
            return any("रोग" in n or "disease" in n.lower() for n in agent_notes)
        return False
    # No resolved disease: fall back to keyword heuristic
    specific_keywords = ("भुरी", "powdery", "विषाणू", "leaf curl", "बोकड्या", "तेल्या", "bacterial", "powdery mildew", "blight", "बोंड", "bollworm", "अळी")
    has_specific = any(kw in answer_lower for kw in specific_keywords)
    has_note_content = any(
        n.split(":")[-1].strip()[:10].lower() in answer_lower for n in agent_notes if ":" in n
    ) or any(n.lower()[:12] in answer_lower for n in agent_notes)
    if has_specific or has_note_content:
        return False
    return any("रोग" in n or "disease" in n.lower() for n in agent_notes)


def _is_registry_version(version: str | None) -> bool:
    """True when version should resolve via factory registry (kv-agri-18m)."""
    if not version:
        return True
    v = version.strip().lower()
    if v in {
        "auto",
        "production",
        "latest",
        "v3",
        "v3-18m",
        "v3-18m-pro",
        "18m",
        "kv-agri-18m",
    }:
        return True
    if v.startswith("kv-agri-18m"):
        return True
    # pure semver like 3.0.0
    parts = v[1:] if v.startswith("v") and v[1:2].isdigit() else v
    if parts.replace(".", "").isdigit() and parts.count(".") >= 1:
        return True
    return False


def _run_production_18m(
    query: str,
    *,
    language: str,
    max_new_tokens: int,
    version: str | None,
    rag_context: str | None = None,
) -> dict[str, Any]:
    """Serve the factory-built MiniLMPro via registry production pointer."""
    from core.inference.standalone_generator import get_shared_generator
    from factory.registry import resolve_checkpoint

    stage = getattr(settings, "MINI_MODEL_STAGE", None) or "sft"
    resolved = resolve_checkpoint(version=version or "production", stage=stage)
    ckpt = resolved.get("checkpoint")
    # Phase A2: reuse the warm process-wide model (was re-loaded from disk per request)
    gen = get_shared_generator(ckpt if ckpt else None)
    # Phase A: weather→live API, brand→router, agri→neural only
    from core.inference.product_router import apply_product_route

    result = apply_product_route(gen, query, max_tokens=max_new_tokens, language=language,
                                 rag_context=rag_context, force_override=True if rag_context else None)
    answer = ""
    if isinstance(result, dict):
        answer = (
            result.get("answer")
            or result.get("formatted_response")
            or result.get("text")
            or result.get("response")
            or ""
        )
    elif isinstance(result, str):
        answer = result
    return {
        "ok": bool(answer and str(answer).strip()) or bool(result),
        "answer": (answer or "").strip(),
        "engine": "standalone_minilm_pro",
        "model_variant": resolved.get("model_variant") or "kv-agri-18m@3.0.0",
        "version": resolved.get("version"),
        "checkpoint": resolved.get("checkpoint_repo_relative") or resolved.get("checkpoint"),
        "used_fallback": False,
        "mode": (result or {}).get("mode") if isinstance(result, dict) else None,
        "intent": (result or {}).get("intent") if isinstance(result, dict) else None,
        "neural_used": (result or {}).get("neural_used") if isinstance(result, dict) else None,
        "product_route": (result or {}).get("product_route") if isinstance(result, dict) else None,
        "generation": result if isinstance(result, dict) else {"text": answer},
        "registry": True,
    }


def run_mini_chat(
    query: str,
    *,
    language: str = "en",
    crop: str | None = None,
    location: str = "Pune",
    mode: str | None = None,
    enable_web: bool | None = None,
    enable_agents: bool = True,
    use_platform_rag: bool = True,
    agent_outputs: dict[str, Any] | None = None,
    max_new_tokens: int | None = None,
    seed: int = 42,
    version: str | None = None,
    rag_context: str | None = None,
) -> dict[str, Any]:
    """Call production 18M Pro (registry) or legacy Mini inference pipeline."""
    mode = mode or settings.MINI_DEFAULT_MODE or "instruct"
    ver = version if (version and version != "auto") else (settings.MINI_MODEL_VERSION or "production")
    max_tokens = int(max_new_tokens or settings.MINI_MAX_NEW_TOKENS or 256)
    if max_tokens < 200:
        max_tokens = 256

    enable_web = settings.ENABLE_WEB_RAG if enable_web is None else enable_web
    agent_notes = agent_outputs_to_notes(agent_outputs)
    if language in ("en", "hi"):
        from products.farmer.llm.generator import MarathiResponseSynthesizer
        agent_notes = [line[2:] for line in MarathiResponseSynthesizer()._synthesize_localized(agent_outputs or {}, language).splitlines() if line.startswith("- ")]
    if rag_context and rag_context.strip():
        rag_snippets = [line.strip() for line in rag_context.strip().split("\n") if line.strip() and not line.startswith("#")]
        if rag_snippets:
            from core.inference.language_policy import language_matches
            agent_notes = [line for line in rag_snippets[:3] if language_matches(line, language)] + agent_notes

    # MWF Phase 1: default path is factory registry kv-agri-18m SFT
    if _is_registry_version(ver):
        try:
            prod = _run_production_18m(
                query,
                language=language,
                max_new_tokens=max_tokens,
                version=ver,
                rag_context=rag_context,
            )
            answer = prod.get("answer") or ""
            # Guard: check for degenerate / identity hallucination on non-identity agronomic questions
            is_id_q = any(k in query.lower() for k in ("who are you", "who made", "founder", "creator", "dipak", "harane", "diptech", "कोणी बनवले", "संस्थापक", "नाव काय"))
            if not is_id_q and answer:
                if any(bad in answer for bad in ("Founder & CEO", "Dipak Harane", "DipTech AI", "संस्थापक: दीपक", "संस्थापक : दीपक", "Company:", "Crompany:", "Mompany:", "Dipany:")) or "<|assi" in answer:
                    raise ValueError("Degenerate neural output detected, falling back to grounded synthesizer")

            # Ensure disease/crop knowledge is not lost: a resolved disease must
            # be named in the answer (decisive gate), else append agent notes.
            needs_inject = _needs_disease_inject(answer, agent_notes, agent_outputs)
            if needs_inject:
                note_title = (
                    "🔬 **कृषि उपकरणों से प्राप्त सलाह:**" if language in ("hi", "hindi") else
                    "🔬 **तज्ञ कृषी शिफारशी (Expert Agent Advisory):**"
                    if language in ("mr", "marathi", "hi", "hindi")
                    else "🔬 **Expert Agent Advisory:**"
                )
                injected = "\n".join(f"• {n}" for n in agent_notes[:4])
                # Append, don't replace, if answer already has content but missing disease
                if len(answer) >= 100 and not any(n[:20] in answer for n in agent_notes):
                    answer = f"{answer}\n\n{note_title}\n{injected}"
                else:
                    answer = (
                        f"### **{crop or ''} { {'en': 'Guidance', 'hi': 'मार्गदर्शन'}.get(language, 'सल्ला')} ({location})**\n\n{note_title}\n"
                        + injected
                    )
            # Safety: strip antibiotic hallucinations for non-bacterial diseases
            answer, abx_sanitized = _sanitize_antibiotic(answer, agent_outputs, language=language)
            return {
                "ok": bool(prod.get("ok") or answer),
                "query": query,
                "language": language,
                "mode": mode,
                "answer": answer,
                "synthesized_answer": answer,
                "engine": prod.get("engine") or "standalone_minilm_pro",
                "model_variant": prod.get("model_variant") or "kv-agri-18m@3.0.0",
                "used_fallback": bool(prod.get("used_fallback")),
                "citations": [],
                "n_sources": 0,
                "query_plan": {},
                "validation": {},
                "retrieval": {},
                "generation": prod.get("generation") or {},
                "checkpoint": prod.get("checkpoint"),
                "mini_report": {
                    "sprint": "MWF-P1",
                    "feature_phase": "registry-production-18m",
                    "version": prod.get("version"),
                },
                "use_mini_llm": True,
                "neural_used": prod.get("neural_used") is True,
                "agent_notes": agent_notes,
            }
        except Exception as exc:
            # Fall through to legacy pipeline with error note
            legacy_error = str(exc)
    else:
        legacy_error = None

    from core.inference.pipeline import run_infer

    report = run_infer(
        query=query,
        dry_run=False,
        mode=mode,
        crop=crop,
        location=location,
        version=ver if not _is_registry_version(ver) else "v0.4-agri-qa",
        enable_web=bool(enable_web),
        enable_tools=False,
        enable_agents=enable_agents,
        use_platform_rag=use_platform_rag,
        max_new_tokens=max_tokens,
        seed=seed,
        top_k=settings.RAG_TOP_K,
    )

    answer = report.get("answer") or ""
    needs_inject = _needs_disease_inject(answer, agent_notes, agent_outputs)
    if needs_inject:
        note_title = (
            "🔬 **कृषि उपकरणों से प्राप्त सलाह:**" if language in ("hi", "hindi") else
            "🔬 **तज्ञ कृषी शिफारशी (Expert Agent Advisory):**"
            if language in ("mr", "marathi", "hi", "hindi")
            else "🔬 **Expert Agent Advisory:**"
        )
        injected = "\n".join(f"• {n}" for n in agent_notes[:4])
        if len(answer) >= 100 and not any(n[:20] in answer for n in agent_notes):
            answer = f"{answer}\n\n{note_title}\n{injected}"
        else:
            answer = (
                f"### **{crop or ''} { {'en': 'Guidance', 'hi': 'मार्गदर्शन'}.get(language, 'सल्ला')} ({location})**\n\n{note_title}\n"
                + injected
            )
    # Safety: strip antibiotic hallucinations for non-bacterial diseases
    answer, _abx_sanitized = _sanitize_antibiotic(answer, agent_outputs, language=language)

    return {
        "ok": bool(report.get("ok")),
        "query": query,
        "language": language,
        "mode": mode,
        "answer": answer,
        "synthesized_answer": answer,
        "engine": "local_krushiverse_llm" if settings.USE_MINI_LLM else (report.get("engine") or "mini"),
        "model_variant": report.get("model_variant") or "legacy-mini",
        "used_fallback": report.get("used_fallback"),
        "citations": report.get("citations") or [],
        "n_sources": report.get("n_sources") or 0,
        "query_plan": report.get("query_plan") or {},
        "validation": report.get("validation") or {},
        "retrieval": report.get("retrieval") or {},
        "generation": report.get("generation") or {},
        "mini_report": {
            "sprint": report.get("sprint"),
            "feature_phase": report.get("feature_phase"),
            "raw_mini": report.get("raw_mini"),
            "context_preview": report.get("context_preview"),
            "registry_error": legacy_error,
        },
        "use_mini_llm": True,
        "agent_notes": agent_notes,
    }


def synthesize_with_mini(
    query: str,
    *,
    plan_summary: str,
    agent_outputs: dict[str, Any],
    language: str = "en",
    crop: str | None = None,
    location: str = "Pune",
    enable_web: bool | None = None,
    citations: list | None = None,
    rag_context: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Mini as planner synthesizer brain; agents remain tool specialists upstream."""
    chat = run_mini_chat(
        query,
        language=language,
        crop=crop,
        location=location,
        mode=settings.MINI_DEFAULT_MODE,
        enable_web=enable_web,
        enable_agents=True,
        use_platform_rag=True,
        agent_outputs=agent_outputs,
        rag_context=rag_context,
    )
    # Prefer Mini grounded answer; if it failed hard, fall back to empty to let caller use classic
    answer = chat.get("answer") or ""
    meta = {
        "synthesizer": "mini_llm",
        "use_mini_llm": True,
        "neural_used": chat.get("neural_used") is True,
        "plan_summary": plan_summary,
        "mini": chat,
        "upstream_citations": citations or [],
        "rag_context_provided": bool(rag_context),
    }
    return answer, meta
