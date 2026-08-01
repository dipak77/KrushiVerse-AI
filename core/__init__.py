"""KrushiVerseAI core — shared ML libraries (model, tokenizer, lake, eval, inference).

MWF Phase 0 lock:
- This package is the **library layer only**.
- Autonomous training / version DAG lives in `factory/`.
- Canonical family: `kv-agri-18m` (see `core.paths.MODEL_FAMILY`).
- Legacy `models/v0.x` lines are frozen (see `models/FROZEN_LEGACY.md`).
"""

__version__ = "3.0.0"
__sprint__ = "MWF-P0"
__feature_phase__ = "mwf-phase0-decision-lock"
