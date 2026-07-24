"""Machine Health Monitor for KrushiVerseAI Factory (Sprint 1.1).

Tracks real-time GPU VRAM, system RAM, CPU, disk, and temperature telemetry,
writing updates every 5 seconds to `factory/state/health.json`.
"""

from __future__ import annotations

import json
import logging
import os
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
LOG_DIR = FACTORY_DIR / "logs"

STATE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

HEALTH_JSON = STATE_DIR / "health.json"
HEALTH_LOG = LOG_DIR / "health.log"

logger = logging.getLogger("HealthMonitor")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.FileHandler(HEALTH_LOG, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)


class HealthMonitor:
    """Monitors system resources (GPU VRAM, CUDA, RAM, CPU, Disk) for factory tasks."""

    def __init__(self, target_vram_budget_mb: int = 3600) -> None:
        self.target_vram_budget_mb = target_vram_budget_mb

    @staticmethod
    def get_gpu_telemetry() -> dict[str, Any]:
        """Fetches real-time CUDA GPU metrics using PyTorch and pynvml if present."""
        telemetry: dict[str, Any] = {
            "cuda_available": False,
            "device_name": "N/A",
            "vram_total_mb": 0,
            "vram_used_mb": 0,
            "vram_free_mb": 0,
            "vram_pct": 0.0,
            "temp_c": None,
            "gpu_util": None,
            "power_w": None,
        }

        try:
            import torch
            if torch.cuda.is_available():
                telemetry["cuda_available"] = True
                telemetry["device_name"] = torch.cuda.get_device_name(0)
                free_b, total_b = torch.cuda.mem_get_info()
                total_mb = int(total_b / (1024 * 1024))
                free_mb = int(free_b / (1024 * 1024))
                # PyTorch caching often makes free≈0 while reserved << total.
                # Prefer process reserved/allocated for training risk decisions.
                reserved_mb = int(torch.cuda.memory_reserved() / (1024 * 1024))
                allocated_mb = int(torch.cuda.memory_allocated() / (1024 * 1024))
                driver_used_mb = max(0, total_mb - free_mb)
                # Risk signal: max of process reserved and driver used, but never
                # force full-card when process only holds ~2–3GB.
                used_mb = max(allocated_mb, reserved_mb)
                if used_mb < 256 and driver_used_mb > 0:
                    used_mb = driver_used_mb
                # Cap absurd full-card reports when process reserved is lower
                if reserved_mb > 0 and driver_used_mb >= total_mb - 32:
                    used_mb = max(reserved_mb, allocated_mb)
                pct = round((used_mb / total_mb) * 100, 2) if total_mb > 0 else 0.0

                telemetry["vram_total_mb"] = total_mb
                telemetry["vram_used_mb"] = used_mb
                telemetry["vram_free_mb"] = free_mb
                telemetry["vram_reserved_mb"] = reserved_mb
                telemetry["vram_allocated_mb"] = allocated_mb
                telemetry["vram_driver_used_mb"] = driver_used_mb
                telemetry["vram_pct"] = pct
        except Exception as err:
            logger.warning(f"Error querying torch.cuda memory: {err}")

        try:
            import pynvml
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            util = pynvml.nvmlDeviceGetUtilizationRates(handle).gpu
            power = round(pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0, 1)

            telemetry["temp_c"] = temp
            telemetry["gpu_util"] = util
            telemetry["power_w"] = power
            pynvml.nvmlShutdown()
        except Exception:
            # Fallback when pynvml is unavailable or NVML is disabled
            pass

        return telemetry

    @staticmethod
    def get_system_telemetry() -> dict[str, Any]:
        """Fetches CPU, system RAM, and disk utilization via psutil."""
        telemetry: dict[str, Any] = {
            "cpu_pct": 0.0,
            "ram_total_gb": 0.0,
            "ram_used_gb": 0.0,
            "ram_pct": 0.0,
            "disk_free_gb": 0.0,
        }
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage(str(REPO_ROOT))

            telemetry["cpu_pct"] = round(cpu, 1)
            telemetry["ram_total_gb"] = round(mem.total / (1024**3), 2)
            telemetry["ram_used_gb"] = round(mem.used / (1024**3), 2)
            telemetry["ram_pct"] = round(mem.percent, 1)
            telemetry["disk_free_gb"] = round(disk.free / (1024**3), 2)
        except Exception as err:
            logger.warning(f"Error querying psutil system metrics: {err}")

        return telemetry

    def collect_health(self) -> dict[str, Any]:
        """Gathers full health telemetry and evaluates overall status."""
        gpu = self.get_gpu_telemetry()
        sys_metrics = self.get_system_telemetry()

        vram_used = gpu["vram_used_mb"]
        is_safe = vram_used <= self.target_vram_budget_mb

        if vram_used > 3800:
            status = "CRITICAL"
        elif vram_used > self.target_vram_budget_mb:
            status = "WARNING"
        else:
            status = "HEALTHY"

        health = {
            "timestamp": utc_now(),
            "status": status,
            "vram_budget_safe": is_safe,
            "target_vram_budget_mb": self.target_vram_budget_mb,
            "gpu": gpu,
            "system": sys_metrics,
        }
        return health

    def update_state(self) -> dict[str, Any]:
        """Gathers metrics and writes atomically to `factory/state/health.json`."""
        health = self.collect_health()
        atomic_write_json(HEALTH_JSON, health)
        logger.info(
            f"Health status: {health['status']} | VRAM: {health['gpu']['vram_used_mb']}/{health['gpu']['vram_total_mb']} MB ({health['gpu']['vram_pct']}%) | RAM: {health['system']['ram_pct']}%"
        )
        return health


def get_current_health() -> dict[str, Any]:
    """Utility function to retrieve current health telemetry or read health.json."""
    if HEALTH_JSON.exists():
        try:
            return json.loads(HEALTH_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    monitor = HealthMonitor()
    return monitor.collect_health()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="KrushiVerseAI Health Monitor")
    parser.add_argument("--once", action="store_true", help="Run single telemetry update and exit")
    parser.add_argument("--interval", type=int, default=5, help="Loop update interval in seconds")
    args = parser.parse_args()

    monitor = HealthMonitor()

    if args.once:
        data = monitor.update_state()
        print(json.dumps(data, indent=2))
        sys.exit(0)

    print(f"Starting HealthMonitor loop (interval={args.interval}s)... Press Ctrl+C to stop.")
    try:
        while True:
            monitor.update_state()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("HealthMonitor stopped.")


if __name__ == "__main__":
    main()
