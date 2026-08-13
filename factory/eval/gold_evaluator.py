"""Gold SFT Benchmark Evaluator (App 2 Component).

Reads real evaluation results from mini/eval/EVAL_LATEST.json and
mini/models/SFT_LATEST.json for live metrics.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from core.paths import EVAL_DIR, MODELS_DIR


def _load_json_safe(path: Path) -> Dict[str, Any]:
    """Load a JSON file, return empty dict on failure."""
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


class GoldEvaluator:
    """Reads real evaluation results from the mini eval harness."""

    def __init__(self):
        self.eval_latest_path = EVAL_DIR / "EVAL_LATEST.json"
        self.sft_latest_path = MODELS_DIR / "SFT_LATEST.json"

    def get_latest_eval(self) -> Dict[str, Any]:
        """Load and summarize the latest evaluation run."""
        raw = _load_json_safe(self.eval_latest_path)
        if not raw:
            return {"status": "no_eval_found", "message": "EVAL_LATEST.json not found"}

        gold = raw.get("gold", {})
        qa_agg = gold.get("qa_aggregate", {})
        probes = raw.get("probes", {})
        gates = raw.get("gates", {})
        params = raw.get("parameters", {})
        config = raw.get("config", {})
        load_info = raw.get("load", {})

        return {
            "status": "ok",
            "model_version": raw.get("version", "unknown"),
            "model_dir": load_info.get("model_dir", ""),
            "model_loaded": load_info.get("loaded", False),
            "parameters_millions": params.get("millions", 0),
            "architecture": {
                "vocab_size": config.get("vocab_size"),
                "n_layers": config.get("n_layer"),
                "n_heads": config.get("n_head"),
                "hidden_dim": config.get("n_embd"),
                "block_size": config.get("block_size"),
            },
            "gold_eval": {
                "total_samples": gold.get("n", 0),
                "categories": gold.get("by_category", {}),
                "avg_keyword_hit": qa_agg.get("avg_keyword_hit", 0),
                "avg_token_f1": qa_agg.get("avg_token_f1", 0),
                "avg_rouge_l": qa_agg.get("avg_rouge_l", 0),
                "avg_latency_ms": qa_agg.get("avg_latency_ms", 0),
            },
            "probes": {
                "total_probes": probes.get("total", 0),
                "hallucination_caught": probes.get("hallucination_caught", 0),
                "aggregate": probes.get("aggregate", {}),
            },
            "gates": gates,
            "loss_ppl": raw.get("loss_ppl", {}),
        }

    def get_sft_latest(self) -> Dict[str, Any]:
        """Load latest SFT training metadata."""
        return _load_json_safe(self.sft_latest_path)


gold_evaluator = GoldEvaluator()
