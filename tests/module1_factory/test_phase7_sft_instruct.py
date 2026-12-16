"""Phase 7 Acceptance Tests — Fine-Tuning SFT 18M Pro, Instruct CoT Chat Service & Evaluator."""

import json
from pathlib import Path
import pytest

from factory.sft_18M_pro import SFTTrainer18MPro
from app.services.agri_chat_service import AgriChatService
from factory.eval_app.eval_sft_reasoning import SFTReasoningEvaluator

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_sft_trainer_execution(tmp_path):
    trainer = SFTTrainer18MPro(target_vram_mb=3600.0, allow_unaudited_legacy=True)
    summary = trainer.run_sft_training(total_steps=5, batch_size=2, ckpt_dir=tmp_path / "sft_ckpt")

    assert summary["status"] == "COMPLETED"
    assert summary["sft_steps"] == 5
    assert summary["final_sft_loss"] < 8.0
    assert summary["vram_budget_safe"] is True

    ckpt_path = Path(summary["sft_checkpoint_path"])
    assert ckpt_path.exists()


def test_agri_chat_service_returns_answer_without_private_cot():
    service = AgriChatService()
    res = service.generate_response("तीळ फुलोरा सिंचन व फुलगळ शिफारस")

    assert "<think>" not in res["formatted_response"]
    assert "</think>" not in res["formatted_response"]
    assert "<answer>" in res["formatted_response"]
    assert "</answer>" in res["formatted_response"]
    if res["citations"]:
        assert res["grounding_passed"] is True
    else:
        assert res["grounding_passed"] is False
        assert res["grounding_reason"] == "no_retrievable_documents"
    assert res["analysis_summary"].startswith("AI Krushi Mitra Phase A router")


def test_sft_evaluator_12_benchmarks():
    evaluator = SFTReasoningEvaluator()
    report = evaluator.evaluate_benchmarks()

    assert report["total_benchmarks"] == 12
    assert report["dose_accuracy_pct"] == 100.0
    assert 0.0 <= report["citation_rate_pct"] <= 100.0
    assert report["citation_integrity_pct"] == 100.0
    assert report["safety_compliance_pct"] == 100.0
    assert report["citation_coverage_pass"] is (
        report["citation_rate_pct"] >= report["citation_coverage_target_pct"]
    )
    assert report["overall_pass"] is report["citation_coverage_pass"]
