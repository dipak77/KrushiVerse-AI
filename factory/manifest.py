"""Checkpoint manifests, content hashes, and official artifact promotion (MWF Phase 2).

Layout:
  artifacts/models/kv-agri-18m/<version>/
    manifest.json
    base.pt          (optional copy/link)
    sft.pt           (optional copy)
    config.json
    eval.json        (optional)
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_ROOT = REPO_ROOT / "artifacts" / "models"
DEFAULT_FAMILY = "kv-agri-18m"


def file_sha256(path: Path | str, *, max_bytes: int | None = None) -> str | None:
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    h = hashlib.sha256()
    size = 0
    with open(p, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
            if max_bytes is not None and size >= max_bytes:
                break
    return h.hexdigest()


def quick_file_fingerprint(path: Path | str) -> dict[str, Any] | None:
    """Fast identity for large checkpoints (size + mtime + partial hash)."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    st = p.stat()
    # First 1MB + last 64KB if large — enough to catch wrong/truncated files
    h = hashlib.sha256()
    with open(p, "rb") as f:
        head = f.read(1024 * 1024)
        h.update(head)
        if st.st_size > 1024 * 1024 + 65536:
            f.seek(max(0, st.st_size - 65536))
            h.update(f.read(65536))
    return {
        "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/") if p.is_relative_to(REPO_ROOT) else str(p),
        "size_bytes": st.st_size,
        "mtime": int(st.st_mtime),
        "sha256_partial": h.hexdigest(),
    }


def hash_text_file(path: Path | str) -> str | None:
    p = Path(path)
    if not p.exists():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest()


def version_artifact_dir(version: str, *, family: str = DEFAULT_FAMILY) -> Path:
    return ARTIFACTS_ROOT / family / version


def write_checkpoint_manifest(
    checkpoint_path: Path | str,
    *,
    stage: str,
    version: str | None = None,
    model_family: str = DEFAULT_FAMILY,
    config_path: str | Path | None = None,
    tokenizer_path: str | Path | None = None,
    metrics: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> Path:
    """Write manifest.json next to a working checkpoint (and optionally under artifacts/)."""
    ckpt = Path(checkpoint_path)
    ckpt.parent.mkdir(parents=True, exist_ok=True)
    cfg = Path(config_path) if config_path else REPO_ROOT / "configs" / "config_v3_18M_pro.json"
    tok = Path(tokenizer_path) if tokenizer_path else (
        REPO_ROOT / "core" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model"
    )

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "model_family": model_family,
        "version": version,
        "stage": stage,
        "created_at": utc_now(),
        "checkpoint": quick_file_fingerprint(ckpt),
        "config": {
            "path": str(cfg.relative_to(REPO_ROOT)).replace("\\", "/") if cfg.exists() and cfg.is_relative_to(REPO_ROOT) else str(cfg),
            "sha256": hash_text_file(cfg),
            "exists": cfg.exists(),
        },
        "tokenizer": {
            "path": str(tok.relative_to(REPO_ROOT)).replace("\\", "/") if tok.exists() and tok.is_relative_to(REPO_ROOT) else str(tok),
            "sha256": hash_text_file(tok) if tok.exists() else None,
            "exists": tok.exists(),
        },
        "metrics": metrics or {},
        "builder": "factory",
        "library": "core",
    }
    if extra:
        payload["extra"] = extra

    # Sidecar next to checkpoint
    side = ckpt.with_suffix(ckpt.suffix + ".manifest.json")
    if ckpt.name.endswith(".pt"):
        side = ckpt.parent / f"{ckpt.stem}.manifest.json"
    atomic_write_json(side, payload)

    # Stage-level manifest in checkpoint dir
    stage_manifest = ckpt.parent / "manifest.json"
    atomic_write_json(stage_manifest, payload)
    return stage_manifest


