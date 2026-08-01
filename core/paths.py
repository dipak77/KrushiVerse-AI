"""Artifact path conventions for the Mini data lake and factory outputs.

Rule: never train directly from raw/. Only versioned standard records
under training/validation/test (or datasets/versions/) may feed trainers.
"""

from __future__ import annotations

import os
from pathlib import Path

# Repository root (parent of mini/)
REPO_ROOT = Path(__file__).resolve().parent.parent

# Core ML root (library only — factory is the autonomous builder)
CORE_ROOT = REPO_ROOT / "core"
MINI_ROOT = CORE_ROOT  # backward-compatible alias after mini→core rename
FACTORY_ROOT = REPO_ROOT / "factory"
CONFIGS_DIR = REPO_ROOT / "configs"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
MODEL_REGISTRY_PATH = FACTORY_ROOT / "registry" / "MODEL_REGISTRY.json"
# Canonical model family (single line for continuous learning) — Phase 0 lock
MODEL_FAMILY = "kv-agri-18m"
CANONICAL_CONFIG = CONFIGS_DIR / "config_v3_18M_pro.json"
CANONICAL_BUILDER = "factory"
CANONICAL_ARCHITECTURE = "MiniLMPro"
# Legacy lines under core/models — do not train new production weights here
FROZEN_LEGACY_MODEL_LINES = (
    "v0.3-instruct",
    "v0.4-agri-qa",
    "v0.5-quant",
    "v0.5-reasoning-lite",
    "v0.6-base",
    "v2-12M-fixed",
)

# Data lake (Phase 3)
LAKE_ROOT = REPO_ROOT / "data" / "lake"
LAKE_RAW = LAKE_ROOT / "raw"
LAKE_PROCESSED = LAKE_ROOT / "processed"
LAKE_TRAINING = LAKE_ROOT / "training"
LAKE_VALIDATION = LAKE_ROOT / "validation"
LAKE_TEST = LAKE_ROOT / "test"
LAKE_QUARANTINE = LAKE_ROOT / "quarantine"

# Domain folders under raw/processed
LAKE_DOMAINS = (
    "weather",
    "soil",
    "crop",
    "market",
    "government",
    "disease",
    "pest",
    "fertilizer",
    "irrigation",
    "finance",
    "machinery",
    "images",
    "seed",  # bootstrap seed from existing platform KB
    "general",
)

# Factory artifact roots under core/
MODELS_DIR = CORE_ROOT / "models"
TOKENIZER_DIR = CORE_ROOT / "tokenizer"
DATASETS_DIR = CORE_ROOT / "datasets"
EVAL_DIR = CORE_ROOT / "eval"
INFERENCE_DIR = CORE_ROOT / "inference"
ORCHESTRATOR_DIR = CORE_ROOT / "orchestrator"
TAXONOMY_DIR = CORE_ROOT / "taxonomy"
SERVE_DIR = CORE_ROOT / "serve"
EVENTS_LOG = ORCHESTRATOR_DIR / "events.jsonl"
RUNS_DIR = CORE_ROOT / "runs"

SCHEMA_VERSION = "1.0"


def ensure_lake_layout() -> list[Path]:
    """Create the data lake directory tree. Returns paths created or existing."""
    created: list[Path] = []
    roots = [
        LAKE_ROOT,
        LAKE_RAW,
        LAKE_PROCESSED,
        LAKE_TRAINING,
        LAKE_VALIDATION,
        LAKE_TEST,
        LAKE_QUARANTINE,
        MODELS_DIR,
        TOKENIZER_DIR,
        DATASETS_DIR,
        EVAL_DIR,
        INFERENCE_DIR,
        RUNS_DIR,
        TAXONOMY_DIR,
    ]
    for p in roots:
        p.mkdir(parents=True, exist_ok=True)
        created.append(p)

    for domain in LAKE_DOMAINS:
        for base in (LAKE_RAW, LAKE_PROCESSED):
            d = base / domain
            d.mkdir(parents=True, exist_ok=True)
            created.append(d)
            gitkeep = d / ".gitkeep"
            if not gitkeep.exists():
                gitkeep.write_text("", encoding="utf-8")

    for split in (LAKE_TRAINING, LAKE_VALIDATION, LAKE_TEST, LAKE_QUARANTINE):
        gk = split / ".gitkeep"
        if not gk.exists():
            gk.write_text("", encoding="utf-8")

    return created


def run_dir(run_id: str) -> Path:
    """Per-run artifact directory under mini/runs/{run_id}/."""
    p = RUNS_DIR / run_id
    p.mkdir(parents=True, exist_ok=True)
    return p


def relative_to_repo(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)
