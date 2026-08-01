"""Phase 7 Wave E — optional alert hooks for FAILED stages and gate failures.

Config (env):
  MWF_ALERT_WEBHOOK_URL   HTTPS webhook (Slack/Discord/generic JSON POST)
  MWF_ALERTS_ENABLED      "1" / "true" to enable (default off unless URL set)
  MWF_ALERT_DRY_RUN       "1" → never POST, only record payload under factory/state

Alerts are best-effort: never raise into the worker path.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

FACTORY_ROOT = Path(__file__).resolve().parent
ALERT_LOG = FACTORY_ROOT / "state" / "alerts_latest.json"


def alerts_enabled() -> bool:
    flag = (os.environ.get("MWF_ALERTS_ENABLED") or "").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return False
    if flag in ("1", "true", "yes", "on"):
        return True
    # auto-enable when webhook configured
    return bool((os.environ.get("MWF_ALERT_WEBHOOK_URL") or "").strip())


def alert_dry_run() -> bool:
    return (os.environ.get("MWF_ALERT_DRY_RUN") or "").strip().lower() in ("1", "true", "yes", "on")


def webhook_url() -> str | None:
    url = (os.environ.get("MWF_ALERT_WEBHOOK_URL") or "").strip()
    return url or None


def _severity_for(status: str | None, error_code: str | None = None) -> str:
    st = (status or "").upper()
    code = (error_code or "").upper()
    if "GATE" in code or st == "BLOCKED":
        return "warning"
    if st in ("FAILED", "CANCELLED"):
        return "critical"
    return "info"


def build_alert_payload(
    *,
    event: str,
    run_id: str | None = None,
    task_id: str | None = None,
    status: str | None = None,
    message: str = "",
    error_code: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "source": "mwf-factory",
        "event": event,
        "severity": _severity_for(status, error_code),
        "ts": utc_now(),
        "run_id": run_id,
        "task_id": task_id,
        "status": status,
        "error_code": error_code,
        "message": (message or "")[:2000],
        "model_family": "kv-agri-18m",
        "extra": extra or {},
    }


def send_webhook(payload: dict[str, Any], *, url: str | None = None, timeout: float = 5.0) -> dict[str, Any]:
    """POST JSON to webhook. Returns result dict; does not raise."""
    target = url or webhook_url()
    dry = alert_dry_run() or not target
    result: dict[str, Any] = {
        "ok": False,
        "dry_run": dry,
        "url_set": bool(target),
        "ts": utc_now(),
        "payload": payload,
    }
    if dry:
        result["ok"] = True
        result["message"] = "dry_run — not sent"
        _persist(result)
        return result

    try:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            target,  # type: ignore[arg-type]
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "mwf-factory-alerts/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result["ok"] = 200 <= int(resp.status) < 300
            result["http_status"] = int(resp.status)
            result["message"] = "sent"
    except urllib.error.HTTPError as exc:
        result["ok"] = False
        result["http_status"] = int(exc.code)
        result["message"] = f"http_error: {exc}"
    except Exception as exc:
        result["ok"] = False
        result["message"] = f"send_failed: {exc}"
    _persist(result)
    return result


def _persist(result: dict[str, Any]) -> None:
    try:
        ALERT_LOG.parent.mkdir(parents=True, exist_ok=True)
        # strip large nested payload for disk if needed
        atomic_write_json(ALERT_LOG, result)
    except Exception:
        pass


def notify_stage_event(
    *,
    run_id: str | None,
    task_id: str,
    status: str,
    message: str = "",
    error_code: str | None = None,
    worker: str | None = None,
    dry_run_worker: bool = False,
) -> dict[str, Any] | None:
    """Fire alert on FAILED / BLOCKED / gate-related failures. Best-effort."""
    if not alerts_enabled() and not alert_dry_run():
        return None
    st = (status or "").upper()
    code = (error_code or "").upper()
    interesting = st in ("FAILED", "BLOCKED") or "GATE" in code or task_id in ("gate", "compare_to_prod", "promote")
    if not interesting:
        return None
    # Don't spam dry-run worker failures unless explicitly dry-run alerts
    if dry_run_worker and not alert_dry_run() and not os.environ.get("MWF_ALERT_ON_DRY_RUN"):
        return None

    event = "stage_failed"
    if st == "BLOCKED":
        event = "stage_blocked"
    if "GATE" in code or task_id == "gate":
        event = "gate_failed"

    payload = build_alert_payload(
        event=event,
        run_id=run_id,
        task_id=task_id,
        status=status,
        message=message,
        error_code=error_code,
        extra={"worker": worker},
    )
    return send_webhook(payload)


def notify_run_terminal(
    *,
    run_id: str,
    status: str,
    summary: dict[str, Any] | None = None,
    message: str = "",
) -> dict[str, Any] | None:
    """Alert when a whole run ends FAILED (or CANCELLED if configured)."""
    if not alerts_enabled() and not alert_dry_run():
        return None
    st = (status or "").upper()
    if st not in ("FAILED", "CANCELLED"):
        return None
    payload = build_alert_payload(
        event="run_failed" if st == "FAILED" else "run_cancelled",
        run_id=run_id,
        status=status,
        message=message or f"Run {run_id} → {status}",
        extra={"summary": summary or {}},
    )
    return send_webhook(payload)


def smoke_alert_dry_run() -> dict[str, Any]:
    """Deterministic smoke path: force dry-run send of a sample failure."""
    os.environ.setdefault("MWF_ALERT_DRY_RUN", "1")
    payload = build_alert_payload(
        event="stage_failed",
        run_id="run-smoke-alert",
        task_id="gate",
        status="FAILED",
        message="smoke gate fail",
        error_code="GATE_SMOKE",
    )
    return send_webhook(payload)
