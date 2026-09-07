"""Read-only review probes for the post-96d82584 working tree.

Uses temporary artifacts and tiny CPU fixtures; no production model loading.
Run: python docs/reviews/review_working_tree_probes.py
"""
import json
import runpy
import sys
import tempfile
import types
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import torch
from core.inference import standalone_generator as inference
from core.lake.autonomous_discovery import AutonomousAgriDiscoveryEngine
from core.tokenizer.canonical import tokenizer_digest
from factory.learning import policy
from factory.learning.eval_holdout import filter_eval_overlap, load_holdout
from factory.sft_18M_pro import SFTDataset
from factory.state import utc_now
from factory.workers import run_paths

results = {}
with tempfile.TemporaryDirectory(prefix="working-review-", dir=ROOT / "docs/reviews") as temp:
    t = Path(temp)
    # Exercise the real loader with tiny state dictionaries. A rejected
    # explicit candidate must not silently become a different checkpoint.
    class Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.w = torch.nn.Parameter(torch.tensor(1.0))

    sp = t / "tokenizer.model"
    sp.write_bytes(b"fixture tokenizer identity")
    candidate, fallback = t / "candidate.pt", t / "production.pt"
    torch.save({"model_state_dict": Model().state_dict(), "tokenizer_digest": "sha256:wrong"}, candidate)
    torch.save({"model_state_dict": Model().state_dict(), "tokenizer_digest": tokenizer_digest(sp)}, fallback)
    gen = inference.StandaloneModelGenerator.__new__(inference.StandaloneModelGenerator)
    gen.model, gen.device, gen.arch_hash, gen.sp_path = Model(), torch.device("cpu"), "fixture", sp
    with patch.object(inference, "SFT_CKPT_PATH", fallback), patch.object(inference, "PRETRAIN_CKPT_PATH", t / "absent.pt"):
        loaded = gen._load_checkpoint(candidate)
    results["rejected_candidate_loads_fallback"] = {"loaded": Path(loaded).name, "requested": candidate.name}

    # Recorded registry hash is trusted even if the registered bytes change.
    recorded = "sha256:" + "a" * 64
    report = {"ok": True, "candidate_version": "9.9.9", "candidate_sha256": recorded,
              "run_id": "unrelated-run", "created_at": utc_now(),
              "checks": {"neural": {"results": [{"ok": True}]}}}
    with patch("factory.registry.get_version_entry", return_value={"stages": {"sft": {"checkpoint": str(candidate), "checkpoint_sha256": recorded}}}):
        reasons = policy.require_bound_compare(report, version="9.9.9", min_probe_rate=1.0)
    results["recorded_digest_trusted_without_live_bytes"] = {"reasons": reasons, "actual_matches_recorded": tokenizer_digest(candidate) == recorded}

    # Same text, different publisher/source-object identity: one file remains.
    engine = AutonomousAgriDiscoveryEngine(data_dir=t / "lake")
    content = "Use the approved locally applicable cultivation guidance for cotton."
    for source in ("source-one", "source-two"):
        item = {"pest": "general", "title": source, "authority": source,
                "source_url": f"https://example.org/{source}", "provider_id": source,
                "acquisition_mode": "published_document", "issued_at": "2026-09-01", "valid_until": "2026-09-02"}
        engine._generate_okf_entry("cotton", item, content)
    files = list(engine.staging_dir.glob("*.md"))
    results["same_content_different_source_collides"] = {"files": len(files), "second_source_preserved": any("source-two" in p.read_text(encoding="utf-8") for p in files)}

    # Explicit release holdout accepted directly by SFTDataset; worker-only
    # screening is not a gate for the normal trainer/CLI entry point.
    eval_file = t / "eval.jsonl"
    row = {"question": "When should this fixture crop be irrigated?", "answer": "Use the fixture soil moisture measurement to determine irrigation timing."}
    eval_file.write_text(json.dumps(row) + "\n", encoding="utf-8")
    ds = SFTDataset(eval_file)
    broken_sp = types.ModuleType("sentencepiece")
    broken_sp.SentencePieceProcessor = Mock(side_effect=RuntimeError("unloadable tokenizer fixture"))
    with patch.dict(sys.modules, {"sentencepiece": broken_sp}):
        word_ds = SFTDataset(eval_file)
    hold = load_holdout(str(eval_file))
    results["sft_dataset_no_holdout_gate"] = {"accepted_rows": len(ds.records), "shared_filter_would_drop": len(filter_eval_overlap([row], holdout=hold)[1])}
    results["sft_dataset_still_falls_back"] = word_ds.tokenizer_source

    # Downstream resolver ignores the selected/best path, even when both exist.
    with patch.object(run_paths, "CHECKPOINTS_ROOT", t / "checkpoints"):
        final = run_paths.continuous_candidate_path("run-1")
        final.parent.mkdir(parents=True)
        final.write_bytes(b"last step")
        best = final.with_name("checkpoint_sft_best.pt")
        best.write_bytes(b"selected best")
        resolved, info = run_paths.resolve_run_candidate(None, "run-1")
        results["resolver_ignores_selected_best"] = {"resolved": resolved.name, "selected": best.name}

    # GradScaler may skip an update even with finite forward loss; simulate
    # its skipped-step behavior on CPU to exercise the loop counter contract.
    fixture = runpy.run_path(str(ROOT / "tests/module1_factory/test_sft_loop_accounting.py"))
    trainer = fixture["_trainer"]("LOW")
    class SkipScaler:
        def scale(self, loss): return loss
        def unscale_(self, optimizer): pass
        def step(self, optimizer): pass
        def update(self): pass
        def state_dict(self): return {}
    trainer.scaler = SkipScaler()
    before = trainer.model.w.item()
    with ExitStack() as stack:
        for ctx in fixture["_patched"](t):
            stack.enter_context(ctx)
        summary = trainer.run_sft_training(total_steps=2, batch_size=4, ckpt_dir=t / "skip-scaler")
    results["simulated_amp_skips_counted_as_updates"] = {"status": summary["status"], "reported_updates": summary["optimizer_steps_completed"], "parameter_changed": trainer.model.w.item() != before}

path = Path(__file__).with_name("review-working-tree-python-results.json")
path.write_text(json.dumps(results, indent=2), encoding="utf-8")
print(json.dumps(results, indent=2))
