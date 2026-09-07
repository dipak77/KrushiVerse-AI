"""Model version registry for the single kv-agri-18m family.

Canonical design (MWF Phase 1):
- factory/ = only autonomous builder
- core/    = shared libraries
- registry = official release pointer (production / canary / candidates)

Usage:
  python -m factory.registry status
  python -m factory.registry resolve --stage sft
  python -m factory.registry promote --version 3.0.0
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.manifest import file_sha256
from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REGISTRY_PATH = Path(__file__).resolve().parent / "MODEL_REGISTRY.json"
DEFAULT_FAMILY = "kv-agri-18m"

__all__ = [
    "DEFAULT_FAMILY",
    "REGISTRY_PATH",
    "get_version_entry",
    "load_registry",
    "production_version",
    "promote",
    "register_version",
    "resolve_checkpoint",
    "resolve_production_sft",
    "save_registry",
    "status_report",
]


def _default_registry() -> dict[str, Any]:
    """Bootstrap registry pointing at existing factory v3 18M Pro checkpoints."""
    return {
        "schema_version": "1.0",
        "model_family": DEFAULT_FAMILY,
        "architecture": "MiniLMPro",
        "description": (
            "Single model family for KrushiVerse autonomous stage-wise training. "
            "Factory is the only builder; core is shared library; this registry is "
            "the official production pointer."
        ),
        "production": "3.0.0",
        "canary": None,
        "updated_at": utc_now(),
        "policy": {
            "builder": "factory",
            "library": "core",
            "continuous_learning": "lora_sft_preferred",
            "rag_refresh_independent": True,
            "legacy_lines_frozen": [
                "v0.3-instruct",
                "v0.4-agri-qa",
                "v0.5-quant",
                "v0.6-base",
                "v2-12M-fixed",
            ],
        },
        "versions": {
            "3.0.0": {
                "status": "production",
                "parent_version": None,
                "created_at": "2026-07-31T15:26:40Z",
                "registered_at": utc_now(),
                "config_path": "configs/config_v3_18M_pro.json",
                "tokenizer": {
                    "id": "tok-8k-unigram@v3-gold",
                    "path": "core/tokenizer/v3-8k-gold/tok_8k_unigram.model",
                    "vocab_size": 8192,
                },
                "stages": {
                    "base": {
                        "checkpoint": "factory/checkpoints/v3_18M_pro/checkpoint_latest.pt",
                        "alt": [
                            "factory/checkpoints/v3_18M_pro/checkpoint_main.pt",
                            "factory/checkpoints/v3_18M_pro/checkpoint_early_stop.pt",
                        ],
                    },
                    "sft": {
                        "checkpoint": "factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt",
                        "alt": [
                            "factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_main.pt",
                        ],
                    },
                    "quant": {
                        "checkpoint": None,
                        "note": "Phase 2: populate after quant_v3 stage",
                    },
                },
                "metrics": {
                    "pretrain_summary": "factory/checkpoints/v3_18M_pro/pretrain_summary.json",
                    "sft_summary": "factory/checkpoints/v3_18M_pro_sft/sft_summary.json",
                    "approx_params": 18120000,
                },
                "serve": {
                    "engine": "standalone_minilm_pro",
                    "default_stage": "sft",
                    "model_variant": "kv-agri-18m@3.0.0",
                },
                "notes": (
                    "Seeded from factory v3 18M Pro pretrain+SFT checkpoints. "
                    "Legacy core/models/v0.x lines are frozen archives."
                ),
            }
        },
    }


def load_registry(*, create_if_missing: bool = True) -> dict[str, Any]:
    path = REGISTRY_PATH
    if not path.exists():
        if not create_if_missing:
            raise FileNotFoundError(f"Model registry missing: {path}")
        payload = _default_registry()
        atomic_write_json(path, payload)
        return payload
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "versions" not in data:
        raise ValueError(f"Invalid model registry: {path}")
    return data


def save_registry(payload: dict[str, Any]) -> Path:
    payload = dict(payload)
    payload["updated_at"] = utc_now()
    atomic_write_json(REGISTRY_PATH, payload)
    return REGISTRY_PATH


def production_version(reg: dict[str, Any] | None = None) -> str:
    reg = reg or load_registry()
    ver = reg.get("production")
    if not ver:
        raise RuntimeError("Registry has no production version set")
    return str(ver)


def get_version_entry(version: str | None = None, *, reg: dict[str, Any] | None = None) -> dict[str, Any]:
    reg = reg or load_registry()
    ver = version or production_version(reg)
    key = str(ver).strip()
    if key in ("production", "latest", "auto", DEFAULT_FAMILY, "v3", "v3-18m", "v3-18m-pro", "18m"):
        key = production_version(reg)
    if "@" in key:
        key = key.split("@", 1)[1]
    if key.startswith("v") and len(key) > 1 and key[1].isdigit() and key.count(".") >= 2:
        key = key[1:]
    versions = reg.get("versions") or {}
    if key not in versions:
        raise KeyError(f"Unknown model version '{ver}' (resolved '{key}'). Known: {sorted(versions)}")
    entry = dict(versions[key])
    entry["version"] = key
    entry["model_family"] = reg.get("model_family", DEFAULT_FAMILY)
    return entry


def _first_existing(paths: list[str | Path]) -> Path | None:
    for raw in paths:
        if not raw:
            continue
        p = Path(raw)
        if not p.is_absolute():
            p = REPO_ROOT / p
        if p.exists() and p.stat().st_size > 1000:
            return p
    return None


def resolve_checkpoint(
    *,
    version: str | None = None,
    stage: str = "sft",
    reg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve an on-disk checkpoint for serve/train continuation."""
    reg = reg or load_registry()
    entry = get_version_entry(version, reg=reg)
    stage_key = (stage or "sft").lower()
    stages = entry.get("stages") or {}
    stage_info = stages.get(stage_key) or stages.get("sft") or stages.get("base") or {}
    candidates: list[str | Path] = []
    if isinstance(stage_info, dict):
        if stage_info.get("checkpoint"):
            candidates.append(stage_info["checkpoint"])
        for alt in stage_info.get("alt") or []:
            candidates.append(alt)
    if stage_key != "base" and isinstance(stages.get("base"), dict):
        base = stages["base"]
        if base.get("checkpoint"):
            candidates.append(base["checkpoint"])
        for alt in base.get("alt") or []:
            candidates.append(alt)

    path = _first_existing(candidates)
    config_path = entry.get("config_path") or "configs/config_v3_18M_pro.json"
    cfg = REPO_ROOT / config_path if not Path(config_path).is_absolute() else Path(config_path)
    tok = (entry.get("tokenizer") or {}).get("path")
    tok_path = REPO_ROOT / tok if tok and not Path(tok).is_absolute() else (Path(tok) if tok else None)

    return {
        "ok": path is not None,
        "model_family": entry.get("model_family", DEFAULT_FAMILY),
        "version": entry["version"],
        "status": entry.get("status"),
        "stage": stage_key,
        "checkpoint": str(path) if path else None,
        "checkpoint_repo_relative": (
            str(path.relative_to(REPO_ROOT)).replace("\\", "/") if path else None
        ),
        "config_path": str(cfg) if cfg.exists() else config_path,
        "tokenizer_path": (
            str(tok_path) if tok_path and tok_path.exists() else (str(tok_path) if tok_path else None)
        ),
        "engine": (entry.get("serve") or {}).get("engine") or "standalone_minilm_pro",
        "model_variant": (entry.get("serve") or {}).get("model_variant")
        or f"{entry.get('model_family', DEFAULT_FAMILY)}@{entry['version']}",
        "entry": entry,
    }


