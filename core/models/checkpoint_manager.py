"""
Model Checkpoint & Rollback Manager for Continual Learning Flywheel.

Tracks continual training iterations, facilitates automated or manual rollbacks
to the last certified 'golden' model checkpoint, and prunes stale artifacts.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.lake.atomic import atomic_write_json

logger = logging.getLogger("CheckpointManager")


class ModelCheckpointManager:
    """Manages model version checkpoints and failsafe rollbacks."""

    def __init__(self, registry_file: Optional[Path] = None, checkpoints_dir: Optional[Path] = None):
        self.registry_file = registry_file or (ROOT_DIR / "core" / "models" / "VERSION_REGISTRY.json")
        self.checkpoints_dir = checkpoints_dir or (ROOT_DIR / "core" / "models" / "checkpoints")
        self.checkpoints_dir.mkdir(parents=True, exist_ok=True)

    def load_registry(self) -> Dict[str, Any]:
        """Loads version registry data crash-safely."""
        if not self.registry_file.exists():
            return {"continual_versions": [], "last_good_continual_version": None}
        try:
            data = json.loads(self.registry_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception as exc:
            logger.warning("Failed to parse %s: %s", self.registry_file, exc)
        return {"continual_versions": [], "last_good_continual_version": None}

    def list_versions(self) -> List[Dict[str, Any]]:
        """Returns all recorded continual versions."""
        reg = self.load_registry()
        return reg.get("continual_versions", [])

    def get_last_good_version(self) -> Optional[str]:
        """Returns the identifier of the last safety-gated good version."""
        reg = self.load_registry()
        return reg.get("last_good_continual_version")

    def rollback(self, target_version: Optional[str] = None) -> Dict[str, Any]:
        """Rolls back the active model / dataset pointer to a verified good version.

        If target_version is None, rolls back to `last_good_continual_version`.
        """
        reg = self.load_registry()
        last_good = target_version or reg.get("last_good_continual_version")

        if not last_good:
            return {
                "status": "error",
                "message": "No certified last-good version found in registry. Rollback aborted.",
            }

        versions = reg.get("continual_versions", [])
        matched = [v for v in versions if v.get("version_id") == last_good]
        if not matched:
            return {
                "status": "error",
                "message": f"Version '{last_good}' not found in registry history.",
            }

        target_meta = matched[-1]
        dataset_path = target_meta.get("dataset")

        # Update active pointer
        reg["active_version"] = last_good
        reg["rollback_history"] = reg.get("rollback_history", [])
        reg["rollback_history"].append({
            "rolled_back_to": last_good,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "dataset": dataset_path,
        })

        atomic_write_json(self.registry_file, reg)
        logger.info("Successfully executed rollback to verified version %s", last_good)

        return {
            "status": "success",
            "rolled_back_to": last_good,
            "dataset_path": dataset_path,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
