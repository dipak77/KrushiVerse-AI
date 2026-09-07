"""Factory Risk Manager for KrushiVerseAI (Sprint 1.2).

Provides OOM prediction, dynamic risk level evaluation (LOW, MEDIUM, HIGH, CRITICAL),
automatic batch size adjustment actions, corrupt file quarantine, and zombie process cleanup.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.state import atomic_write_json, utc_now

FACTORY_DIR = REPO_ROOT / "factory"
STATE_DIR = FACTORY_DIR / "state"
QUARANTINE_DIR = REPO_ROOT / "data" / "lake" / "quarantine"
LOG_DIR = FACTORY_DIR / "logs"

STATE_DIR.mkdir(parents=True, exist_ok=True)
QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

RISK_JSON = STATE_DIR / "risk_status.json"
RISK_LOG = LOG_DIR / "risk.log"

logger = logging.getLogger("RiskManager")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.FileHandler(RISK_LOG, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)


def _pid_exists(pid: int) -> bool:
    try:
        import psutil
        return psutil.pid_exists(pid)
    except ImportError:
        pass
    import os
    if os.name == "nt":
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


class RiskManager:
    """Evaluates execution risk, predicts OOM, manages quarantine, and kills zombies."""

    def __init__(self, max_vram_mb: int = 3600, critical_vram_mb: int = 3850) -> None:
        self.max_vram_mb = max_vram_mb
        self.critical_vram_mb = critical_vram_mb

    @staticmethod
    def predict_vram_mb(
        params_count: int = 18120000,
        batch_size: int = 8,
        block_size: int = 1024,
        n_embd: int = 320,
        fp16: bool = True,
    ) -> float:
        """Predicts estimated VRAM usage in MB for PyTorch training/inference configuration.

        Parameters weight + gradients: params * bytes_per_param * 2
        Activation memory approx: batch_size * block_size * n_embd * 4 bytes per element
        """
        bytes_per_param = 2 if fp16 else 4
        param_mem_bytes = params_count * bytes_per_param * 2
        activation_bytes = batch_size * block_size * n_embd * 4

        # PyTorch workspace overhead (~500MB CUDA context)
        cuda_context_overhead_mb = 550.0

        est_mb = round((param_mem_bytes + activation_bytes) / (1024 * 1024) + cuda_context_overhead_mb, 2)
        return est_mb

    def evaluate_vram_risk(self, current_used_mb: float, est_task_mb: float | None = None) -> dict[str, Any]:
        """Evaluates risk severity level based on VRAM metrics.

        Levels:
        - LOW: <= 3200 MB
        - MEDIUM: 3201 MB - 3600 MB
        - HIGH: 3601 MB - 3850 MB (Triggers REDUCE_BATCH action)
        - CRITICAL: > 3850 MB (Triggers PAUSE action)
        """
        vram_to_check = max(current_used_mb, est_task_mb or 0.0)

        if vram_to_check > self.critical_vram_mb:
            level = "CRITICAL"
            recommended_action = "PAUSE"
            suggested_batch_size = 2
            suggested_grad_accum = 16
        elif vram_to_check > self.max_vram_mb:
            level = "HIGH"
            recommended_action = "REDUCE_BATCH"
            suggested_batch_size = 4
            suggested_grad_accum = 8
        elif vram_to_check > 3200:
            level = "MEDIUM"
            recommended_action = "MONITOR"
            suggested_batch_size = 8
            suggested_grad_accum = 4
        else:
            level = "LOW"
            recommended_action = "CONTINUE"
            suggested_batch_size = 8
            suggested_grad_accum = 4

        assessment = {
            "timestamp": utc_now(),
            "risk_level": level,
            "current_used_mb": current_used_mb,
            "est_task_mb": est_task_mb,
            "max_vram_budget_mb": self.max_vram_mb,
            "recommended_action": recommended_action,
            "suggested_batch_size": suggested_batch_size,
            "suggested_grad_accum": suggested_grad_accum,
        }

        atomic_write_json(RISK_JSON, assessment)
        if level in ("HIGH", "CRITICAL"):
            logger.warning(f"Risk evaluation [{level}]: VRAM={vram_to_check}MB | Action={recommended_action}")
        else:
            logger.info(f"Risk evaluation [{level}]: VRAM={vram_to_check}MB | Action={recommended_action}")

        return assessment

    @staticmethod
    def quarantine_corrupt_file(file_path: str | Path, reason: str = "Corrupt/Unparseable content") -> Path:
        """Moves corrupt or invalid data files to `data/lake/quarantine/` with metadata."""
        src = Path(file_path)
        if not src.exists():
            raise FileNotFoundError(f"File to quarantine does not exist: {src}")

        timestamp = int(time.time())
        dest_filename = f"{src.stem}_{timestamp}{src.suffix}"
        dest_path = QUARANTINE_DIR / dest_filename
        shutil.move(str(src), str(dest_path))

        meta_path = QUARANTINE_DIR / f"{src.stem}_{timestamp}_meta.json"
        meta_payload = {
            "original_path": str(src),
            "quarantined_at": utc_now(),
            "reason": reason,
            "size_bytes": dest_path.stat().st_size if dest_path.exists() else 0,
        }
        atomic_write_json(meta_path, meta_payload)
        logger.info(f"Quarantined corrupt file: {src} -> {dest_path} | Reason: {reason}")
        return dest_path

    @staticmethod
    def clean_zombie_processes(factory_dir: str | Path = FACTORY_DIR) -> dict[str, Any]:
        """Scans for stale `.tmp` files and dead process heartbeats in factory directory."""
        root = Path(factory_dir)
        zombies_removed = 0
        tmp_files_removed = 0

        # 1. Clean `.tmp` status files
        for tmp_file in root.glob(".STATUS.json.*.tmp"):
            try:
                tmp_file.unlink()
                tmp_files_removed += 1
            except Exception as err:
                logger.warning(f"Could not remove tmp status file {tmp_file}: {err}")

        # 2. Check heartbeats directory for dead PIDs
        heartbeat_dir = root / "heartbeats"
        if heartbeat_dir.exists():
            for hb_file in heartbeat_dir.glob("*.json"):
                try:
                    data = json.loads(hb_file.read_text(encoding="utf-8"))
                    pid = data.get("pid")
                    if isinstance(pid, int) and not _pid_exists(pid):
                        hb_file.unlink()
                        zombies_removed += 1
                except Exception:
                    pass

        result = {
            "timestamp": utc_now(),
            "tmp_files_removed": tmp_files_removed,
            "zombies_removed": zombies_removed,
        }
        logger.info(f"Zombie cleanup completed: {result}")
        return result


def main() -> None:
    rm = RiskManager()
    est = rm.predict_vram_mb(params_count=18120000, batch_size=8, block_size=1024, n_embd=320)
    print(f"Estimated 18M Pro VRAM: {est} MB")
    eval_result = rm.evaluate_vram_risk(current_used_mb=620, est_task_mb=est)
    print(json.dumps(eval_result, indent=2))


if __name__ == "__main__":
    main()
