"""Isolated review probes for commit 96d82584; no network or real-model loading.

Run: python docs/reviews/review_96d82584_probes.py
Uses a one-parameter CPU model solely to exercise the SFT loop's step accounting.
All mutable dataset/report/checkpoint paths are temporary or mocked.
"""
from __future__ import annotations

import json
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
results = {}

from core.models import corpus
from core.tokenizer import canonical
from factory.learning import delta, feedback, policy

results["canonical_path_now_resolves"] = corpus._resolve_sp_model() == canonical.CANONICAL_SP_MODEL
fake_docs = [("one-source", f"Document {i} describes cotton irrigation and moisture conditions for local farms.") for i in range(60)]
with patch.object(corpus, "_iter_agri_text_docs", return_value=fake_docs), patch.object(corpus, "SentencePieceDomainTokenizer", side_effect=RuntimeError("corrupt SP fixture")):
    data = corpus.prepare_pretrain_data(block_size=32, require_canonical_sp=True)
    results["strict_mode_corrupt_sp_falls_back"] = data["tokenizer_type"]

with tempfile.TemporaryDirectory(prefix="review-96d-", dir=ROOT / "docs/reviews") as td:
    temp = Path(td)
    results["missing_actual_tokenizer_is_accepted"] = canonical.assert_tokenizer_compatible("sha256:expected", actual_path=temp / "absent.model")

    state = temp / "policy"
    state.mkdir()
    (state / "gate_9_9_9.json").write_text(json.dumps({"ok": True, "version": "9.9.9"}))
    # No candidate identity, no timestamp, and no neural result even though a
    # positive quality threshold is configured. No model files are required.
    (state / "compare_to_production_latest.json").write_text(json.dumps({"ok": True, "candidate_bytes": 2_000_000, "checks": {}}))
    with patch.object(policy, "STATE_DIR", state), patch("factory.registry.get_version_entry", return_value={"status": "candidate"}):
        p = policy.evaluate_promote_policy("9.9.9", policy={"min_compare_probe_pass_rate": 1.0})
        results["identity_date_and_eval_missing_policy"] = {"ok": p["ok"], "reasons": p["reasons"]}

    fb_dir = temp / "feedback"
    fb_dir.mkdir()
    with ExitStack() as stack:
        for name, value in {"REPO_ROOT": temp, "FEEDBACK_DIR": fb_dir, "FEEDBACK_PATH": fb_dir / "feedback.jsonl", "ADMISSIONS_PATH": fb_dir / "admissions.jsonl"}.items():
            stack.enter_context(patch.object(feedback, name, value))
        first = feedback.append_feedback(query="Original feedback question")
        transform = feedback._transform_lines
        late_ids = []
        def interleaved_append(content, fn):
            late_ids.append(feedback.append_feedback(query="Concurrent feedback question")["id"])
            return transform(content, fn)
        # Deterministic interleaving: append occurs after the rewrite read and
        # before replace, while mark_used holds its sidecar lock.
        with patch.object(feedback, "_transform_lines", side_effect=interleaved_append):
            feedback.mark_used({first["id"]})
        surviving = {r["id"] for r in feedback.list_feedback()}
        results["concurrent_append_lost_during_mark_used"] = late_ids[0] not in surviving

    with ExitStack() as stack:
        for name, value in {"REPO_ROOT": temp, "DELTA_DIR": temp / "deltas", "NEEDS_REVIEW_PATH": temp / "needs.jsonl", "QUARANTINE_PATH": temp / "quarantine.jsonl"}.items():
            stack.enter_context(patch.object(delta, name, value))
        used = stack.enter_context(patch.object(delta, "mark_used", return_value=0))
        stack.enter_context(patch.object(feedback, "record_admissions", return_value=0))
        negative = {"id": "bad", "query": "How should cotton be irrigated?", "answer": "Incorrect answer fixture with sufficient length.", "rating": 1}
        with patch.object(delta, "list_feedback", return_value=[negative]):
            d = delta.build_sft_delta(min_rows=1)
            results["negative_only_admission"] = {"n_records": d["n_records"], "needs_review": d["needs_review_count"], "marked": used.called}
        corrections = [{"id": str(i), "query": f"Irrigation question for crop {i}?", "correction": "Check local soil moisture and crop stage first.", "reviewer": "reviewer-fixture", "evidence": "https://example.org/evidence", "consent_training": True} for i in range(2)]
        used.reset_mock()
        with patch.object(delta, "list_feedback", return_value=corrections):
            d = delta.build_sft_delta(min_rows=5, max_rows=1)
            results["failed_capped_delta_no_longer_consumes"] = {"ok": d["ok"], "n_records": d["n_records"], "marked": used.called}

    from products.farmer.llm.mini_bridge import _sanitize_antibiotic
    text = "Use Streptocycline for leaf curl virus."
    answer, sanitized = _sanitize_antibiotic(text, {"disease": {"disease_id": "leaf_curl", "disease_identified_en": "Leaf curl virus"}}, language="en")
    results["short_antibiotic_answer_restored"] = {"marked_sanitized": sanitized, "original_advice_retained": text in answer}

    import torch
    from factory import sft_18M_pro as sft
    class TinyDataset(torch.utils.data.Dataset):
        records = [{"question": "fixture", "answer": "fixture"}] * 8
        def __init__(self, *args, **kwargs):
            pass
        def __len__(self):
            return 8
        def __getitem__(self, idx):
            return torch.ones(4, dtype=torch.long), torch.ones(4, dtype=torch.long)
    class TinyModel(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.w = torch.nn.Parameter(torch.tensor(1.0))
        def forward(self, x, targets=None):
            return x, self.w.square()
    trainer = sft.SFTTrainer18MPro.__new__(sft.SFTTrainer18MPro)
    trainer.device = torch.device("cpu")
    trainer.model = TinyModel()
    trainer.arch_hash = "fixture"
    trainer.health_monitor = SimpleNamespace(update_state=lambda: {"gpu": {"vram_used_mb": 1}, "vram_budget_safe": True})
    trainer.risk_manager = SimpleNamespace(evaluate_vram_risk=lambda **kwargs: {"risk_level": "HIGH"})
    trainer.optimizer = torch.optim.SGD(trainer.model.parameters(), lr=0.01)
    trainer.scaler = torch.amp.GradScaler("cuda", enabled=False)
    with patch.object(sft, "SFTDataset", TinyDataset), patch.object(sft, "_resolve_sft_jsonl", return_value=temp / "fixture.jsonl"), patch("factory.manifest.write_checkpoint_manifest"), patch("factory.data_ops.checkpoint_gc.run_checkpoint_gc"):
        summary = trainer.run_sft_training(total_steps=4, batch_size=4, ckpt_dir=temp / "checkpoint")
        results["sft_pressure_step_accounting"] = {
            "status": summary["status"], "requested": summary["sft_steps"],
            "optimizer_steps": summary["optimizer_steps_completed"],
            "final_checkpoint_exists": Path(summary["sft_checkpoint_path"]).exists(),
        }

out = ROOT / "docs/reviews/review-96d82584-results.json"
out.write_text(json.dumps(results, indent=2), encoding="utf-8")
print(json.dumps(results, indent=2))
