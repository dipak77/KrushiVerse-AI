"""Super Worker Orchestrator (Continuous Learning Loop).

Executes the 5-Stage Smart Chunk Cycle:
1. Targeted Gap Fill (Truth PDFs)
2. Super Quality Gate (8-Gate Filter)
3. Train Chunk (1500 Steps)
4. Thermal Cooldown (5 mins)
5. Gap Evaluation

Designed for hardware safety on RTX 2050 (4GB) with dynamic auto-tuning.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import torch
except ImportError:
    pass

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.health_monitor import HealthMonitor
from factory.state import atomic_write_json, utc_now

STATE_DIR = REPO_ROOT / "factory" / "state"
LOG_DIR = REPO_ROOT / "factory" / "logs"
TARGET_PLAN_PATH = STATE_DIR / "next_target_plan.json"
SUPER_WORKER_LOG = LOG_DIR / "super_worker.log"

STATE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(SUPER_WORKER_LOG, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("SuperWorker")


class SuperWorker:
    def __init__(self, chunk_steps: int = 1500, sleep_seconds: int = 300) -> None:
        self.chunk_steps = chunk_steps
        self.sleep_seconds = sleep_seconds
        self.python_exe = sys.executable
        self.health = HealthMonitor(target_vram_budget_mb=3600)

    def _clear_vram(self) -> None:
        """Force PyTorch garbage collection and CUDA cache clear."""
        if 'torch' in sys.modules and torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
            logger.info("Cleared PyTorch CUDA VRAM.")

    def run_targeted_gap_fill(self) -> bool:
        """Stage 1 & 2: Truth PDF extraction and 8-Gate Quality filter."""
        logger.info("--- STAGE 1 & 2: Targeted Gap Fill (Truth-PDFs & Quality) ---")
        targets = []
        if TARGET_PLAN_PATH.exists():
            try:
                targets = json.loads(TARGET_PLAN_PATH.read_text(encoding="utf-8")).get("missing_categories", [])
            except Exception as e:
                logger.warning(f"Could not read target plan: {e}")
        
        target_str = ",".join(targets) if targets else "general_agronomy"
        logger.info(f"Targeting gaps: {target_str}")
        
        # Invoke the truth synthesizer
        cmd = [self.python_exe, "-m", "factory.truth_synthesizer", "--targets", target_str]
        try:
            proc = subprocess.run(cmd, cwd=str(REPO_ROOT), check=False)
            if proc.returncode != 0:
                logger.error("Truth Synthesizer failed. Aborting chunk cycle.")
                return False
            return True
        except Exception as e:
            logger.error(f"Error running truth synthesizer: {e}")
            return False

    def run_train_chunk(self) -> bool:
        """Stage 3: High-speed 1500-step training chunk."""
        logger.info(f"--- STAGE 3: Train Chunk ({self.chunk_steps} steps) ---")
        
        # Dynamic Auto-Tuning: Profile VRAM before launching
        telemetry = self.health.get_gpu_telemetry()
        batch_size, grad_accum = 8, 4 # Defaults for RTX 2050
        if telemetry.get("vram_driver_used_mb", 0) > 1000:
            logger.warning("High base VRAM detected before training. Auto-tuning to smaller batch.")
            batch_size, grad_accum = 4, 8

        cmd = [
            self.python_exe, "-u", "-m", "factory.pretrain_18M_pro",
            "--config", "configs/config_v3_18M_pro.json",
            "--chunk-steps", str(self.chunk_steps),
            "--batch", str(batch_size),
            "--grad-accum", str(grad_accum),
            "--eval-every", "500"
        ]
        
        logger.info(f"Executing: {' '.join(cmd)}")
        try:
            proc = subprocess.run(cmd, cwd=str(REPO_ROOT), check=False)
            if proc.returncode != 0:
                logger.error(f"Training chunk failed with exit code {proc.returncode}.")
                return False
            return True
        except Exception as e:
            logger.error(f"Error running training chunk: {e}")
            return False

    def run_thermal_cooldown(self) -> None:
        """Stage 4: Mandatory PyTorch suspension and hardware sleep."""
        logger.info(f"--- STAGE 4: Thermal Cooldown ({self.sleep_seconds} seconds) ---")
        self._clear_vram()
        logger.info("System sleeping to dissipate GPU heat...")
        time.sleep(self.sleep_seconds)
        logger.info("Thermal cooldown complete. System nominal.")

    def run_gap_evaluation(self) -> bool:
        """Stage 5: Benchmark missing categories to guide the next chunk."""
        logger.info("--- STAGE 5: Gap Evaluation ---")
        cmd = [self.python_exe, "-m", "factory.gap_evaluator"]
        try:
            proc = subprocess.run(cmd, cwd=str(REPO_ROOT), check=False)
            if proc.returncode != 0:
                logger.error("Gap Evaluator encountered an error.")
                return False
            return True
        except Exception as e:
            logger.error(f"Error running Gap Evaluator: {e}")
            return False

    def execute_smart_chunk_cycle(self) -> None:
        """Execute one complete micro-lifecycle."""
        start_time = datetime.now()
        logger.info(f"Starting Smart Chunk Cycle at {start_time.isoformat()}")
        
        if not self.run_targeted_gap_fill():
            return
            
        if not self.run_train_chunk():
            return
            
        self.run_thermal_cooldown()
        
        self.run_gap_evaluation()
        
        duration = datetime.now() - start_time
        logger.info(f"Smart Chunk Cycle completed successfully in {duration}.")

def main() -> int:
    worker = SuperWorker(chunk_steps=1500, sleep_seconds=300)
    worker.execute_smart_chunk_cycle()
    return 0

if __name__ == "__main__":
    sys.exit(main())
