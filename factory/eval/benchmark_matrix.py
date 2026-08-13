"""Comparative Model Benchmark Scorecard Matrix (App 2 Component).

Reads real versioned checkpoint metadata from mini/models/ for
live comparison across model versions.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from core.paths import MODELS_DIR, EVAL_DIR


def _load_json_safe(path: Path) -> Dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


class BenchmarkMatrix:
    """Reads real model version metadata for comparison scorecards."""

    VERSION_DIRS = [
        ("v0.3-instruct", "v0.3"),
        ("v0.4-agri-qa", "v0.4"),
        ("v0.5-quant", "v0.5"),
        ("v0.6-base", "v0.6"),
    ]

    def get_version_matrix(self) -> List[Dict[str, Any]]:
        """Build comparison matrix from real checkpoint metadata."""
        matrix = []
        for dir_name, label in self.VERSION_DIRS:
            model_dir = MODELS_DIR / dir_name
            if not model_dir.exists():
                continue

            config = _load_json_safe(model_dir / "config.json")
            has_checkpoint = (model_dir / "pytorch_model.pt").exists()

            entry = {
                "version": label,
                "directory": dir_name,
                "has_checkpoint": has_checkpoint,
                "vocab_size": config.get("vocab_size", "?"),
                "n_layers": config.get("n_layer", "?"),
                "n_heads": config.get("n_head", "?"),
                "hidden_dim": config.get("n_embd", "?"),
                "block_size": config.get("block_size", "?"),
            }
            matrix.append(entry)

        # Add latest eval metrics from EVAL_LATEST.json
        eval_data = _load_json_safe(EVAL_DIR / "EVAL_LATEST.json")
        if eval_data:
            params = eval_data.get("parameters", {})
            matrix.append({
                "version": f"{eval_data.get('version', '?')} (latest eval)",
                "parameters_millions": params.get("millions", 0),
                "gold_samples": eval_data.get("gold", {}).get("n", 0),
                "gates": eval_data.get("gates", {}),
            })

        # Add SFT metadata
        sft_data = _load_json_safe(MODELS_DIR / "SFT_LATEST.json")
        if sft_data:
            matrix.append({
                "version": "SFT Latest",
                "sft_metadata": sft_data,
            })

        return matrix


benchmark_matrix = BenchmarkMatrix()
