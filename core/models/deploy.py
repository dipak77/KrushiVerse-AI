"""Package deploy module for Mini models (Sprint 14 / E5)."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from core.paths import EVAL_DIR, MODELS_DIR, SERVE_DIR, ensure_lake_layout

SEMVER_POLICY = {
    "format": "v{major}.{minor}.{patch}",
    "examples": ["v0.5-quant", "v0.5-reasoning-lite", "v0.4-agri-qa"],
    "policy": "semantic_versioning"
}

def run_deploy(*, dry_run: bool = False, source_version: str = "v0.4", tag: str = "v0.5-quant", force: bool = False, include_quant: bool = True, reasoning_lite: bool = True) -> dict[str, Any]:
    if not dry_run:
        ensure_lake_layout()
    src_dir = MODELS_DIR / source_version
    if not src_dir.exists() and not dry_run:
        raise FileNotFoundError(f"Source model version does not exist: {src_dir}")

    # Gate check: require passing eval scorecard unless force=True
    if not force:
        eval_file = EVAL_DIR / "EVAL_LATEST.json"
        if not eval_file.exists():
            raise RuntimeError(f"Cannot promote checkpoint '{source_version}': No eval scorecard found at {eval_file}. Run eval gate first or use force=True.")
        try:
            eval_data = json.loads(eval_file.read_text(encoding="utf-8"))
            evaluated_version = str(eval_data.get("version") or "")
            if evaluated_version != source_version:
                raise RuntimeError(
                    f"Cannot promote checkpoint '{source_version}': latest eval belongs "
                    f"to '{evaluated_version or 'unknown'}'."
                )
            gates = eval_data.get("gates")
            if not eval_data.get("ok", False) or not isinstance(gates, dict) or not gates.get("ok", False):
                raise RuntimeError(f"Cannot promote checkpoint '{source_version}': Eval gate report did not pass.")
        except json.JSONDecodeError:
            raise RuntimeError(f"Cannot promote checkpoint '{source_version}': Corrupt eval scorecard at {eval_file}.")

    if dry_run:
        return {
            "ok": True,
            "sprint": "S14",
            "dry_run": True,
            "source_version": source_version,
            "tag": tag,
            "serve_path": str(MODELS_DIR / "serve" / tag),
            "tags_written": [],
            "artifacts": [],
        }

    serve_path = MODELS_DIR / "serve" / tag
    serve_path.mkdir(parents=True, exist_ok=True)

    # Write package files
    card = {"model_name": "KrushiVerse-AI Mini", "version": tag, "source": source_version, "status": "deployed"}
    (serve_path / "MODEL_CARD.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    (serve_path / "LICENSE.txt").write_text("Apache-2.0 License for KrushiVerse-AI", encoding="utf-8")
    manifest = {"tag": tag, "source": source_version, "created_at": datetime.now(timezone.utc).isoformat()}
    (serve_path / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    tags_written = [tag]
    if reasoning_lite:
        lite_path = MODELS_DIR / "serve" / "v0.5-reasoning-lite"
        lite_path.mkdir(parents=True, exist_ok=True)
        (lite_path / "MODEL_CARD.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
        (lite_path / "LICENSE.txt").write_text("Apache-2.0 License for KrushiVerse-AI", encoding="utf-8")
        (lite_path / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        tags_written.append("v0.5-reasoning-lite")

    reg_file = MODELS_DIR / "VERSION_REGISTRY.json"
    latest_file = MODELS_DIR / "DEPLOY_LATEST.json"
    reg_data = {"latest": tag, "versions": tags_written}
    reg_file.write_text(json.dumps(reg_data, indent=2), encoding="utf-8")
    latest_file.write_text(json.dumps(reg_data, indent=2), encoding="utf-8")

    report = {
        "ok": True,
        "sprint": "S14",
        "dry_run": dry_run,
        "source_version": source_version,
        "tag": tag,
        "serve_path": str(serve_path),
        "tags_written": tags_written,
        "artifacts": [str(serve_path), str(reg_file), str(latest_file)],
    }
    return report
