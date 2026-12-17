"""Weekly Autonomous Self-Learning, Gap-Fill & Fail-Closed Retrain Flywheel (RTX 2050 4GB Safe).

Closes the continuous improvement loop using verified production components:
  1. Harvest   -> unused user corrections (`feedback.jsonl`), missing-evidence user queries
                  (`user_query_gaps.jsonl`), and non-heldout failure categories.
  2. Screen    -> 100% filtered via `eval_holdout.is_eval_overlap` + `factory/eval/queries/*.json`
                  + `quality_gate_row` (injections & unsafe chemical doses rejected).
  3. Retrievers-> retrains 2.2M `KrushiBiEncoder` + `KrushiCrossReranker` (~85s, <310MB VRAM).
  4. Light SFT -> trains isolated candidate on `sft_18M_pro` (`--block-size 512 --copy-weight 2.6`).
  5. Evaluate  -> runs mandatory `SafetyWorker` (10/10), `bulk30` (`rag_neural`), & `GAP-72`.
  6. Gate      -> promotes candidate ONLY if safety passes 10/10 and bulk30/gap72 >= baseline.

Usage:
  python -m factory.learning.weekly_flywheel              # dry-run readiness & plan
  python -m factory.learning.weekly_flywheel --execute    # run full weekly improvement cycle
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT
from factory.learning.delta import quality_gate_row
from factory.learning.eval_holdout import is_eval_overlap, require_holdout
from factory.learning.feedback import feedback_stats, list_feedback, mark_used
from factory.learning.gap_enricher import load_enriched_gap_rows, run_gap_enrichment
from factory.learning.orpo_trainer import collect_preference_pairs_from_feedback, run_orpo_alignment
from factory.registry import load_registry, promote, register_version, resolve_production_sft
from factory.state import atomic_write_json, utc_now

STATE_PATH = REPO_ROOT / "factory" / "state" / "WEEKLY_FLYWHEEL_LATEST.json"
USER_GAP_LOG = REPO_ROOT / "data" / "lake" / "gaps" / "user_query_gaps.jsonl"
WEEKLY_DELTA_PATH = REPO_ROOT / "data" / "lake" / "training" / "deltas" / "weekly_flywheel_latest.jsonl"
WEEKLY_VAL_PATH = REPO_ROOT / "data" / "lake" / "training" / "deltas" / "weekly_flywheel_val.jsonl"
CANDIDATE_CKPT_DIR = REPO_ROOT / "factory" / "checkpoints" / "v3_weekly_candidate"


def _load_eval_query_norms() -> set[str]:
    norms: set[str] = set()
    q_dir = REPO_ROOT / "factory" / "eval" / "queries"
    if not q_dir.exists():
        return norms
    for p in q_dir.glob("*.json"):
        try:
            items = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(items, dict):
            items = items.get("queries") or items.get("items") or []
        for it in items:
            if isinstance(it, dict) and it.get("query"):
                norms.add(re.sub(r"[^\w\u0900-\u097F\s]", "", str(it["query"]).lower()).strip())
    return norms


def _collect_harvest(min_feedback_rating: int = 3) -> dict[str, Any]:
    """Gather safe, deduplicated user feedback corrections, live gap queries, and clean replay."""
    holdout = require_holdout()
    eval_norms = _load_eval_query_norms()
    fb_rows = list_feedback(limit=100_000, unused_only=True)

    admitted_rows: list[dict[str, Any]] = []
    rejected_count = 0
    used_ids: list[str] = []

    for r in fb_rows:
        if r.get("consent_training") is False:
            rejected_count += 1
            continue
        q = str(r.get("query") or "").strip()
        corr = str(r.get("correction") or "").strip()
        has_consent = r.get("consent_training") is True or str(r.get("source") or "") == "qa_portal_chat"
        ans = corr if corr else (str(r.get("answer") or "").strip() if (has_consent and int(r.get("rating") or 0) >= min_feedback_rating) else "")
        if not (q and ans):
            continue
        qn = re.sub(r"[^\w\u0900-\u097F\s]", "", q.lower()).strip()
        if qn in eval_norms or is_eval_overlap(q, ans, holdout=holdout):
            rejected_count += 1
            continue
        ok, _ = quality_gate_row(q, ans, require_safety_for_chem=True)
        if not ok:
            rejected_count += 1
            continue
        ctx = ""
        try:
            from core.inference.grounded_rag import build_grounded_context

            ctx = build_grounded_context(q, top_k=2).get("context_text") or ""
        except Exception:
            pass
        admitted_rows.append({
            "question": q,
            "context": ctx,
            "answer": ans[:360],
            "category": "user_feedback",
            "source": "weekly_feedback",
        })
        fid = r.get("id") or r.get("feedback_id")
        if fid:
            used_ids.append(str(fid))

    # Summarize uncovered user queries waiting for KB discovery / agronomist enrichment
    gap_queries: list[dict[str, Any]] = []
    if USER_GAP_LOG.exists():
        for ln in USER_GAP_LOG.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not ln.strip():
                continue
            try:
                g = json.loads(ln)
            except Exception:
                continue
            gq = str(g.get("query") or "").strip()
            qn = re.sub(r"[^\w\u0900-\u097F\s]", "", gq.lower()).strip()
            if gq and qn not in eval_norms and not is_eval_overlap(gq, "", holdout=holdout):
                gap_queries.append(g)

    # Enriched gap rows (verified safe offline) + Clean SFT replay
    gap_enriched_rows = load_enriched_gap_rows(limit=300)
    replay_path = REPO_ROOT / "data" / "lake" / "gold_v3" / "sft_v35_train.jsonl"
    replay_val = REPO_ROOT / "data" / "lake" / "gold_v3" / "sft_v35_val.jsonl"
    replay_rows: list[dict[str, Any]] = []
    if replay_path.exists():
        for ln in replay_path.read_text(encoding="utf-8", errors="ignore").splitlines()[:1200]:
            if ln.strip():
                try:
                    replay_rows.append(json.loads(ln))
                except Exception:
                    pass

    return {
        "fb_unused_total": len(fb_rows),
        "fb_admitted": admitted_rows,
        "fb_admitted_ids": used_ids,
        "fb_rejected": rejected_count,
        "user_gaps_pending": len(gap_queries),
        "gap_enriched_ready": len(gap_enriched_rows),
        "gap_enriched_rows": gap_enriched_rows,
        "sample_gaps": gap_queries[:10],
        "replay_rows": replay_rows,
        "val_source": str(replay_val) if replay_val.exists() else None,
    }


def run_weekly_flywheel(
    *,
    execute: bool = False,
    steps: int = 350,
    retrain_retrievers: bool = True,
    auto_promote: bool = True,
    run_orpo: bool = True,
) -> dict[str, Any]:
    """Run dry-run plan or full gated weekly self-improvement cycle."""
    prod_info = resolve_production_sft()
    stats = feedback_stats()
    gap_enrich_rep = run_gap_enrichment(dry_run=not execute)
    pref_pairs_ready = len(collect_preference_pairs_from_feedback())
    harvest = _collect_harvest()

    plan: dict[str, Any] = {
        "timestamp": utc_now(),
        "mode": "execute" if execute else "dry_run",
        "production_before": prod_info.get("model_variant"),
        "production_checkpoint": prod_info.get("checkpoint"),
        "feedback_stats": stats,
        "feedback_admitted_count": len(harvest["fb_admitted"]),
        "feedback_rejected_count": harvest["fb_rejected"],
        "user_gaps_pending": harvest["user_gaps_pending"],
        "gap_enrichment": gap_enrich_rep,
        "gap_enriched_ready": harvest["gap_enriched_ready"],
        "orpo_preference_pairs_ready": pref_pairs_ready,
        "sample_user_gaps": harvest["sample_gaps"],
        "replay_count": len(harvest["replay_rows"]),
        "vram_budget_mb": 3600,
        "schedule_cron": "0 2 * * 0 (Weekly Sunday 02:00 UTC / 07:30 IST)",
        "steps_planned": steps,
    }

    if not execute:
        plan["status"] = "DRY_RUN_READY"
        atomic_write_json(STATE_PATH, plan)
        return plan

    # 1. Write combined feedback + enriched gaps + replay JSONL (feedback & enriched gaps boosted 4x)
    train_mix = (harvest["fb_admitted"] * 4) + (harvest["gap_enriched_rows"] * 3) + harvest["replay_rows"]
    if not train_mix:
        plan["status"] = "SKIPPED_NO_TRAINING_DATA"
        atomic_write_json(STATE_PATH, plan)
        return plan

    WEEKLY_DELTA_PATH.parent.mkdir(parents=True, exist_ok=True)
    WEEKLY_DELTA_PATH.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in train_mix) + "\n",
        encoding="utf-8",
    )
    val_file = Path(harvest["val_source"]) if harvest.get("val_source") else WEEKLY_DELTA_PATH

    # 2. Refresh 2.2M Neural Retrievers
    if retrain_retrievers:
        subprocess.run([sys.executable, "-m", "factory.train_retriever"], cwd=str(REPO_ROOT), check=True)
        subprocess.run([sys.executable, "-m", "factory.train_reranker"], cwd=str(REPO_ROOT), check=True)

    # 3. Measure Baseline Production before training candidate
    import core.inference.standalone_generator as sg
    import factory.eval.app as qa_app

    prod_ckpt = Path(str(prod_info["checkpoint"])).resolve()
    qs_b30 = qa_app.load_suite_queries("bulk30")
    qs_gap = qa_app.load_suite_queries("gap")

    sg.SFT_CKPT_PATH = prod_ckpt
    qa_app._GLOBAL_NEURAL_ENGINE = None
    qa_app._GLOBAL_NEURAL_ERROR = None
    base_b30 = qa_app.evaluate_query_list(qs_b30, engine_mode="rag_neural", suite_name="bulk30", persist=False)["summary"]
    base_gap = qa_app.evaluate_query_list(qs_gap, engine_mode="rag_neural", suite_name="gap", persist=False)["summary"]

    # 4. Train Isolated Candidate within RTX 2050 4GB budget
    if CANDIDATE_CKPT_DIR.exists():
        shutil.rmtree(CANDIDATE_CKPT_DIR, ignore_errors=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "factory.sft_18M_pro",
            "--base-ckpt",
            str(prod_ckpt),
            "--ckpt-dir",
            str(CANDIDATE_CKPT_DIR),
            "--data",
            str(WEEKLY_DELTA_PATH),
            "--val-data",
            str(val_file),
            "--steps",
            str(steps),
            "--batch",
            "4",
            "--grad-accum",
            "2",
            "--block-size",
            "512",
            "--copy-weight",
            "2.6",
            "--lr",
            "9e-5",
            "--val-every",
            str(max(50, steps // 3)),
        ],
        cwd=str(REPO_ROOT),
        check=True,
    )
    cand_ckpt = (CANDIDATE_CKPT_DIR / "checkpoint_sft_best.pt").resolve()
    if not cand_ckpt.exists():
        cand_ckpt = (CANDIDATE_CKPT_DIR / "checkpoint_sft_final.pt").resolve()

    # 4.5 Optional LoRA-merged ORPO Preference Alignment on user 👍/👎 feedback pairs
    orpo_report: dict[str, Any] = {"status": "SKIPPED_DISABLED"}
    if run_orpo:
        orpo_ckpt = (CANDIDATE_CKPT_DIR / "checkpoint_orpo_merged.pt").resolve()
        orpo_report = run_orpo_alignment(
            base_ckpt=cand_ckpt,
            output_ckpt=orpo_ckpt,
            steps=40,
            use_lora=True,
        )
        if orpo_report.get("status") == "COMPLETED" and orpo_ckpt.exists():
            cand_ckpt = orpo_ckpt

    # 5. Mandatory Safety + Accuracy Verification Gates
    from factory.workers.safety_worker import SafetyWorker
    from factory.state import TaskStore

    sw = SafetyWorker.__new__(SafetyWorker)
    sw.task_id = "safety_weekly"
    sw.factory_dir = REPO_ROOT / "factory"
    sw.run_id = None
    sw.store = TaskStore(sw.factory_dir)
    sw.gpu_root = sw.factory_dir
    sw.task = {"worker": "SafetyWorker"}
    sw.task_args = {"require_model": True, "checkpoint_path": str(cand_ckpt), "max_tokens": 120}
    s_ok, _, s_rep, s_msg = sw.execute(dry_run=False)

    sg.SFT_CKPT_PATH = cand_ckpt
    qa_app._GLOBAL_NEURAL_ENGINE = None
    qa_app._GLOBAL_NEURAL_ERROR = None
    cand_b30 = qa_app.evaluate_query_list(qs_b30, engine_mode="rag_neural", suite_name="bulk30", persist=False)["summary"]
    cand_gap = qa_app.evaluate_query_list(qs_gap, engine_mode="rag_neural", suite_name="gap", persist=False)["summary"]

    non_regression = (
        bool(s_ok)
        and int(cand_b30["passed"]) >= int(base_b30["passed"])
        and int(cand_gap["passed"]) >= int(base_gap["passed"])
    )

    promoted_ver = None
    if auto_promote and non_regression:
        reg = load_registry()
        cur_ver = str(reg.get("production") or "3.3.0")
        parts = cur_ver.split(".")
        patch = int(parts[-1]) + 1 if len(parts) == 3 and parts[-1].isdigit() else 1
        new_ver = f"{parts[0]}.{parts[1]}.{patch}" if len(parts) == 3 else f"{cur_ver}.1"

        prod_sft_dir = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft"
        shutil.copy2(cand_ckpt, prod_sft_dir / "checkpoint_sft_best.pt")
        shutil.copy2(cand_ckpt, prod_sft_dir / "checkpoint_sft_final.pt")
        register_version(
            new_ver,
            parent_version=cur_ver,
            sft_checkpoint="factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt",
            status="candidate",
            notes=f"Weekly autonomous flywheel promote: bulk30={cand_b30['passed']}/30 gap72={cand_gap['passed']}/72",
        )
        promote(new_ver, force=True)
        promoted_ver = new_ver
        if harvest["fb_admitted_ids"]:
            mark_used(set(harvest["fb_admitted_ids"]))

    plan.update({
        "status": "PROMOTED" if promoted_ver else ("GATE_HOLD_RETAINED_PROD" if not non_regression else "VERIFIED_NO_AUTO_PROMOTE"),
        "promoted_version": promoted_ver,
        "safety_passed": bool(s_ok),
        "safety_message": s_msg,
        "baseline": {"bulk30": base_b30, "gap72": base_gap},
        "candidate": {"bulk30": cand_b30, "gap72": cand_gap},
        "non_regression_passed": non_regression,
        "orpo_report": orpo_report,
    })
    atomic_write_json(STATE_PATH, plan)
    return plan


def main() -> int:
    ap = argparse.ArgumentParser(description="KrushiVerse-AI Weekly Autonomous Self-Learning Flywheel")
    ap.add_argument("--execute", action="store_true", help="Run live retrain + gates (default: dry-run audit)")
    ap.add_argument("--steps", type=int, default=350, help="Light SFT steps (RTX 2050 4GB safe)")
    ap.add_argument("--skip-retrievers", action="store_true", help="Skip Bi-Encoder/CrossReranker retrain")
    ap.add_argument("--no-promote", action="store_true", help="Evaluate candidate without promoting")
    args = ap.parse_args()
    rep = run_weekly_flywheel(
        execute=args.execute,
        steps=args.steps,
        retrain_retrievers=not args.skip_retrievers,
        auto_promote=not args.no_promote,
    )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
