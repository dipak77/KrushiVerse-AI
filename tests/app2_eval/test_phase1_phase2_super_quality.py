"""Pure, isolated, high-craft unit tests for Phase 1 & Phase 2 upgrades.

Verifies:
1. Persistent User Memory (`WorkingMemoryStore`): zero fabricated defaults, Devanagari/hectare parsing, vision link.
2. Deterministic Tools (`agri_tools`): live/curated market feed resolution + farmer acreage dose scaling.
3. Vectorized Decoding (`MiniLMPro` / `_sample_next_token`): exact bit-for-bit parity with legacy loops.
4. Grounded RAG (`build_grounded_context`): profile-isolated LRU cache, confidence gating & gap capture.
5. 4-Agent Coordinator (`run_multi_agent_chat`): profile injection after [1] evidence & chained follow-ups.
6. Production Parity (`product_router`, `products.farmer.main`, `serve.infer.app`): dynamic 3.3.0 variant + RAG wiring.
7. KB Metadata & Coverage (`dataset_loader`): zero 'unknown' languages and enriched Soil/Irrigation/Seed counts.
8. Weekly Flywheel Privacy/Holdout Guards (`weekly_flywheel`): consent_training & leak filtering.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock

import pytest
import torch
from fastapi.testclient import TestClient


def test_working_memory_zero_fabricated_defaults_and_extraction(tmp_path: Path):
    from products.farmer.llm.memory_store import WorkingMemoryStore

    p = tmp_path / "sessions.json"
    store = WorkingMemoryStore(persist_path=p)
    mem = store.get_or_create_session("fresh_farmer")
    assert mem.location is None
    assert mem.acres is None
    assert mem.primary_crops == []
    assert store.build_memory_context_prompt("fresh_farmer") == ""

    # Devanagari hectare + city + crop extraction + atomic disk reload
    store.update_session(
        "fresh_farmer",
        query="लासलगाव येथे २ हेक्टर कांदा पिकासाठी करपा उपाय सांगा",
        response_summary="मॅन्कोझेब 2.5 ग्रॅम/लिटर फवारा",
    )
    store.update_vision_diagnosis("fresh_farmer", "Onion Purple Blotch (conf=91.2%)")

    reloaded = WorkingMemoryStore(persist_path=p)
    m2 = reloaded.get_or_create_session("fresh_farmer")
    assert m2.location == "लासलगाव"
    assert m2.acres == pytest.approx(4.94, abs=0.02)
    assert "Onion" in m2.primary_crops
    prompt = reloaded.build_memory_context_prompt("fresh_farmer")
    assert "लासलगाव" in prompt and "4.94" in prompt and "Onion Purple Blotch" in prompt


def test_agri_tools_live_market_and_acreage_scaling(monkeypatch):
    from core.inference import agri_tools

    fake_rows = [{
        "crop": "Onion",
        "crop_mr": "कांदा",
        "mandi": "Lasalgaon",
        "district": "Nashik",
        "min_price_rs_quintal": 1800,
        "modal_price_rs_quintal": 2450,
        "max_price_rs_quintal": 2900,
        "date": "2026-12-17",
        "acquisition_mode": "live_api",
    }]
    import products.farmer.live_feeds.market_feed as mf_mod
    monkeypatch.setattr(mf_mod.market_feed, "get_market_prices", lambda crop=None, district=None: fake_rows)

    res = agri_tools.fetch_live_market_tool("आज लासलगाव कांदा बाजारभाव काय आहे?")
    assert res is not None
    assert res["acquisition_mode"] == "live_api"
    assert "2450" in res["evidence_text"]
    assert "Lasalgaon" in res["evidence_text"]

    # Acreage scaling triggers only when query omits acreage and user has stored acres
    hint = agri_tools.scale_acreage_hint("बाजरी पिकाला प्रति एकर DAP किती किलो द्यावे?", 3.5)
    assert hint is not None and "3.5" in hint
    assert agri_tools.scale_acreage_hint("2 एकर बाजरी DAP किती किलो?", 3.5) is None


def test_vectorized_sample_next_token_parity_with_legacy():
    from core.models.v3_18M_pro import _prepare_copy_and_penalty_state, _sample_next_token, MiniLMPro

    torch.manual_seed(7)
    vocab = 128
    logits = torch.randn(1, vocab)
    gen_ids = torch.tensor([[2, 14, 21, 5, 30, 31]], dtype=torch.long)
    comp_tail = torch.tensor([[4, 9, 5, 30, 31]], dtype=torch.long)

    copy_ids = {30, 31, 32, 44}
    top1_ids = {32, 44}
    ev_seq = [30, 31, 32, 45, 46]
    pen_ids = {12, 15, 99}

    state = _prepare_copy_and_penalty_state(
        vocab_size=vocab,
        device=logits.device,
        dtype=logits.dtype,
        copy_bias_ids=copy_ids,
        top1_anchor_ids=top1_ids,
        evidence_seq=ev_seq,
        penalty_ids=pen_ids,
        penalty_weight=12.0,
    )

    torch.manual_seed(99)
    tok_legacy = _sample_next_token(
        logits, gen_ids, temperature=1e-4, top_k=10, top_p=None, repetition_penalty=1.15,
        copy_bias_ids=copy_ids, copy_bias=2.5, completion_tail=comp_tail,
        evidence_seq=ev_seq, top1_anchor_ids=top1_ids, penalty_ids=pen_ids, penalty_weight=12.0,
        decode_state=None,
    )
    torch.manual_seed(99)
    tok_fast = _sample_next_token(
        logits, gen_ids, temperature=1e-4, top_k=10, top_p=None, repetition_penalty=1.15,
        copy_bias_ids=copy_ids, copy_bias=2.5, completion_tail=comp_tail,
        evidence_seq=ev_seq, top1_anchor_ids=top1_ids, penalty_ids=pen_ids, penalty_weight=12.0,
        decode_state=state,
    )
    assert int(tok_fast.item()) == int(tok_legacy.item()) == 32

    # Tiny model forward + KV-cache generate runs cleanly end-to-end on CPU
    tiny = MiniLMPro(vocab_size=128, n_embd=32, n_layer=2, n_head=4, n_kv_head=2, head_dim=8, n_hidden=64, block_size=64)
    tiny.eval()
    out = tiny.generate(
        torch.tensor([[2, 14, 15, 5]], dtype=torch.long),
        max_new_tokens=6, temperature=0.1, use_cache=True,
        copy_bias_ids=[20, 21], copy_bias=2.0, penalty_ids=[25, 26], evidence_seq=[20, 21, 22],
    )
    assert out.shape[1] >= 5 and out.shape[1] <= 10


def test_grounded_rag_profile_cache_isolation_and_confidence_gap(tmp_path: Path, monkeypatch):
    from core.inference import grounded_rag as gr
    import products.farmer.knowledge.hybrid_search as hs_mod

    gr._RAG_CONTEXT_CACHE.clear()
    gap_file = tmp_path / "gaps.jsonl"
    monkeypatch.setattr(gr, "_USER_GAP_LOG", gap_file)

    # Low-confidence gibberish query triggers confidence-gated gap log even if dense hits exist
    low_hits = [{"rrf_score": 0.01, "doc": {"id": "d1", "title": "Unrelated", "content": "General crop husbandry calendar note for unrelated district."}}]
    monkeypatch.setattr(hs_mod.hybrid_retriever, "hybrid_search", lambda q, top_k=4: low_hits)
    monkeypatch.setattr(gr, "_select_top_sentences_with_metrics", lambda *a, **k: ([], {"top_sim": 0.12, "top_ce": -0.4, "top_overlap": 0.0, "low_confidence": True}))

    res_low = gr.build_grounded_context("obscure hydroponic saffron aeroponic ppm", log_gaps=True)
    assert res_low["low_confidence"] is True
    assert gap_file.exists() and "low_confidence" in gap_file.read_text(encoding="utf-8") or "no_relevant_evidence" in gap_file.read_text(encoding="utf-8")

    # Separate session profiles use separate cache keys cleanly
    monkeypatch.setattr(gr, "_select_top_sentences_with_metrics", lambda *a, **k: (["Cotton IPM: Neem 5% 50 ml/10 L water."], {"top_sim": 0.88, "top_ce": 0.72, "top_overlap": 0.65, "low_confidence": False}))
    r_pune = gr.build_grounded_context("cotton bollworm spray", session_profile={"location": "Pune", "acres": 2.0, "crops": ["Cotton"]})
    r_nashik = gr.build_grounded_context("cotton bollworm spray", session_profile={"location": "Nashik", "acres": 5.0, "crops": ["Cotton"]})
    r_pune_2 = gr.build_grounded_context("cotton bollworm spray", session_profile={"location": "Pune", "acres": 2.0, "crops": ["Cotton"]})
    assert r_pune["cache_hit"] is False
    assert r_nashik["cache_hit"] is False
    assert r_pune_2["cache_hit"] is True


def test_multi_agent_injects_memory_after_evidence_and_chains_followups(tmp_path: Path, monkeypatch):
    from core.inference.multi_agent import run_multi_agent_chat
    from products.farmer.llm.memory_store import WorkingMemoryStore

    mem = WorkingMemoryStore(persist_path=tmp_path / "mem.json")
    monkeypatch.setattr("core.inference.multi_agent.user_memory_store", mem)
    monkeypatch.setattr(
        "core.inference.multi_agent.build_grounded_context",
        lambda q, **k: {
            "context_text": "[1] कांदा साठवणूक तापमान 25-30°C व 65-70% आर्द्रता ठेवावी.",
            "citations": [{"id": "c1", "title": "Onion Storage", "rrf_score": 0.9}],
            "tools_used": [],
            "has_evidence": True,
            "low_confidence": False,
            "confidence": 0.91,
            "cache_hit": False,
        },
    )

    seen_calls = []

    class _StubGen:
        ckpt_loaded = "checkpoint_sft_final.pt"
        device = "cpu"

        def generate_chat_response(self, q, **kw):
            seen_calls.append({"query": q, **kw})
            return {
                "answer": f"25-30°C storage note for {q}",
                "think": "Check evidence [1]",
                "mode": "neural_agri",
                "gen_tokens": 18,
                "neural_used": True,
                "checkpoint_loaded": "checkpoint_sft_final.pt",
                "device": "cpu",
            }

    stub = _StubGen()
    r1 = run_multi_agent_chat(stub, "नाशिक मध्ये 3 एकर कांदा साठवणूक तापमान किती ठेवावे?", session_id="s_chain", engine_mode="rag_neural")
    assert len(r1["agent_trace"]) == 4
    ctx_sent = seen_calls[-1]["rag_context"]
    # Evidence [1] stays on line 0 so _score_rag_faithfulness validates against primary fact, while User Farm Profile appends after
    assert ctx_sent.splitlines()[0].startswith("[1]")
    assert "User Farm Profile" in ctx_sent

    # Chained follow-up 1 & 2 preserve original topic query cleanly
    r2 = run_multi_agent_chat(stub, "refine above in english", session_id="s_chain", engine_mode="rag_neural")
    assert r2["effective_query"] == "नाशिक मध्ये 3 एकर कांदा साठवणूक तापमान किती ठेवावे?"
    r3 = run_multi_agent_chat(stub, "explain above in marathi", session_id="s_chain", engine_mode="rag_neural")
    assert r3["effective_query"] == "नाशिक मध्ये 3 एकर कांदा साठवणूक तापमान किती ठेवावे?"


def test_production_endpoints_and_registry_parity(monkeypatch):
    import importlib
    from core.inference import product_router, standalone_generator
    import products.farmer.main as farmer_main
    infer_app = importlib.import_module("serve.infer.app")

    assert standalone_generator.resolve_active_model_variant().startswith("kv-agri-18m@3.")

    seen = []

    class _StubGen:
        model_ready = True
        ckpt_loaded = "checkpoint_sft_final.pt"

        def generate_chat_response(self, q, **kw):
            seen.append({"query": q, **kw})
            return {
                "answer": f"Grounded: {q}",
                "think": "",
                "mode": "neural_agri",
                "neural_used": True,
                "response_language": kw.get("language", "mr"),
                "gen_tokens": 10,
                "latency_ms": 5,
            }

    stub = _StubGen()
    monkeypatch.setattr(standalone_generator, "get_shared_generator", lambda *a, **k: stub)
    out = farmer_main.v3_chat_endpoint(farmer_main.V3ChatRequest(query="कापूस बोंड अळी नियंत्रण उपाय", language="mr", location="Pune"))
    assert out["ok"] is True
    assert out["citations"]  # Grounded RAG ran inside apply_product_route!
    assert seen[-1].get("rag_context")

    # serve/infer/app parity without importing factory
    monkeypatch.setattr(infer_app, "get_generator", lambda: stub)
    infer_app._infer_cache = infer_app.TTLCache(maxsize=10, ttl=60)
    client = TestClient(infer_app.app)
    resp = client.post(
        "/infer",
        headers={"X-Internal-Key": infer_app.INTERNAL_KEY},
        json={"query": "cotton irrigation drip", "force_neural": True, "language": "en"},
    )
    assert resp.status_code == 200
    assert seen[-1].get("rag_context")


def test_kb_metadata_no_unknown_languages_and_enriched_counts():
    from products.farmer.knowledge.dataset_loader import KnowledgeBaseLoader

    docs = KnowledgeBaseLoader().get_all_documents()
    assert len(docs) >= 1060
    unknown = [d for d in docs if not d.get("language") or d.get("language") == "unknown"]
    assert unknown == [], f"Found untagged KB docs: {unknown[:3]}"
    cats = {}
    for d in docs:
        cats[d["category"]] = cats.get(d["category"], 0) + 1
    assert cats.get("Soil", 0) >= 11
    assert cats.get("Irrigation", 0) >= 14
    assert cats.get("Seed Variety", 0) >= 18


def test_weekly_flywheel_consent_and_eval_portal_deduped_routes(tmp_path: Path, monkeypatch):
    os.environ["KV_SKIP_WARMUP"] = "1"
    import factory.eval.app as eval_app
    import factory.learning.feedback as fb_mod
    import factory.learning.weekly_flywheel as wf_mod

    # Ensure duplicate routes were cleaned from factory/eval/app.py
    paths = [getattr(r, "path", "") for r in eval_app.app.routes]
    assert paths.count("/api/eval/evaluate-bulk") == 1
    assert paths.count("/api/eval/feedback") == 1
    assert paths.count("/api/eval/flywheel-status") == 1

    # Ensure consent_training=False is strictly rejected by weekly_flywheel._collect_harvest
    tmp_sub = Path("data/lake/_pytest_flywheel_tmp").resolve()
    tmp_sub.mkdir(parents=True, exist_ok=True)
    try:
        fb_path = tmp_sub / "feedback.jsonl"
        rows = [
            {"id": "no1", "query": "unique non heldout question alpha", "answer": "safe response with 5 ml/L neem spray", "rating": 5, "consent_training": False, "source": "api", "used_in_delta": False},
            {"id": "yes1", "query": "unique non heldout question beta", "answer": "कापसासाठी 5% निंबोळी अर्क 50 मिली प्रति 10 लिटर पाण्यात फवारा.", "rating": 5, "consent_training": True, "source": "qa_portal_chat", "used_in_delta": False},
        ]
        fb_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        monkeypatch.setattr(fb_mod, "FEEDBACK_PATH", fb_path)
        monkeypatch.setattr(wf_mod, "USER_GAP_LOG", tmp_sub / "gaps.jsonl")
        harvest = wf_mod._collect_harvest()
        assert "yes1" in harvest["fb_admitted_ids"]
        assert "no1" not in harvest["fb_admitted_ids"]
        assert harvest["fb_rejected"] >= 1
    finally:
        import shutil
        shutil.rmtree(tmp_sub, ignore_errors=True)
