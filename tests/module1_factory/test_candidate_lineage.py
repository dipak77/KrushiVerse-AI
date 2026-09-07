"""Run-scoped candidate handoff cannot be redirected after training."""

import json

from factory.manifest import file_sha256
from factory.workers.run_paths import load_candidate_manifest, resolve_run_candidate


def _manifest(run_id: str, checkpoint) -> dict:
    return {
        "schema": "candidate-manifest/1",
        "run_id": run_id,
        "candidate_version": "3.1.0",
        "selected_checkpoint_path": str(checkpoint),
        "candidate_sha256": "sha256:" + file_sha256(checkpoint),
    }


def test_candidate_manifest_binds_exact_checkpoint_and_run(tmp_path):
    run_id = "run-1234"
    stages = tmp_path / "stages"
    stages.mkdir()
    selected = tmp_path / "selected.pt"
    selected.write_bytes(b"candidate weights" * 100)
    (stages / "candidate_manifest.json").write_text(
        json.dumps(_manifest(run_id, selected)), encoding="utf-8"
    )

    resolved, info = resolve_run_candidate(None, run_id, factory_dir=tmp_path)
    assert resolved == selected
    assert info["source"] == "candidate_manifest"

    alternate = tmp_path / "alternate.pt"
    alternate.write_bytes(b"alternate weights" * 100)
    refused, detail = resolve_run_candidate(alternate, run_id, factory_dir=tmp_path)
    assert refused is None
    assert "differs" in detail["error"]


def test_candidate_manifest_detects_post_training_mutation(tmp_path):
    run_id = "run-5678"
    stages = tmp_path / "stages"
    stages.mkdir()
    selected = tmp_path / "selected.pt"
    selected.write_bytes(b"candidate weights" * 100)
    manifest_path = stages / "candidate_manifest.json"
    manifest_path.write_text(json.dumps(_manifest(run_id, selected)), encoding="utf-8")

    selected.write_bytes(b"mutated after comparison" * 100)
    manifest, detail = load_candidate_manifest(tmp_path, run_id)
    assert manifest is None
    assert "digest mismatch" in detail["error"]