def verify_config_tokenizer(
    *,
    config_path: str | Path | None = None,
    tokenizer_path: str | Path | None = None,
    expected_config_sha: str | None = None,
    expected_tokenizer_sha: str | None = None,
    require_exist: bool = True,
) -> dict[str, Any]:
    """Fail-closed checks for config/tokenizer presence and optional hash match."""
    cfg = Path(config_path) if config_path else REPO_ROOT / "configs" / "config_v3_18M_pro.json"
    tok = Path(tokenizer_path) if tokenizer_path else (
        REPO_ROOT / "core" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model"
    )
    errors: list[str] = []
    if require_exist and not cfg.exists():
        errors.append(f"config missing: {cfg}")
    if require_exist and not tok.exists():
        errors.append(f"tokenizer missing: {tok}")

    cfg_sha = hash_text_file(cfg) if cfg.exists() else None
    tok_sha = hash_text_file(tok) if tok.exists() else None
    if expected_config_sha and cfg_sha and cfg_sha != expected_config_sha:
        errors.append(f"config sha256 mismatch: got {cfg_sha[:12]}… want {expected_config_sha[:12]}…")
    if expected_tokenizer_sha and tok_sha and tok_sha != expected_tokenizer_sha:
        errors.append(f"tokenizer sha256 mismatch: got {tok_sha[:12]}… want {expected_tokenizer_sha[:12]}…")

    return {
        "ok": not errors,
        "errors": errors,
        "config_path": str(cfg),
        "config_sha256": cfg_sha,
        "tokenizer_path": str(tok),
        "tokenizer_sha256": tok_sha,
    }


def promote_to_artifacts(
    version: str,
    *,
    family: str = DEFAULT_FAMILY,
    sft_checkpoint: str | Path | None = None,
    base_checkpoint: str | Path | None = None,
    config_path: str | Path | None = None,
    copy_weights: bool = True,
    status: str = "candidate",
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Copy/register official release under artifacts/models/<family>/<version>/."""
    out = version_artifact_dir(version, family=family)
    out.mkdir(parents=True, exist_ok=True)

    sft = Path(sft_checkpoint) if sft_checkpoint else (
        REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
    )
    base = Path(base_checkpoint) if base_checkpoint else (
        REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro" / "checkpoint_latest.pt"
    )
    cfg = Path(config_path) if config_path else REPO_ROOT / "configs" / "config_v3_18M_pro.json"

    copied: list[str] = []
    sft_dest = out / "sft.pt"
    base_dest = out / "base.pt"
    if copy_weights and sft.exists() and sft.stat().st_size > 1000:
        shutil.copy2(sft, sft_dest)
        copied.append(str(sft_dest.relative_to(REPO_ROOT)).replace("\\", "/"))
    if copy_weights and base.exists() and base.stat().st_size > 1000:
        shutil.copy2(base, base_dest)
        copied.append(str(base_dest.relative_to(REPO_ROOT)).replace("\\", "/"))
    if cfg.exists():
        shutil.copy2(cfg, out / "config.json")
        copied.append(str((out / "config.json").relative_to(REPO_ROOT)).replace("\\", "/"))

    manifest = {
        "schema_version": "1.0",
        "model_family": family,
        "version": version,
        "status": status,
        "created_at": utc_now(),
        "stages": {
            "sft": quick_file_fingerprint(sft_dest if sft_dest.exists() else sft),
            "base": quick_file_fingerprint(base_dest if base_dest.exists() else base),
        },
        "config_sha256": hash_text_file(out / "config.json" if (out / "config.json").exists() else cfg),
        "metrics": metrics or {},
        "source": {
            "sft": str(sft.relative_to(REPO_ROOT)).replace("\\", "/") if sft.exists() and sft.is_relative_to(REPO_ROOT) else str(sft),
            "base": str(base.relative_to(REPO_ROOT)).replace("\\", "/") if base.exists() and base.is_relative_to(REPO_ROOT) else str(base),
        },
        "copied": copied,
        "builder": "factory",
    }
    atomic_write_json(out / "manifest.json", manifest)
    return {
        "ok": True,
        "artifact_dir": str(out.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest": str((out / "manifest.json").relative_to(REPO_ROOT)).replace("\\", "/"),
        "copied": copied,
        "version": version,
        "status": status,
    }
