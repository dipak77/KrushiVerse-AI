"""Unit & Integration Tests for App 2: QA Evaluation & Gap Analysis App.

Tests endpoints:
- GET /api/eval/summary
- GET /api/eval/latest
- GET /api/eval/sft
- GET /api/eval/gaps
- GET /api/eval/probes
- GET /api/eval/matrix
"""

from __future__ import annotations

import sys
import importlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient
from apps.qa_eval_app.app import app

client = TestClient(app)
eval_module = importlib.import_module("factory.eval.app")


def test_eval_app_root():
    res = client.get("/")
    assert res.status_code == 200
    # Dashboard HTML (internal factory/eval app — not a public URL)
    assert "text/html" in (res.headers.get("content-type") or "")
    assert "QA" in res.text or "eval" in res.text.lower()


def test_eval_summary_endpoint():
    res = client.get("/api/eval/summary")
    assert res.status_code == 200
    body = res.json()
    assert "evaluation" in body
    assert "gap_analysis" in body
    assert "version_matrix" in body


def test_eval_latest_endpoint():
    res = client.get("/api/eval/latest")
    assert res.status_code == 200
    body = res.json()
    assert body.get("status") in ("ok", "no_eval_found")


def test_eval_gaps_endpoint():
    res = client.get("/api/eval/gaps")
    assert res.status_code == 200
    body = res.json()
    assert "identified_gaps" in body


def test_benchmark_matrix_endpoint():
    res = client.get("/api/eval/matrix")
    assert res.status_code == 200
    body = res.json()
    assert "matrix" in body
    assert isinstance(body["matrix"], list)


class _FakeNeuralEngine:
    ckpt_loaded = "checkpoint_sft_final.pt"

    def __init__(self, *, neural_used: bool = True):
        self.neural_used = neural_used

    def generate_chat_response(self, query: str, **_: object):
        return {
            "answer": f"Grounded agricultural response for {query}",
            "latency_ms": 10,
            "checkpoint_loaded": self.ckpt_loaded,
            "neural_used": self.neural_used,
            "gen_tokens": 8,
        }


def test_raw_neural_honesty_requires_every_route_to_use_model(monkeypatch):
    monkeypatch.setattr(
        eval_module,
        "get_neural_engine",
        lambda **_: _FakeNeuralEngine(neural_used=True),
    )
    report = eval_module.evaluate_query_list(
        [{"id": "q1", "query": "cotton irrigation", "expected_intent": "general"}],
        engine_mode="raw_neural",
        persist=False,
    )
    assert report["summary"]["is_honest_model_eval"] is True
    assert report["summary"]["neural_routes"] == 1
    assert report["summary"]["neural_used_routes"] == 1


def test_raw_neural_honesty_rejects_postprocessed_route(monkeypatch):
    monkeypatch.setattr(
        eval_module,
        "get_neural_engine",
        lambda **_: _FakeNeuralEngine(neural_used=False),
    )
    report = eval_module.evaluate_query_list(
        [{"id": "q1", "query": "cotton irrigation", "expected_intent": "general"}],
        engine_mode="raw_neural",
        persist=False,
    )
    assert report["summary"]["is_honest_model_eval"] is False
