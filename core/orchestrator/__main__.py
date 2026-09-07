"""CLI entry: python -m core.orchestrator <command>

MWF Phase 2: This orchestrator is a **legacy library CLI** for lake/eval helpers.
Autonomous stage-wise model training and version promotion live in **factory**:

  python -m factory.planner init --template v3_18m_pro
  python -m factory.planner run --execute
  python -m factory.registry status

Do not add a second competing training stack here.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings

from core.orchestrator.dag import PIPELINES, describe_factory, run_pipeline
from core.paths import ensure_lake_layout, relative_to_repo
from core.workers.base import get_worker, list_workers

_DEPRECATION = (
    "core.orchestrator is a legacy helper CLI. "
    "Use factory.planner + factory.registry for autonomous model builds (MWF)."
)


def cmd_list_workers(_: argparse.Namespace) -> int:
    workers = list_workers()
    print(f"KrushiVerseAI Mini workers ({len(workers)}):\n")
    print(f"{'ID':<16} {'STATUS':<10} {'EPIC':<6} NAME")
    print("-" * 72)
    for w in workers:
        print(f"{w['worker_id']:<16} {w['status']:<10} {w['epic']:<6} {w['name']}")
        print(f"  {w['description']}")
    return 0


def cmd_list_pipelines(_: argparse.Namespace) -> int:
    print("Available pipelines:\n")
    for name, steps in PIPELINES.items():
        print(f"  {name}: {' -> '.join(steps)}")
    return 0


def cmd_status(_: argparse.Namespace) -> int:
    info = describe_factory()
    print(json.dumps(info, indent=2))
    return 0


def cmd_taxonomy_validate(_: argparse.Namespace) -> int:
    from core.taxonomy.service import taxonomy_service

    report = taxonomy_service.validate()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


def cmd_taxonomy_summary(_: argparse.Namespace) -> int:
    from core.taxonomy.service import taxonomy_service

    print(json.dumps(taxonomy_service.summary(), indent=2, ensure_ascii=False))
    return 0


def cmd_sources(_: argparse.Namespace) -> int:
    from core.lake.registry import load_source_registry

    reg = load_source_registry()
    print(json.dumps({"summary": reg.summary(), "sources": [s.model_dump() for s in reg.sources]}, indent=2))
    return 0


def cmd_lake_status(_: argparse.Namespace) -> int:
    from core.lake.ingest import lake_tree_summary

    print(json.dumps(lake_tree_summary(), indent=2))
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    kwargs = {"include_http": not args.skip_http}
    if args.sources:
        kwargs["source_ids"] = args.sources
    result = get_worker("W-INGEST").run(dry_run=not args.execute, **kwargs)
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_quality(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-QUALITY").run(
        dry_run=not args.execute,
        quarantine=not args.no_quarantine,
        near_threshold=args.near_threshold,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_standardize(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-STANDARDIZE").run(dry_run=not args.execute)
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_analyze(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-ANALYZE").run(dry_run=not args.execute)
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_qasynth(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-QASYNTH").run(
        dry_run=not args.execute,
        target_min_total=args.target,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_kgbuild(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-KGBUILD").run(
        dry_run=not args.execute,
        write_platform_seed=bool(args.write_seed),
        include_districts=not args.no_districts,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_token(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-TOKEN").run(
        dry_run=not args.execute,
        vocab_size=args.vocab_size,
        version=args.version,
        train_baseline=not args.no_baseline,
        max_qa_lines=args.max_qa,
        model_type=getattr(args, "model_type", None) or (
            "unigram" if str(args.version).startswith("v2") else "bpe"
        ),
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_pretrain(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-PRETRAIN").run(
        dry_run=not args.execute,
        mode=args.mode,
        steps=args.steps,
        batch_size=args.batch_size,
        block_size=args.block_size,
        seed=args.seed,
        vocab_size=args.vocab_size,
        max_qa=args.max_qa,
        variant=getattr(args, "variant", None) or "v1",
        version=getattr(args, "version", None) or "v0.2-base",
        grad_accum=getattr(args, "grad_accum", None) or 1,
        fp16=bool(getattr(args, "fp16", False)),
        grad_checkpoint=bool(getattr(args, "grad_checkpoint", False)),
        lr=getattr(args, "lr", None),
        eval_every=getattr(args, "eval_every", None),
        config=getattr(args, "config", None),
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_sft(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-SFT").run(
        dry_run=not args.execute,
        steps_v03=args.steps_v03,
        steps_v04=args.steps_v04,
        batch_size=args.batch_size,
        seed=args.seed,
        max_train=args.max_train,
        max_val=args.max_val,
        lr=args.lr,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_eval(args: argparse.Namespace) -> int:
    """Run W-EVAL; non-zero exit when gates fail (acceptance)."""
    from core.workers.base import get_worker

    result = get_worker("W-EVAL").run(
        dry_run=not args.execute,
        version=args.version,
        gate_profile=args.profile,
        seed=args.seed,
        max_new_tokens=args.max_new_tokens,
        max_gold=args.max_gold,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_quant(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-QUANT").run(
        dry_run=not args.execute,
        version=args.version,
        include_int4=not args.no_int4,
        seed=args.seed,
        latency_runs=args.latency_runs,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_deploy(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-DEPLOY").run(
        dry_run=not args.execute,
        source_version=args.version,
        tag=args.tag,
        force=args.force,
        include_quant=not args.no_quant,
        reasoning_lite=not args.no_reasoning_lite,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_infer(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-INFER").run(
        dry_run=not args.execute,
        query=args.query,
        mode=args.mode,
        crop=args.crop,
        location=args.location,
        version=args.version,
        enable_web=args.enable_web,
        enable_agents=not args.no_agents,
        max_new_tokens=args.max_new_tokens,
        seed=args.seed,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_rag(args: argparse.Namespace) -> int:
    from core.workers.base import get_worker

    result = get_worker("W-RAG").run(
        dry_run=not args.execute,
        query=args.query,
        crop=args.crop,
        location=args.location,
        top_k=args.top_k,
        enable_web=args.enable_web,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_release(args: argparse.Namespace) -> int:
    """Mini v1.0 RC gate -- non-zero if checklist/eval/smoke fail."""
    from core.workers.base import get_worker

    result = get_worker("W-RELEASE").run(
        dry_run=not args.execute,
        run_eval=not args.skip_eval,
        run_smoke=not args.skip_smoke,
        eval_version=args.eval_version,
        smoke_rounds=args.smoke_rounds,
        seed=args.seed,
    )
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_cleanup(args: argparse.Namespace) -> int:
    """Free local disk: mini/datasets/versions dumps, smoke ckpts, optional runs."""
    from core.tools.cleanup_local import run_cleanup
    import json

    report = run_cleanup(
        dry_run=not args.execute,
        keep_synth=args.keep_synth,
        keep_other=args.keep_other,
        smoke_ckpts=not args.no_smoke_ckpts,
        runs=args.runs,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return 0 if report.get("ok") else 1


def cmd_init_lake(_: argparse.Namespace) -> int:
    paths = ensure_lake_layout()
    print(f"Lake layout ready ({len(paths)} paths).")
    print(f"Root: {relative_to_repo(paths[0].parent) if paths else 'data/lake'}")
    return 0


def cmd_run_worker(args: argparse.Namespace) -> int:
    worker = get_worker(args.worker_id)
    result = worker.run(dry_run=args.dry_run)
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_run_pipeline(args: argparse.Namespace) -> int:
    dry = not args.execute  # default dry-run unless --execute
    result = run_pipeline(args.pipeline, dry_run=dry)
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m mini.orchestrator",
        description="KrushiVerseAI Mini factory orchestrator (Sprint 0+)",
    )
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("list-workers", help="List all registered workers")
    s.set_defaults(func=cmd_list_workers)

    s = sub.add_parser("list-pipelines", help="List named pipelines")
    s.set_defaults(func=cmd_list_pipelines)

    s = sub.add_parser("status", help="Factory status JSON")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("init-lake", help="Create data lake directory layout")
    s.set_defaults(func=cmd_init_lake)

    s = sub.add_parser("taxonomy-validate", help="Validate frozen taxonomy + KB coverage")
    s.set_defaults(func=cmd_taxonomy_validate)

    s = sub.add_parser("taxonomy-summary", help="Print taxonomy summary counts")
    s.set_defaults(func=cmd_taxonomy_summary)

    s = sub.add_parser("sources", help="List source registry")
    s.set_defaults(func=cmd_sources)

    s = sub.add_parser("lake-status", help="Show lake/raw file tree summary")
    s.set_defaults(func=cmd_lake_status)

    s = sub.add_parser("ingest", help="Run W-INGEST (default dry-run; use --execute to write)")
    s.add_argument("--execute", action="store_true", help="Write files to lake/raw")
    s.add_argument("--sources", nargs="*", help="Optional source ids to ingest")
    s.add_argument("--skip-http", action="store_true", help="Skip http_api sources")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("quality", help="Run validate->clean->dedup (default dry-run)")
    s.add_argument("--execute", action="store_true", help="Write processed/quarantine/reports")
    s.add_argument("--no-quarantine", action="store_true", help="Do not copy invalid files")
    s.add_argument("--near-threshold", type=float, default=0.92, help="Near-dup Jaccard threshold")
    s.set_defaults(func=cmd_quality)

    s = sub.add_parser("standardize", help="Export Schema v1 train/val/test JSONL+parquet")
    s.add_argument("--execute", action="store_true", help="Write lake splits and dataset version")
    s.set_defaults(func=cmd_standardize)

    s = sub.add_parser("analyze", help="Coverage/quality analysis report (W-ANALYZE)")
    s.add_argument("--execute", action="store_true", help="Write ANALYZE_LATEST.json + HTML")
    s.set_defaults(func=cmd_analyze)

    s = sub.add_parser("qasynth", help="Synthesize expert QA packs (W-QASYNTH, S7 >=50k train)")
    s.add_argument("--execute", action="store_true", help="Write synth dataset version + review CSV")
    s.add_argument("--target", type=int, default=62500, help="Minimum total synth records target")
    s.set_defaults(func=cmd_qasynth)

    s = sub.add_parser("kgbuild", help="Build agri knowledge graph (W-KGBUILD, S8 >=200 nodes / >=400 edges)")
    s.add_argument("--execute", action="store_true", help="Write KG_LATEST + GraphML + triples")
    s.add_argument(
        "--write-seed",
        action="store_true",
        help="Also rewrite data/knowledge_graph.json for platform GraphRAG (local only)",
    )
    s.add_argument("--no-districts", action="store_true", help="Skip district GROWN_IN expansion")
    s.set_defaults(func=cmd_kgbuild)

    s = sub.add_parser("token", help="Train domain SentencePiece (v1 32k BPE or v2 8k unigram)")
    s.add_argument("--execute", action="store_true", help="Write tokenizer artifacts")
    s.add_argument("--vocab-size", type=int, default=32000, help="Vocab size (v1: 30-50k, v2: 8192)")
    s.add_argument("--version", default="v0.1", help="Tokenizer version tag (v2-8k for Mini v2)")
    s.add_argument("--model-type", default=None, help="bpe | unigram (default: unigram for v2)")
    s.add_argument("--no-baseline", action="store_true", help="Skip generic baseline fertility model")
    s.add_argument("--max-qa", type=int, default=80000, help="Max QA lines for corpus")
    s.set_defaults(func=cmd_token)

    s = sub.add_parser("pretrain", help="Domain pretrain Mini (v1->v0.2 or v2-15M->v0.6-base)")
    s.add_argument("--execute", action="store_true", help="Train + write local checkpoint")
    s.add_argument("--mode", default="domain", choices=["domain", "smoke", "both"], help="Train mode (v1)")
    s.add_argument("--variant", default="v1", help="v1 | v2-15M")
    s.add_argument("--version", default="v0.2-base", help="Output version dir (v0.2-base | v0.6-base)")
    s.add_argument("--steps", type=int, default=200, help="Domain train steps")
    s.add_argument("--batch-size", type=int, default=8, help="Micro batch size")
    s.add_argument("--grad-accum", type=int, default=1, help="Gradient accumulation steps (v2: 4)")
    s.add_argument("--block-size", type=int, default=128, help="Packed context length (v2: 1024)")
    s.add_argument("--seed", type=int, default=42, help="RNG seed")
    s.add_argument("--vocab-size", type=int, default=4096, help="Model vocab size (v2: 8192)")
    s.add_argument("--max-qa", type=int, default=25000, help="Max QA lines for corpus")
    s.add_argument("--lr", type=float, default=None, help="Learning rate override")
    s.add_argument("--eval-every", type=int, default=None, help="Eval/save interval")
    s.add_argument("--fp16", action="store_true", help="CUDA AMP fp16 (v2 laptop)")
    s.add_argument("--grad-checkpoint", action="store_true", help="Activation checkpointing (saves VRAM)")
    s.add_argument("--config", default=None, help="Path to config_v2_15M.json")
    s.set_defaults(func=cmd_pretrain)

    s = sub.add_parser("sft", help="Instruction + agri-QA SFT (W-SFT, S12 v0.3/v0.4)")
    s.add_argument("--execute", action="store_true", help="Train + write local v0.3-instruct / v0.4-agri-qa")
    s.add_argument("--steps-v03", type=int, default=120, help="v0.3 instruct steps")
    s.add_argument("--steps-v04", type=int, default=120, help="v0.4 agri-QA steps")
    s.add_argument("--batch-size", type=int, default=4, help="Batch size")
    s.add_argument("--seed", type=int, default=42, help="RNG seed")
    s.add_argument("--max-train", type=int, default=4000, help="Max train SFT examples")
    s.add_argument("--max-val", type=int, default=400, help="Max val SFT examples")
    s.add_argument("--lr", type=float, default=2e-3, help="Learning rate")
    s.set_defaults(func=cmd_sft)

    s = sub.add_parser("eval", help="Evaluate Mini checkpoint with gates (W-EVAL, S13)")
    s.add_argument("--execute", action="store_true", help="Run eval + write HTML/JSON report")
    s.add_argument("--version", default="v0.4", help="Model version: v0.4, v0.3, v0.2")
    s.add_argument(
        "--profile",
        default="default",
        choices=["default", "strict", "prod", "promote"],
        help="Gate profile (strict may fail tiny models)",
    )
    s.add_argument("--seed", type=int, default=42, help="RNG seed")
    s.add_argument("--max-new-tokens", type=int, default=28, help="Generation length")
    s.add_argument("--max-gold", type=int, default=None, help="Optional cap on gold items")
    s.set_defaults(func=cmd_eval)

    s = sub.add_parser("quant", help="Quantize Mini to INT8/INT4 (W-QUANT, S14)")
    s.add_argument("--execute", action="store_true", help="Write v0.5-quant artifacts + size report")
    s.add_argument("--version", default="v0.4", help="Source model version")
    s.add_argument("--no-int4", action="store_true", help="Skip INT4 pack")
    s.add_argument("--seed", type=int, default=42, help="RNG seed")
    s.add_argument("--latency-runs", type=int, default=6, help="CPU latency benchmark runs")
    s.set_defaults(func=cmd_quant)

    s = sub.add_parser("deploy", help="Package Mini version to serve/ + registry (W-DEPLOY, S14)")
    s.add_argument("--execute", action="store_true", help="Write serve package + VERSION_REGISTRY")
    s.add_argument("--version", default="v0.4", help="Source model version")
    s.add_argument("--tag", default="v0.5-quant", help="Registry/serve tag")
    s.add_argument("--force", action="store_true", help="Overwrite existing registry tag")
    s.add_argument("--no-quant", action="store_true", help="Skip bundling quant artifacts")
    s.add_argument("--no-reasoning-lite", action="store_true", help="Skip v0.5-reasoning-lite alias")
    s.set_defaults(func=cmd_deploy)

    s = sub.add_parser("infer", help="Mini inference chain (W-INFER, S15 grounded RAG)")
    s.add_argument("--execute", action="store_true", help="Run full infer + write INFER_LATEST.json")
    s.add_argument(
        "--query",
        default="How do I manage pink bollworm in cotton with IPM in Maharashtra?",
        help="Farmer question",
    )
    s.add_argument("--mode", default="grounded", choices=["grounded", "open"], help="Answer mode")
    s.add_argument("--crop", default=None, help="Optional crop hint")
    s.add_argument("--location", default="Pune", help="Location for tools/RAG")
    s.add_argument("--version", default="auto", help="Mini checkpoint version")
    s.add_argument("--enable-web", action="store_true", help="Enable web RAG")
    s.add_argument("--no-agents", action="store_true", help="Skip specialist agent notes")
    s.add_argument("--max-new-tokens", type=int, default=40, help="Mini generation length")
    s.add_argument("--seed", type=int, default=42, help="RNG seed")
    s.set_defaults(func=cmd_infer)

    s = sub.add_parser("rag", help="Retrieve Mini context pack (W-RAG, S15)")
    s.add_argument("--execute", action="store_true", help="Run retrieval")
    s.add_argument(
        "--query",
        default="How do I manage pink bollworm in cotton with IPM in Maharashtra?",
        help="Query",
    )
    s.add_argument("--crop", default=None)
    s.add_argument("--location", default="Pune")
    s.add_argument("--top-k", type=int, default=6)
    s.add_argument("--enable-web", action="store_true")
    s.set_defaults(func=cmd_rag)

    s = sub.add_parser("release", help="Mini v1.0 RC gate + checklist (W-RELEASE, S17)")
    s.add_argument("--execute", action="store_true", help="Run RC gate and write release artifacts")
    s.add_argument("--skip-eval", action="store_true", help="Skip W-EVAL-style model scorecard")
    s.add_argument("--skip-smoke", action="store_true", help="Skip load smoke")
    s.add_argument("--eval-version", default="v0.4", help="Checkpoint version for eval gate")
    s.add_argument("--smoke-rounds", type=int, default=2, help="Load smoke rounds")
    s.add_argument("--seed", type=int, default=42)
    s.set_defaults(func=cmd_release)

    s = sub.add_parser("cleanup", help="Delete disposable local datasets/versions + smoke ckpts")
    s.add_argument("--execute", action="store_true", help="Actually delete (default dry-run)")
    s.add_argument("--keep-synth", type=int, default=1, help="Newest synth version dirs to keep")
    s.add_argument("--keep-other", type=int, default=1, help="Newest other version dirs to keep")
    s.add_argument("--no-smoke-ckpts", action="store_true", help="Skip smoke checkpoint delete")
    s.add_argument("--runs", action="store_true", help="Also delete mini/runs/*")
    s.set_defaults(func=cmd_cleanup)

    s = sub.add_parser("run-worker", help="Run a single worker")
    s.add_argument("worker_id", help="e.g. W-BOOTSTRAP")
    s.add_argument("--dry-run", action="store_true", help="Do not write artifacts")
    s.set_defaults(func=cmd_run_worker)

    s = sub.add_parser("run", help="Run a named pipeline (default: dry-run)")
    s.add_argument(
        "pipeline",
        nargs="?",
        default="bootstrap",
        help=f"Pipeline name: {', '.join(PIPELINES)}",
    )
    s.add_argument(
        "--execute",
        action="store_true",
        help="Actually write artifacts (default is dry-run)",
    )
    s.set_defaults(func=cmd_run_pipeline)

    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    # MWF Phase 2: steer training/deploy traffic to factory
    trainish = {
        "pretrain",
        "sft",
        "quant",
        "deploy",
        "run",
        "token",
        "release",
    }
    cmd = getattr(args, "func", None)
    # args from subparsers -- detect by presence of common train flags or sys.argv
    if any(c in (argv or sys.argv[1:2] or [""]) for c in trainish) or (
        len(sys.argv) > 1 and sys.argv[1] in trainish
    ):
        warnings.warn(_DEPRECATION, DeprecationWarning, stacklevel=2)
        print(f"[MWF] {_DEPRECATION}", file=sys.stderr)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
