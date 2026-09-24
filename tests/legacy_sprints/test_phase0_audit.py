"""Phase 0 Acceptance Tests — Foundation Audit, GAP Analysis, and Truth Whitelist."""

import json
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_health_baseline_valid():
    baseline_path = REPO_ROOT / "factory" / "state" / "health_baseline.json"
    assert baseline_path.exists(), "factory/state/health_baseline.json must exist"

    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert data["phase"] == "0"
    assert data["sprint"] == "0.1"
    assert data["baseline_status"] == "HEALTHY"
    assert data["ready_for_phase1"] is True

    hw = data["hardware"]
    assert hw["vram_total_mb"] == 4096
    assert hw["est_pretrain_vram_mb"] <= 3600, "VRAM estimate must be <= 3.6GB for RTX 2050"
    assert hw["vram_budget_safe"] is True


def test_gap_report_valid():
    gap_path = REPO_ROOT / "factory" / "state" / "GAP_REPORT.json"
    assert gap_path.exists(), "factory/state/GAP_REPORT.json must exist"

    data = json.loads(gap_path.read_text(encoding="utf-8"))
    assert data["total_gaps_identified"] == 12
    assert len(data["gaps"]) == 12

    gap_ids = {g["gap_id"] for g in data["gaps"]}
    expected_ids = {f"GAP-{i:03d}" for i in range(1, 13)}
    assert gap_ids == expected_ids

    for gap in data["gaps"]:
        assert gap["crop"]
        assert gap["severity"] in {"HIGH", "MEDIUM", "LOW"}
        assert gap["target_agent"]
        assert gap["missing_knowledge"]


def test_truth_whitelist_v3_valid():
    whitelist_path = REPO_ROOT / "data" / "truth_sources_whitelist_v3.json"
    assert whitelist_path.exists(), "data/truth_sources_whitelist_v3.json must exist"

    data = json.loads(whitelist_path.read_text(encoding="utf-8"))
    assert data["version"].startswith("3.0")
    assert data["total_domains"] >= 20
    assert data["total_whitelisted_urls"] >= 100

    domains = data["whitelist_domains"]
    assert len(domains) >= 20

    url_count = 0
    for dom in domains:
        assert dom["category"]
        assert dom["name"]
        assert dom["url"].startswith("http")
        assert dom["truth_level"] in {1, 2}
        assert len(dom["trusted_topics"]) > 0
        sample_urls = dom.get("sample_urls", [])
        url_count += len(sample_urls)
        for u in sample_urls:
            assert u.startswith("http")

    assert url_count >= 100, f"Expected at least 100 whitelisted sample URLs, got {url_count}"


def test_project_graph_index_updated():
    json_index = REPO_ROOT / "PROJECT_GRAPH_INDEX.json"
    md_index = REPO_ROOT / "docs" / "PROJECT_GRAPH_INDEX.md"
    alt_md_index = REPO_ROOT / "docs" / "reference" / "PROJECT_GRAPH_INDEX.md"

    assert json_index.exists()
    assert md_index.exists() or alt_md_index.exists(), "PROJECT_GRAPH_INDEX.md must exist (docs/ or docs/reference/)"

    data = json.loads(json_index.read_text(encoding="utf-8"))
    assert data["project_name"] == "KrushiVerse-AI"
    assert "graph_edges" in data

    edges = data["graph_edges"]
    # Vision agent moved from app/agents/vision_agent.py to products/farmer/agents/vision_agent.py (and core/agents);
    # accept any vision-related edge to avoid hardcoded stale path.
    vision_edges = [
        e for e in edges
        if "vision" in e["source"].lower() or "vision" in e.get("target", "").lower()
    ]
    assert len(vision_edges) >= 2, "Vision-related edges must be present in graph index"
