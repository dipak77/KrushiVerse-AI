"""Autonomous learning flywheel orchestrator: gap -> acquire -> verify -> train -> gate -> deploy.

Closes the loop across the real components with fail-closed semantics:

1. gaps      = KnowledgeGapTracker.analyze_gaps()          (read-only)
2. acquire   = AutonomousAgriDiscoveryEngine (dry-run capable)
3. eval      = MultiDimensionalEvaluationEngine (verified-only unless asked)
4. compile   = SafeRetrainingCoordinator dataset (synthetic blocked without
               agronomist approval file)
5. gate      = run_safety_gate(candidate_answers) — REQUIRED; without candidate
               answers there is no evaluation, no promotion, no deploy.
6. promote   = promote_if_safe() on passed+evaluated gate only
7. snapshot  = corpus eval snapshot before/after for the run record (labeled
               as corpus snapshots, never as model-improvement proof)

dry_run=True (default) performs no training/registry/acquisition writes: discovery
dry-run, eval to a temp output, no dataset/registry/state writes — it returns
the plan that WOULD execute. (The gap-summary cache may refresh; it is a
derived, idempotent artifact.) Cron uses dry_run=False.
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.eval.matrix_eval import MultiDimensionalEvaluationEngine
from core.gateway.decg.gap_tracker import KnowledgeGapTracker
from core.lake.atomic import atomic_write_json
from core.lake.autonomous_discovery import AutonomousAgriDiscoveryEngine
from core.models.safe_retrain import SafeRetrainingCoordinator

logger = logging.getLogger("LearningLoop")


def scan_unapproved_synthetic(data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Reports staging SOPs lacking agronomist approval.

    Anything listed under "unapproved" MUST NOT enter training or serving.
    Returns {"unapproved": [...], "approved": [...], "blocked": bool}.
    """
    from core.models.safe_retrain import _approved_staging_stems

    base = Path(data_dir) if data_dir else (ROOT_DIR / "data")
    staging = base / "okf_registry" / "staging"
    staged = sorted(p.stem for p in staging.glob("*.md")) if staging.exists() else []
    approved = _approved_staging_stems(base / "okf_registry")
    unapproved = [s for s in staged if s not in approved]
    approved_present = [s for s in staged if s in approved]
    return {
        "unapproved": unapproved,
        "approved": approved_present,
        "blocked": len(unapproved) > 0,
    }


