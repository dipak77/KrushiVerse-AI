"""Unit tests for Phase 3 Super Premium Factory Components.

Ensures that ParallelSearchAgent, GapEvaluator, TruthSynthesizer, and SuperWorker
function properly and generate valid data structures without mocking the core logic.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest

from app.agents.parallel_search_agent import ParallelSearchAgent
from factory.gap_evaluator import GapEvaluator
from factory.truth_synthesizer import TruthSynthesizer
from factory.super_worker import SuperWorker

@pytest.fixture
def temp_state_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


def test_parallel_search_agent():
    """Tests the parallel RAG agent logic against a live/stub query."""
    agent = ParallelSearchAgent()
    # Test a general agronomy query
    result = agent.execute_search_grounding("What is precision agriculture?")
    
    assert "query" in result
    assert "status" in result
    assert "grounding_context" in result
    assert "structured_prompt_prefix" in result
    
    # Verify the smart thinking logic is enforced in the prompt
    assert "<think>" in result["structured_prompt_prefix"]
    
    # If internet is available, it should fetch results
    if result["status"] == "success":
        assert result["results_count"] > 0
        assert "Source:" in result["grounding_context"]


def test_gap_evaluator(monkeypatch, temp_state_dir):
    """Tests that GapEvaluator correctly identifies gaps and writes the target plan."""
    # Override TARGET_PLAN_PATH to use our temp dir for testing
    import factory.gap_evaluator as ge
    monkeypatch.setattr(ge, "TARGET_PLAN_PATH", temp_state_dir / "next_target_plan.json")
    monkeypatch.setattr(ge, "STATE_DIR", temp_state_dir)
    
    evaluator = GapEvaluator()
    gaps = evaluator.run_evaluation()
    
    # Should identify at least 1 gap
    assert len(gaps) > 0
    assert all(isinstance(g, str) for g in gaps)
    
    # Generate the plan
    evaluator.generate_next_target_plan(gaps)
    
    plan_path = temp_state_dir / "next_target_plan.json"
    assert plan_path.exists()
    
    plan_data = json.loads(plan_path.read_text(encoding="utf-8"))
    assert "missing_categories" in plan_data
    assert plan_data["missing_categories"] == gaps
    assert "status" in plan_data
    assert plan_data["status"] == "pending_generation"


def test_truth_synthesizer():
    """Tests that the TruthSynthesizer parses gaps and enforces QA generation logic."""
    targets = ["test_tomato_blight", "test_wheat_rust"]
    synthesizer = TruthSynthesizer(target_categories=targets)
    
    # Verify snippet fetching
    snippets = synthesizer.fetch_truth_pdf_snippets("test_tomato_blight")
    assert len(snippets) > 0
    assert "context" in snippets[0]
    
    # Verify QA synthesis enforces <think> block
    qa_pair = synthesizer.synthesize_qa_pairs(snippets[0])
    assert "instruction" in qa_pair
    assert "response" in qa_pair
    assert "<think>" in qa_pair["response"]
    assert "source_citation" in qa_pair
    
    # Verify 8-gate filter interface works
    passed = synthesizer.run_8_gate_quality_check(qa_pair)
    assert isinstance(passed, bool)


def test_super_worker_initialization():
    """Tests that the SuperWorker orchestrator initializes with safety controls."""
    worker = SuperWorker(chunk_steps=1500, sleep_seconds=300)
    assert worker.chunk_steps == 1500
    assert worker.sleep_seconds == 300
    
    # VRAM Budget should be strictly initialized to 3600 for RTX 2050
    assert worker.health.target_vram_budget_mb == 3600
