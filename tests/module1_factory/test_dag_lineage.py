"""R3/F08 regression: run-bound candidate lineage, no implicit newest-file
selection, no legacy shared candidate paths.
"""

import json
from pathlib import Path

from factory.workers.run_paths import (
    LEGACY_SHARED_CANDIDATE,
    continuous_candidate_path,
    continuous_run_dir,
    effective_run_id,
    is_legacy_shared_candidate,
    resolve_run_candidate,
)


def test_run_dirs_are_disjoint_per_run():
    a = continuous_run_dir("run-aaa")
    b = continuous_run_dir("run-bbb")
    assert a != b
    assert "run-aaa" in str(a) and "run-bbb" in str(b)
    assert continuous_candidate_path("run-aaa").parent == a


def test_legacy_shared_candidate_refused():
    assert is_legacy_shared_candidate(LEGACY_SHARED_CANDIDATE)
    assert is_legacy_shared_candidate(
        "factory\\checkpoints\\v3_18M_pro_continuous\\checkpoint_sft_final.pt"
    )
    assert not is_legacy_shared_candidate(
        "factory/checkpoints/v3_18M_pro_continuous_run-1/checkpoint_sft_final.pt"
    )
    path, info = resolve_run_candidate(LEGACY_SHARED_CANDIDATE, "run-1")
    assert path is None and "error" in info


def test_explicit_candidate_wins(tmp_path):
    ckpt = tmp_path / "mine.pt"
    ckpt.write_bytes(b"0" * 2048)
    path, info = resolve_run_candidate(str(ckpt), "other-run")
    assert path == ckpt and info["source"] == "explicit"


def test_missing_run_local_candidate_refuses_without_fallback(tmp_path, monkeypatch):
    import factory.workers.run_paths as rp

    monkeypatch.setattr(rp, "CHECKPOINTS_ROOT", tmp_path)
    path, info = resolve_run_candidate(None, "run-ghost")
    assert path is None
    assert "another run" in info["error"] or "refusing" in info["error"]


def test_no_identity_no_fallback():
    path, info = resolve_run_candidate(None, None)
    assert path is None
    assert "explicitly" in info["error"]


def test_effective_run_id_from_runs_layout(tmp_path):
    run_dir = tmp_path / "runs" / "run-xyz"
    run_dir.mkdir(parents=True)
    assert effective_run_id(None, run_dir) == "run-xyz"
    assert effective_run_id("explicit", run_dir) == "explicit"
    assert effective_run_id(None, tmp_path) is None


def test_template_has_no_shared_candidate_paths():
    repo = Path(__file__).resolve().parent.parent.parent
    dag = json.loads(
        (repo / "factory" / "TASK_DAG.template.continuous.json").read_text(
            encoding="utf-8"
        )
    )
    blob = json.dumps(dag)
    assert "v3_18M_pro_continuous/checkpoint_sft_final.pt" not in blob
    tasks = {t["id"]: t for t in dag["tasks"]}
    compare_args = tasks["compare_to_prod"]["task_args"]
    register_args = tasks["register_continuous_candidate"]["task_args"]
    assert "candidate_checkpoint" not in compare_args
    assert "sft_checkpoint" not in register_args
    # Evidence quality: the learning loop must run neural comparison so the
    # resulting report carries measurements promotable evidence requires.
    assert compare_args.get("run_neural") is True


def _make_worker(factory_dir: Path, task_id: str, worker: str, task_args: dict):
    dag = {"tasks": [{"id": task_id, "worker": worker, "task_args": task_args}]}
    (factory_dir / "TASK_DAG.json").write_text(json.dumps(dag), encoding="utf-8")
    return factory_dir


def test_compare_worker_refuses_without_lineage(tmp_path):
    from factory.workers.compare_worker import CompareWorker

    fdir = tmp_path / "factory"
    fdir.mkdir()
    _make_worker(fdir, "compare_to_prod", "compare", {"version": "3.1.0"})
    w = CompareWorker("compare_to_prod", factory_dir=fdir)
    ok, arts, report, msg = w.execute(dry_run=False)
    assert ok is False and arts == []
    assert "error" in report


def test_compare_worker_refuses_legacy_shared_path(tmp_path):
    from factory.workers.compare_worker import CompareWorker

    fdir = tmp_path / "factory"
    fdir.mkdir()
    _make_worker(
        fdir,
        "compare_to_prod",
        "compare",
        {"version": "3.1.0", "candidate_checkpoint": LEGACY_SHARED_CANDIDATE},
    )
    w = CompareWorker("compare_to_prod", factory_dir=fdir)
    ok, arts, report, msg = w.execute(dry_run=False)
    assert ok is False
    assert "legacy shared" in (report.get("error") or "")