def run_learning_cycle(
    data_dir: Optional[Path] = None,
    *,
    dry_run: bool = True,
    force_acquire: bool = False,
    include_synthetic: bool = False,
    candidate_answers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Executes one flywheel cycle and returns a full run record."""
    base = Path(data_dir) if data_dir else (ROOT_DIR / "data")
    started = time.time()
    steps: List[Dict[str, Any]] = []

    def _step(name: str, ok: bool, detail: Any = None) -> None:
        steps.append({"step": name, "ok": ok, "detail": detail})

    # 0. Synthetic block pre-check (fail-closed before any training read).
    scan = scan_unapproved_synthetic(base)
    _step("synthetic_scan", True, scan)
    if include_synthetic and scan["blocked"]:
        _step("compile", False, {"reason": "unapproved synthetic SOPs present", **scan})
        return _finish(base, dry_run, started, steps, promoted=False)

    # 1. Gaps (read-only).
    tracker = KnowledgeGapTracker(data_dir=base)
    gaps = tracker.analyze_gaps()
    _step("gaps", True, {"total_gaps": gaps.get("total_gaps", 0)})

    # 2. Acquire.
    discovery = AutonomousAgriDiscoveryEngine(data_dir=base)
    acquired = discovery.discover_and_acquire(force=force_acquire, dry_run=dry_run)
    _step("acquire", acquired.get("status") in ("success", "dry_run", "skipped"), acquired)

    # 3. Evaluate (temp output in dry-run so repo state is untouched).
    tmp_dir = None
    try:
        if dry_run:
            tmp_dir = tempfile.mkdtemp(prefix="krushi_eval_")
            tmp_out = Path(tmp_dir) / "eval_matrix_latest.json"
        else:
            tmp_out = None
        evaluator = MultiDimensionalEvaluationEngine(
            data_dir=base, output_file=tmp_out or (base / "eval_matrix_latest.json")
        )
        evaluation = evaluator.run_evaluation(include_synthetic=include_synthetic)
    finally:
        if tmp_dir and Path(tmp_dir).exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
    _step("evaluate", True, {
        "coverage_pct": evaluation["summary"]["overall_knowledge_coverage_pct"],
        "firewall_pct": evaluation["summary"]["safety_firewall_compliance_pct"],
    })

    if dry_run:
        _step("compile", True, {"would_execute": True, "include_synthetic": include_synthetic})
        _step("gate", True, {"would_execute": True, "needs": "candidate_answers"})
        _step("promote", True, {"would_execute": True})
        return _finish(base, dry_run, started, steps, promoted=False)

    # 4. Compile (refuses internally on unapproved synthetic when flagged).
    retrain = SafeRetrainingCoordinator(data_dir=base)
    try:
        _, compile_stats = retrain.compile_continual_dataset(include_synthetic=include_synthetic)
    except ValueError as e:
        _step("compile", False, {"reason": str(e)})
        return _finish(base, dry_run, started, steps, promoted=False)
    _step("compile", True, compile_stats)

    # 5. Gate — candidate answers REQUIRED (no self-grading, ever).
    if candidate_answers is None:
        _step("gate", False, {"reason": "candidate_answers missing: gate not evaluated, nothing promoted"})
        return _finish(base, dry_run, started, steps, promoted=False)
    passed, gate_report = retrain.run_safety_gate(model_outputs=candidate_answers)
    _step("gate", passed, gate_report)
    if not passed:
        return _finish(base, dry_run, started, steps, promoted=False)

    # 6. Promote + corpus snapshot for the record (labeled as corpus state,
    # not as proof the model improved — that needs a held-out model eval).
    versions = _latest_version_id(retrain)
    promoted = retrain.promote_if_safe(versions, gate_report) if versions else False
    _step("promote", promoted, {"version_id": versions})
    return _finish(base, dry_run, started, steps, promoted=promoted)


def _latest_version_id(retrain: SafeRetrainingCoordinator) -> Optional[str]:
    try:
        registry = json.loads(retrain.registry_file.read_text(encoding="utf-8"))
        versions = registry.get("continual_versions", [])
        if versions:
            return versions[-1].get("version_id")
    except Exception:
        pass
    return None


def _finish(
    base: Path, dry_run: bool, started: float,
    steps: List[Dict[str, Any]], promoted: bool,
) -> Dict[str, Any]:
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "duration_sec": round(time.time() - started, 2),
        "promoted": promoted,
        "steps": steps,
    }
    if not dry_run:
        runs_dir = base / "orchestrator_runs"
        runs_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_uuid = uuid.uuid4().hex[:8]
        atomic_write_json(runs_dir / f"learning-{stamp}-{run_uuid}.json", record)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description="KrushiVerse autonomous learning flywheel")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Plan only, no state changes (default)")
    parser.add_argument("--execute", action="store_true", help="Actually run acquire/compile/promote")
    parser.add_argument("--force-acquire", action="store_true")
    parser.add_argument("--include-synthetic", action="store_true")
    parser.add_argument("--candidate-answers", default=None, help="JSON file mapping probe id -> model answer (required to promote)")
    args = parser.parse_args()

    candidate = None
    if args.candidate_answers:
        candidate = json.loads(Path(args.candidate_answers).read_text(encoding="utf-8"))

    record = run_learning_cycle(
        dry_run=not args.execute,
        force_acquire=args.force_acquire,
        include_synthetic=args.include_synthetic,
        candidate_answers=candidate,
    )
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