def resolve_production_sft() -> dict[str, Any]:
    return resolve_checkpoint(version="production", stage="sft")


def promote(version: str, *, force: bool = False) -> dict[str, Any]:
    """Mark a registered version as production (canary cleared)."""
    reg = load_registry()
    entry = get_version_entry(version, reg=reg)
    ver = entry["version"]
    if entry.get("status") not in ("candidate", "canary", "production") and not force:
        raise RuntimeError(
            f"Version {ver} status={entry.get('status')!r} cannot promote without force "
            "(expected candidate|canary|production)"
        )
    prev = reg.get("production")
    versions = reg.setdefault("versions", {})
    if prev and prev in versions and prev != ver:
        if versions[prev].get("status") == "production":
            versions[prev]["status"] = "retired"
            versions[prev]["retired_at"] = utc_now()
    versions[ver]["status"] = "production"
    versions[ver]["promoted_at"] = utc_now()
    reg["production"] = ver
    reg["canary"] = None
    save_registry(reg)
    return {"ok": True, "production": ver, "previous": prev, "registry": str(REGISTRY_PATH)}


def register_version(
    version: str,
    *,
    parent_version: str | None = None,
    sft_checkpoint: str | None = None,
    base_checkpoint: str | None = None,
    config_path: str = "configs/config_v3_18M_pro.json",
    status: str = "candidate",
    notes: str = "",
    lineage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Register a new version entry (does not auto-promote)."""
    reg = load_registry()
    versions = reg.setdefault("versions", {})
    tok_default = {
        "id": "tok-8k-unigram@v3-gold",
        "path": "core/tokenizer/v3-8k-gold/tok_8k_unigram.model",
        "vocab_size": 8192,
    }
    try:
        tok_default = get_version_entry(reg=reg).get("tokenizer") or tok_default
    except Exception:
        pass
    entry = {
        "status": status,
        "parent_version": parent_version or reg.get("production"),
        "created_at": utc_now(),
        "registered_at": utc_now(),
        "config_path": config_path,
        "tokenizer": tok_default,
        "stages": {
            "base": {
                "checkpoint": base_checkpoint
                or "factory/checkpoints/v3_18M_pro/checkpoint_latest.pt",
            },
            "sft": {
                "checkpoint": sft_checkpoint
                or "factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt",
            },
            "quant": {"checkpoint": None},
        },
        "serve": {
            "engine": "standalone_minilm_pro",
            "default_stage": "sft",
            "model_variant": f"{reg.get('model_family', DEFAULT_FAMILY)}@{version}",
        },
        "notes": notes or f"Registered by factory.registry at {utc_now()}",
    }
    if lineage:
        # Promotion later compares this immutable training lineage with the
        # evaluation record and the bytes currently on disk.
        entry["lineage"] = dict(lineage)
    # R2: bind the registered artifact identity at registration time so the
    # promote policy can verify a comparison measured THIS file, not a path.
    try:
        _p = Path(entry["stages"]["sft"]["checkpoint"])
        if not _p.is_absolute():
            _p = REPO_ROOT / _p
        _d = file_sha256(_p) if _p.exists() else None
        if _d:
            entry["stages"]["sft"]["checkpoint_sha256"] = "sha256:" + _d
            expected = str((lineage or {}).get("candidate_sha256") or "").removeprefix("sha256:")
            if expected and expected != _d:
                raise RuntimeError("candidate checkpoint changed after its training manifest was written")
    except Exception:
        pass
    versions[version] = entry
    save_registry(reg)
    return {"ok": True, "version": version, "status": status, "registry": str(REGISTRY_PATH)}


def status_report() -> dict[str, Any]:
    reg = load_registry()
    prod = resolve_checkpoint(version="production", stage="sft", reg=reg)
    base = resolve_checkpoint(version="production", stage="base", reg=reg)
    return {
        "model_family": reg.get("model_family"),
        "production": reg.get("production"),
        "canary": reg.get("canary"),
        "updated_at": reg.get("updated_at"),
        "policy": reg.get("policy"),
        "production_sft": {
            "ok": prod.get("ok"),
            "checkpoint": prod.get("checkpoint_repo_relative") or prod.get("checkpoint"),
            "config_path": prod.get("config_path"),
            "model_variant": prod.get("model_variant"),
        },
        "production_base": {
            "ok": base.get("ok"),
            "checkpoint": base.get("checkpoint_repo_relative") or base.get("checkpoint"),
        },
        "versions": {
            ver: {
                "status": meta.get("status"),
                "parent_version": meta.get("parent_version"),
                "model_variant": (meta.get("serve") or {}).get("model_variant"),
            }
            for ver, meta in (reg.get("versions") or {}).items()
        },
        "registry_path": str(REGISTRY_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
    }
