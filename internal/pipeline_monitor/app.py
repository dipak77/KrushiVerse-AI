"""APP 3: Model Build Pipeline Monitor & Control Application.

Provides real-time pipeline status from factory/STATUS.json,
log streaming, GPU health telemetry, and pipeline control endpoints.
"""

from __future__ import annotations

from fastapi import FastAPI

from apps.pipeline_monitor_app.stage_tracker import stage_tracker
from apps.pipeline_monitor_app.log_inspector import log_inspector
from apps.pipeline_monitor_app.pipeline_runner import pipeline_runner

app = FastAPI(
    title="KrushiVerse-AI | App 3: Model Build Pipeline Monitor",
    description="Internal pipeline tracker, real-time stage monitor, log inspector, and hardware safety controls.",
    version="10.2.0",
)


@app.get("/")
def read_root():
    return {
        "app": "App 3: Model Build Pipeline Monitor",
        "status": "online",
    }


@app.get("/api/pipeline/status")
def get_pipeline_status():
    """Real-time pipeline stage progress from factory/STATUS.json."""
    return stage_tracker.get_status()


@app.get("/api/pipeline/logs")
def get_recent_logs(file: str = "status.log", lines: int = 50):
    """Stream recent lines from a factory log file."""
    logs = log_inspector.read_recent_logs(log_name=file, lines=lines)
    return {"log_file": file, "line_count": len(logs), "logs": logs}


@app.get("/api/pipeline/logs/list")
def list_available_logs():
    """List all available factory log files."""
    return {"logs": log_inspector.list_available_logs()}


@app.post("/api/pipeline/start")
def start_pipeline(dry_run: bool = True):
    """Launch the autonomous model build pipeline."""
    return pipeline_runner.run_pipeline(dry_run=dry_run)


@app.get("/api/pipeline/health")
def get_hardware_health():
    """Real GPU/VRAM/RAM health telemetry from factory/health_monitor."""
    try:
        from factory.health_monitor import HealthMonitor
        monitor = HealthMonitor()
        return {
            "status": "ok",
            "gpu": monitor.get_gpu_telemetry(),
            "system": monitor.get_system_telemetry(),
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
