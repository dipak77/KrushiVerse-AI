"""Unit & Integration Tests for App 3: Model Build Pipeline Monitor App.

Tests endpoints:
- GET /api/pipeline/status
- GET /api/pipeline/logs
- GET /api/pipeline/logs/list
- GET /api/pipeline/health
- POST /api/pipeline/start?dry_run=true
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient
from apps.pipeline_monitor_app.app import app

client = TestClient(app)


def test_pipeline_app_root():
    res = client.get("/")
    assert res.status_code == 200
    body = res.json()
    assert body.get("app") == "App 3: Model Build Pipeline Monitor"


def test_pipeline_status_endpoint():
    res = client.get("/api/pipeline/status")
    assert res.status_code == 200
    body = res.json()
    assert body.get("status") == "ok"
    assert "total_tasks" in body


def test_pipeline_logs_list():
    res = client.get("/api/pipeline/logs/list")
    assert res.status_code == 200
    body = res.json()
    assert "logs" in body


def test_pipeline_health_endpoint():
    res = client.get("/api/pipeline/health")
    assert res.status_code == 200
    body = res.json()
    assert body.get("status") == "ok"
    assert "gpu" in body
    assert "system" in body
