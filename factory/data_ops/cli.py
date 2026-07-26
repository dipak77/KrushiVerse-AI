"""CLI: python -m factory.data_ops.cli <command>"""

from __future__ import annotations

import argparse
import json
import sys


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="KrushiVerse super data quality ops")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("inventory", help="Storage + dataset inventory")
    c = sub.add_parser("cleanup", help="Safe storage cleanup")
    c.add_argument("--aggressive", action="store_true")
    c.add_argument("--dry-run", action="store_true")
    cg = sub.add_parser("checkpoint-gc", help="Keep main+recent checkpoints; free intermediate .pt")
    cg.add_argument("--keep-recent", type=int, default=3)
    cg.add_argument("--dry-run", action="store_true")
    cg.add_argument("--pretrain-only", action="store_true")
    cg.add_argument("--sft-only", action="store_true")
    sub.add_parser("catalog", help="Inspect committed model versions and local artifact availability")
    retention = sub.add_parser("dataset-retention", help="Plan retention for explicitly versioned datasets")
    retention.add_argument("--keep", type=int, default=2)
    retention.add_argument("--apply", action="store_true", help="Delete only the candidates shown by the retention plan")

    a = sub.add_parser("audit", help="8-gate quality audit")
    a.add_argument("--sample", type=int, default=5000)
    e = sub.add_parser("enhance-gold", help="Enhance + export gold sets")
    e.add_argument("--limit", type=int, default=None)
    e.add_argument("--min-gold", type=int, default=8000)
    sub.add_parser("sq0", help="Run inventory + cleanup + audit (Phase SQ-0)")
    s1 = sub.add_parser("sq1-3", help="Run enhance-gold pipeline (Phases SQ-1..3)")
    s1.add_argument("--limit", type=int, default=None)
    sub.add_parser("sq4", help="Train 8k Unigram on gold + packing report (Phase SQ-4)")
    sub.add_parser("expand-pretrain", help="Data-first: expand unique pretrain corpus")
    sm = sub.add_parser("smoke-pretrain", help="50-step 18M Pro smoke pretrain on gold")
    sm.add_argument("--steps", type=int, default=50)
    sm.add_argument("--batch", type=int, default=4)

    args = p.parse_args(argv)

    if args.cmd == "inventory":
        from factory.data_ops.inventory import run_inventory

        print(json.dumps(run_inventory(), indent=2, ensure_ascii=False)[:8000])
        return 0
    if args.cmd == "cleanup":
        from factory.data_ops.cleanup import run_cleanup

        print(json.dumps(run_cleanup(aggressive=args.aggressive, dry_run=args.dry_run), indent=2))
        return 0
    if args.cmd == "checkpoint-gc":
        from factory.data_ops.checkpoint_gc import run_checkpoint_gc

        print(
            json.dumps(
                run_checkpoint_gc(
                    keep_recent=int(args.keep_recent),
                    dry_run=bool(args.dry_run),
                    include_pretrain=not args.sft_only,
                    include_sft=not args.pretrain_only,
                ),
                indent=2,
            )
        )
        return 0
    if args.cmd == "catalog":
        from factory.data_ops.catalog import build_artifact_catalog

        print(json.dumps(build_artifact_catalog(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "dataset-retention":
        from factory.data_ops.retention import apply_dataset_retention, plan_dataset_retention

        report = (
            apply_dataset_retention(keep=int(args.keep))
            if args.apply
            else plan_dataset_retention(keep=int(args.keep))
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "audit":
        from factory.data_ops.audit import run_quality_audit

        print(json.dumps(run_quality_audit(sample_size=args.sample), indent=2, ensure_ascii=False)[:8000])
        return 0
    if args.cmd == "enhance-gold":
        from factory.data_ops.enhance import run_enhance_and_gold

        print(json.dumps(run_enhance_and_gold(limit=args.limit, min_gold=args.min_gold), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "sq0":
        from factory.data_ops.inventory import run_inventory
        from factory.data_ops.cleanup import run_cleanup
        from factory.data_ops.audit import run_quality_audit

        inv = run_inventory()
        clean = run_cleanup(aggressive=False, dry_run=False)
        audit = run_quality_audit(sample_size=5000)
        print(json.dumps({"inventory_mb_sample": inv["directories"][:5], "cleanup": clean, "audit_go": audit.get("go_no_go"), "blockers": audit.get("blockers")}, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "sq1-3":
        from factory.data_ops.enhance import run_enhance_and_gold

        print(json.dumps(run_enhance_and_gold(limit=args.limit), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "sq4":
        from factory.data_ops.tokenizer_ready import run_tokenizer_ready

        print(json.dumps(run_tokenizer_ready(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "expand-pretrain":
        from factory.data_ops.expand_pretrain_corpus import run_expand

        print(json.dumps(run_expand(activate=True), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "smoke-pretrain":
        from factory.pretrain_18M_pro import Pretrainer18MPro

        trainer = Pretrainer18MPro(config_path="configs/config_v3_18M_pro.json", target_vram_mb=3600.0)
        summary = trainer.run_pretraining(total_steps=int(args.steps), batch_size=int(args.batch), grad_accum=4)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0 if summary.get("status") == "COMPLETED" else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
