"""Pure, isolated unit & contract tests for Phase 3 & Phase 4 frontier capabilities.

Covers:
1. LoRA adapters (`lora_adapters.py`): step-0 identity, trainable isolation, weight merge & invariant `arch_hash`.
2. Frontier Sparse MoE (`v4_moe_pro.py`): forward, KV-cache, load balancing, and dense-to-MoE upcycling.
3. Reference-free ORPO (`orpo_trainer.py`): loss + gradient step + holdout/consent-filtered feedback collector.
4. Auto Gap Enricher (`gap_enricher.py`): holdout screening, grounded SFT record synthesis & idempotency.
5. Vision <-> Memory fusion, Smart Abstain clarification, Voice normalization & TTS formatting.
6. Live SSE Streaming (`POST /api/eval/chat/stream` & `POST /api/v3/chat/stream`).
7. Weekly Flywheel dry-run integration & PowerShell schedule script verification.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import torch
from fastapi.testclient import TestClient


def test_lora_zero_init_identity_and_exact_merge_arch_hash():
    from core.models.lora_adapters import (
        LoRAConfig,
        extract_lora_state_dict,
        inject_lora_adapters,
        merge_lora_and_unwrap,
    )
    from core.models.v3_18M_pro import MiniLMPro, _arch_fingerprint

    torch.manual_seed(11)
    model = MiniLMPro(vocab_size=128, n_embd=32, n_layer=2, n_head=4, n_kv_head=2, head_dim=8, n_hidden=64, block_size=32)
    model.eval()
    base_arch = _arch_fingerprint(model)
    x = torch.tensor([[2, 10, 15, 22, 5]], dtype=torch.long)
    with torch.no_grad():
        logits_before, _ = model(x)

    wrapped = inject_lora_adapters(model, LoRAConfig(rank=4, alpha=8.0, dropout=0.0))
    assert wrapped == 2 * (4 + 3)  # 2 layers * (4 attn + 3 FFN projections)
    with torch.no_grad():
        logits_init, _ = model(x)
    assert torch.allclose(logits_before, logits_init, atol=1e-5)

    # Train only LoRA params for 2 tiny steps
    lora_sd = extract_lora_state_dict(model)
    assert lora_sd and all("lora_" in k for k in lora_sd)
    trainable = [p for p in model.parameters() if p.requires_grad]
    assert len(trainable) == wrapped * 2
    opt = torch.optim.AdamW(trainable, lr=1e-2)
    model.train()
    for _ in range(2):
        opt.zero_grad()
        _, loss = model(x, targets=torch.tensor([[10, 15, 22, 5, 3]], dtype=torch.long))
        loss.backward()
        opt.step()

    model.eval()
    with torch.no_grad():
        logits_tuned, _ = model(x)

    merged = merge_lora_and_unwrap(model)
    assert merged == wrapped
    assert _arch_fingerprint(model) == base_arch
    with torch.no_grad():
        logits_merged, _ = model(x)
    assert torch.allclose(logits_tuned, logits_merged, atol=1e-4)


def test_sparse_moe_v4_forward_load_balance_and_upcycling():
    from core.models.v3_18M_pro import MiniLMPro
    from core.models.v4_moe_pro import MiniMoEPro, upcycle_dense_to_moe

    dense = MiniLMPro(vocab_size=128, n_embd=32, n_layer=2, n_head=4, n_kv_head=2, head_dim=8, n_hidden=64, block_size=32)
    moe = MiniMoEPro(vocab_size=128, n_embd=32, n_layer=2, n_head=4, n_kv_head=2, head_dim=8, n_hidden=48, num_experts=4, top_k=2, block_size=32)
    copied = upcycle_dense_to_moe(dense, moe)
    assert copied == 3  # tok_embeddings + 2 layers

    x = torch.tensor([[2, 12, 18, 25, 30]], dtype=torch.long)
    y = torch.tensor([[12, 18, 25, 30, 3]], dtype=torch.long)
    logits, loss = moe(x, targets=y)
    assert logits.shape == (1, 5, 128)
    assert torch.isfinite(loss) and float(moe.last_aux_loss.item()) > 0.0
    assert abs(sum(moe.layers[0].moe.last_expert_fractions) - 1.0) < 0.02

    # KV-cache incremental step
    l1, _, caches = moe(x[:, :3], use_cache=True, start_pos=0)
    l2, _, _ = moe(x[:, 3:4], kv_caches=caches, use_cache=True, start_pos=3)
    assert l1.shape == (1, 3, 128) and l2.shape == (1, 1, 128)


def test_orpo_loss_and_feedback_pair_collector(tmp_path: Path, monkeypatch):
    from factory.learning import feedback as fb_mod
    from factory.learning import orpo_trainer as ot

    # 1. ORPO gradient test
    torch.manual_seed(5)
    bw, bh, V = 1, 8, 64
    chosen_logits = torch.randn(bw, bh, V, requires_grad=True)
    rejected_logits = torch.randn(bw, bh, V, requires_grad=True)
    yw = torch.tensor([[-100, -100, -100, 10, 12, 14, 3, -100]])
    yl = torch.tensor([[-100, -100, -100, 20, 21, 22, 3, -100]])
    loss, metrics = ot.orpo_loss(chosen_logits, yw, rejected_logits, yl, beta=0.15)
    assert torch.isfinite(loss)
    loss.backward()
    assert chosen_logits.grad is not None and rejected_logits.grad is not None
    assert "pref_margin" in metrics

    # 2. Collector filtering (consent, holdout, rating)
    fb_path = tmp_path / "feedback.jsonl"
    rows = [
        {"id": "skip_consent", "query": "unique non heldout query A", "answer": "wrong dose 50 ml", "correction": "use 5 ml/L neem spray with PPE", "rating": 1, "consent_training": False},
        {"id": "skip_rating", "query": "unique non heldout query B", "answer": "old", "correction": "use 5 ml/L neem spray with PPE", "rating": 5, "consent_training": True},
        {"id": "skip_holdout", "query": "कापूस पिकावर बोंड अळीसाठी निंबोळी अर्क किती प्रमाणात फवारावा?", "answer": "wrong", "correction": "कापूस बोंड अळीसाठी 5% निंबोळी अर्क फवारा", "rating": 1, "consent_training": True},
        {"id": "admit_ok", "query": "द्राक्ष घड कुज नियंत्रणासाठी जैविक उपाय कोणता?", "answer": "युरिया टाका", "correction": "द्राक्ष घड कुज नियंत्रणासाठी ट्रायकोडर्मा 5 ग्रॅम/लिटर व निचरा ठेवा; फवारणीवेळी सुरक्षा साधने वापरा.", "rating": 1, "consent_training": True},
    ]
    fb_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    monkeypatch.setattr(fb_mod, "FEEDBACK_PATH", fb_path)
    pairs = ot.collect_preference_pairs_from_feedback()
    assert len(pairs) == 1
    assert pairs[0]["question"].startswith("द्राक्ष घड कुज")


def test_gap_enricher_screens_and_dedupes(tmp_path: Path, monkeypatch):
    from factory.learning import gap_enricher as ge

    gap_log = tmp_path / "gaps.jsonl"
    proc_path = tmp_path / "processed.json"
    out_delta = tmp_path / "delta.jsonl"

    rows = [
        {"qid": "leak1", "query": "कापूस पिकावर बोंड अळीसाठी निंबोळी अर्क किती प्रमाणात फवारावा?", "reason": "low"},
        {"qid": "ok1", "query": "हळद लागवडीसाठी बेणे प्रक्रिया कशी करावी?", "reason": "low_confidence_retrieval"},
    ]
    gap_log.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    monkeypatch.setattr(
        "core.inference.grounded_rag.build_grounded_context",
        lambda q, **k: {
            "has_evidence": True,
            "low_confidence": False,
            "context_text": "[1] हळद बेणे प्रक्रिया: ट्रायकोडर्मा 10 ग्रॅम + कार्बेन्डाझिम 2 ग्रॅम प्रति लिटर पाण्यात 15 मिनिटे बुडवून लागवड करावी.",
        },
    )

    rep1 = ge.run_gap_enrichment(gap_log_path=gap_log, processed_path=proc_path, output_delta_path=out_delta, dry_run=False)
    assert rep1["enriched_count"] == 1
    assert rep1["skipped_overlap"] == 1
    written = ge.load_enriched_gap_rows(out_delta)
    assert len(written) == 1 and written[0]["qid"] == "ok1"

    # Second run is completely idempotent (0 pending)
    rep2 = ge.run_gap_enrichment(gap_log_path=gap_log, processed_path=proc_path, output_delta_path=out_delta, dry_run=False)
    assert rep2["pending_found"] == 0 and rep2["enriched_count"] == 0


def test_vision_memory_fusion_smart_abstain_and_voice_bridge(tmp_path: Path, monkeypatch):
    os.environ["KV_SKIP_WARMUP"] = "1"
    from core.inference.multi_agent import run_multi_agent_chat
    from core.inference.voice_bridge import format_for_tts, prepare_voice_query, voice_capabilities
    from products.farmer.llm.memory_store import WorkingMemoryStore
    import products.farmer.main as farmer_main

    mem = WorkingMemoryStore(persist_path=tmp_path / "vision_mem.json")
    monkeypatch.setattr("products.farmer.llm.memory_store.user_memory_store", mem)
    monkeypatch.setattr("core.inference.multi_agent.user_memory_store", mem)
    monkeypatch.setattr(
        farmer_main.vision_classifier,
        "diagnose_image",
        lambda **k: {"disease": "Tomato Early Blight", "confidence": 0.91},
    )

    prod_client = TestClient(farmer_main.app)
    vis_resp = prod_client.post("/api/vision/diagnose", data={"crop_hint": "Tomato", "session_id": "vis_u1"})
    assert vis_resp.status_code == 200, vis_resp.text
    vis_out = vis_resp.json()
    assert vis_out["vision_memory_saved"] is True
    assert "Tomato Early Blight" in mem.get_or_create_session("vis_u1").last_vision_diagnosis

    # Multi-agent anchors vague leaf spray question using Vision diagnosis + Smart Abstain on low confidence
    seen_q = []
    monkeypatch.setattr(
        "core.inference.multi_agent.build_grounded_context",
        lambda q, **k: (
            seen_q.append(q)
            or {
                "context_text": "",
                "citations": [],
                "tools_used": [],
                "has_evidence": False,
                "low_confidence": True,
                "confidence": 0.12,
                "cache_hit": False,
            }
        ),
    )

    class _StubGen:
        ckpt_loaded = "checkpoint_sft_final.pt"
        device = "cpu"

        def generate_chat_response(self, q, **kw):
            return {"answer": "प्राथमिक फवारणी टीप", "think": "", "mode": "neural_agri", "gen_tokens": 5, "neural_used": True, "checkpoint_loaded": "checkpoint_sft_final.pt", "device": "cpu"}

    ma = run_multi_agent_chat(_StubGen(), "पानांवरील रोगावर फवारणी सांगा", session_id="vis_u1", engine_mode="rag_neural")
    assert "Tomato Early Blight" in seen_q[-1]
    assert ma["agent_trace"][-1]["abstained_or_clarified"] is True
    assert "KVK" in ma["answer"]

    # Voice bridge normalization & TTS sanitization
    vc = voice_capabilities()
    assert vc["webspeech_browser_ready"] is True
    vq = prepare_voice_query("कापूस बोंड अळी उपाय सांगा")
    assert vq["locale"] == "mr-IN"
    clean_tts = format_for_tts("### 🌿 **सल्ला**\nhttps://example.com\n• 5% निंबोळी अर्क फवारा")
    assert "https://" not in clean_tts and "**" not in clean_tts and "निंबोळी अर्क" in clean_tts


def test_sse_streaming_endpoints_eval_and_v3(monkeypatch):
    os.environ["KV_SKIP_WARMUP"] = "1"
    import factory.eval.app as eval_app
    import products.farmer.main as farmer_main
    from core.inference import standalone_generator

    class _StubGen:
        model_ready = True
        ckpt_loaded = "checkpoint_sft_final.pt"
        device = "cpu"

        def generate_chat_response(self, q, **kw):
            return {"answer": "Tomato spacing is 60x45 cm with drip irrigation.", "think": "Step 1", "mode": "neural_agri", "gen_tokens": 11, "neural_used": True, "response_language": "en", "checkpoint_loaded": "checkpoint_sft_final.pt", "device": "cpu"}

    stub = _StubGen()
    monkeypatch.setattr(eval_app, "get_neural_engine", lambda **k: stub)
    monkeypatch.setattr(standalone_generator, "get_shared_generator", lambda *a, **k: stub)
    monkeypatch.setattr(
        "core.inference.multi_agent.build_grounded_context",
        lambda q, **k: {"context_text": "[1] Tomato spacing 60x45 cm", "citations": [], "tools_used": [], "has_evidence": True, "low_confidence": False, "confidence": 0.9, "cache_hit": False},
    )

    eval_client = TestClient(eval_app.app)
    r1 = eval_client.post("/api/eval/chat/stream", json={"query": "tomato spacing?", "engine_mode": "rag_neural"})
    assert r1.status_code == 200
    assert "text/event-stream" in (r1.headers.get("content-type") or "")
    assert "event: meta" in r1.text and "event: token" in r1.text and "event: done" in r1.text

    prod_client = TestClient(farmer_main.app)
    r2 = prod_client.post("/api/v3/chat/stream", json={"query": "tomato spacing?", "language": "en"})
    assert r2.status_code == 200
    assert "text/event-stream" in (r2.headers.get("content-type") or "")
    assert "event: meta" in r2.text and "event: done" in r2.text


def test_weekly_flywheel_dry_run_includes_gap_enricher_and_orpo():
    from factory.learning.weekly_flywheel import run_weekly_flywheel

    rep = run_weekly_flywheel(execute=False)
    assert rep["status"] == "DRY_RUN_READY"
    assert "gap_enrichment" in rep
    assert "orpo_preference_pairs_ready" in rep
    assert Path("deploy/register_weekly_schedule.ps1").exists()
