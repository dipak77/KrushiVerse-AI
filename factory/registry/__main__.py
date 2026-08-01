"""CLI: python -m factory.registry <command>"""

from __future__ import annotations

import argparse
import json

from factory.registry import (
    load_registry,
    promote,
    register_version,
    resolve_checkpoint,
    status_report,
    REGISTRY_PATH,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KrushiVerse model registry (kv-agri-18m)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show production pointer and versions")
    sub.add_parser("init", help="Create registry if missing (idempotent)")

    p_res = sub.add_parser("resolve", help="Resolve checkpoint path")
    p_res.add_argument("--version", default="production")
    p_res.add_argument("--stage", default="sft", choices=["sft", "base", "quant"])

    p_prom = sub.add_parser("promote", help="Promote a version to production")
    p_prom.add_argument("--version", required=True)
    p_prom.add_argument("--force", action="store_true")

    p_reg = sub.add_parser("register", help="Register a candidate version")
    p_reg.add_argument("--version", required=True)
    p_reg.add_argument("--parent", default=None)
    p_reg.add_argument("--sft", default=None, help="SFT checkpoint path")
    p_reg.add_argument("--base", default=None, help="Base checkpoint path")
    p_reg.add_argument("--notes", default="")

    args = parser.parse_args(argv)

    if args.cmd == "init":
        reg = load_registry(create_if_missing=True)
        print(
            json.dumps(
                {"ok": True, "path": str(REGISTRY_PATH), "production": reg.get("production")},
                indent=2,
            )
        )
        return 0
    if args.cmd == "status":
        print(json.dumps(status_report(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "resolve":
        print(
            json.dumps(
                resolve_checkpoint(version=args.version, stage=args.stage),
                indent=2,
                default=str,
            )
        )
        return 0
    if args.cmd == "promote":
        print(json.dumps(promote(args.version, force=args.force), indent=2))
        return 0
    if args.cmd == "register":
        print(
            json.dumps(
                register_version(
                    args.version,
                    parent_version=args.parent,
                    sft_checkpoint=args.sft,
                    base_checkpoint=args.base,
                    notes=args.notes,
                ),
                indent=2,
            )
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
