KrushiVerse core/models — library + frozen archives (MWF Phase 0)
================================================================

CANONICAL production model family
  Family:        kv-agri-18m
  Architecture:  v3_18M_pro.py  (MiniLMPro GQA)
  Builder:       factory/  (ONLY autonomous trainer)
  Registry:      factory/registry/MODEL_REGISTRY.json
  Config:        configs/config_v3_18M_pro.json
  Checkpoints:   factory/checkpoints/v3_18M_pro*

This directory holds:
  - Shared architecture + train helper libraries
  - FROZEN legacy version folders (v0.3 … v0.6) — archive / tests only

Do NOT train new production versions into v0.x folders.
See: FROZEN_LEGACY.md, ../LIBRARY.md, docs/plans/MWF_DECISION_LOCK.md
