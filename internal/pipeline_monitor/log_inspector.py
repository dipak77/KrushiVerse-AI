"""Live Log Streamer & Failure Inspector (App 3 Component).

Reads and tails log files from factory runs using mini.paths for
canonical path resolution.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FACTORY_DIR = REPO_ROOT / "factory"
LOG_DIR = FACTORY_DIR / "logs"

# Known log files in factory/ and factory/logs/
LOG_FILES = {
    "status.log": LOG_DIR / "status.log" if (LOG_DIR / "status.log").exists() else FACTORY_DIR / "status.log",
    "planner.log": LOG_DIR / "planner.log" if (LOG_DIR / "planner.log").exists() else FACTORY_DIR / "planner.log",
    "monitor.log": LOG_DIR / "monitor.log" if (LOG_DIR / "monitor.log").exists() else FACTORY_DIR / "monitor.log",
    "monitor-error.log": LOG_DIR / "monitor-error.log" if (LOG_DIR / "monitor-error.log").exists() else FACTORY_DIR / "monitor-error.log",
    "planner-error.log": LOG_DIR / "planner-error.log" if (LOG_DIR / "planner-error.log").exists() else FACTORY_DIR / "planner-error.log",
    "status-error.log": LOG_DIR / "status-error.log" if (LOG_DIR / "status-error.log").exists() else FACTORY_DIR / "status-error.log",
}


class LogInspector:
    """Reads recent factory log lines for real-time monitoring."""

    def list_available_logs(self) -> list[dict]:
        """List all available log files with sizes."""
        result = []
        for name, path in LOG_FILES.items():
            result.append({
                "name": name,
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
            })
        return result

    def read_recent_logs(self, log_name: str = "status.log", lines: int = 50) -> List[str]:
        """Read the last N lines from a factory log file."""
        log_path = LOG_FILES.get(log_name)
        if log_path is None:
            # Allow direct path for custom log files
            log_path = FACTORY_DIR / log_name

        if not log_path.exists():
            return [f"Log file '{log_name}' not found at {log_path}"]

        try:
            with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                all_lines = f.readlines()
                return [line.rstrip() for line in all_lines[-lines:]]
        except Exception as e:
            return [f"Error reading {log_name}: {e}"]


log_inspector = LogInspector()
