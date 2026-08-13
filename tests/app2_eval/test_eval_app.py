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
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient
from apps.qa_eval_app.app import app

client = TestClient(app)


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
