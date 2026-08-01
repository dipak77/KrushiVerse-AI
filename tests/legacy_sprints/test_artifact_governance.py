from __future__ import annotations

import json
import os
import time
from pathlib import Path

from factory.data_ops.catalog import build_artifact_catalog
from factory.data_ops.retention import apply_dataset_retention, plan_dataset_retention
from mini.models.config import MiniConfig


def test_v2_config_uses_committed_canonical_source():
    config = MiniConfig.v2_15m()
    assert config.model_variant == "v2-12M-fixed"
    assert config.n_head == 10
    assert config.grad_accum == 4


def test_catalog_reports_runtime_availability_without_static_presence_claim(tmp_path: Path):
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "model_versions.json").write_text(
        json.dumps({"models": [{"id": "demo", "config": "configs/demo.json", "local_artifact_roots": ["artifacts/demo"]}]}),
        encoding="utf-8",
    )
    (tmp_path / "configs" / "demo.json").write_text("{}", encoding="utf-8")
    artifact = tmp_path / "artifacts" / "demo" / "weights.pt"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"weights")

    report = build_artifact_catalog(root=tmp_path)

    assert report["models"][0]["config_exists"] is True
    assert report["models"][0]["local_artifacts"][0]["files"][0]["path"] == "artifacts/demo/weights.pt"


def test_dataset_retention_keeps_two_explicit_versions_and_ignores_canonical_files(tmp_path: Path):
    root = tmp_path / "lake"
    root.mkdir()
    for index, name in enumerate(("advisory_v1.jsonl", "advisory_v2.jsonl", "advisory_v3.jsonl")):
        path = root / name
        path.write_text(name, encoding="utf-8")
        os.utime(path, (time.time() + index, time.time() + index))
    canonical = root / "advisory.jsonl"
    canonical.write_text("canonical", encoding="utf-8")
    os.utime(canonical, (time.time() - 10, time.time() - 10))

    plan = plan_dataset_retention(root=root, keep=2)

    assert plan["candidate_count"] == 1
    assert plan["families"][0]["candidates"] == ["advisory_v1.jsonl"]
    assert (root / "advisory.jsonl").exists()

    result = apply_dataset_retention(root=root, keep=2)
    assert result["deleted"] == ["advisory_v1.jsonl"]
    assert (root / "advisory_v2.jsonl").exists()
    assert (root / "advisory_v3.jsonl").exists()
    assert (root / "advisory.jsonl").exists()


def test_dataset_retention_groups_canonical_and_expanded_backup(tmp_path: Path):
    root = tmp_path / "lake"
    root.mkdir()
    for index, name in enumerate(("corpus_before_expand.txt", "corpus_expanded.txt", "corpus.txt")):
        path = root / name
        path.write_text(name, encoding="utf-8")
        os.utime(path, (time.time() + index, time.time() + index))

    plan = plan_dataset_retention(root=root, keep=2)

    assert plan["candidate_count"] == 1
    assert plan["families"][0]["candidates"] == ["corpus_before_expand.txt"]
