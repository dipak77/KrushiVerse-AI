"""
Neural Proxy Handler for AI Krushi Mitra (v2.0 - Circuit Breaker).
Lightweight (zero external dependencies) to preserve ultra-fast Firebase cold starts.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.request
import urllib.error
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# ─── 1. CIRCUIT BREAKER STATE ────────────────────────────────────────
_fail_count = 0
_last_fail_time = 0.0
_COOLDOWN_SEC = 60.0  # If inference fails 3 times, stop trying for 60 seconds
_MAX_FAILS = 3
_breaker_lock = threading.Lock()


def _breaker_can_execute() -> bool:
    """Thread-safe circuit-breaker check. Returns True if execution is allowed."""
    global _fail_count, _last_fail_time
    with _breaker_lock:
        if _fail_count >= _MAX_FAILS:
            if time.perf_counter() - _last_fail_time < _COOLDOWN_SEC:
                return False
            # Cooldown expired — reset
            _fail_count = 0
        return True


def _breaker_record_success() -> None:
    """Thread-safe reset on successful inference."""
    global _fail_count
    with _breaker_lock:
        _fail_count = 0


def _breaker_record_failure() -> None:
    """Thread-safe increment on failure / degenerate answer."""
    global _fail_count, _last_fail_time
    with _breaker_lock:
        _fail_count += 1
        _last_fail_time = time.perf_counter()

# ─── 2. QUALITY GATE (Degenerate Answer Detection) ───────────────────
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_ENG_WORD_RE = re.compile(r"\b[a-zA-Z]{4,}\b")

def _is_degenerate(text: str) -> bool:
    """Rejects collapsed / English filler generations from the 18M CPU decode."""
    if not text or len(text.strip()) < 15:
        return True
        
    t = text.strip().lower()
    bad_phrases = ("suitable", "elongated", "shoestring", "boron suitable", "category boron", "minerमाती", "all suitable")
    
    if sum(1 for w in bad_phrases if w in t) >= 2 or t.count("suitable") >= 3:
        return True
        
    dev_count = len(_DEVANAGARI_RE.findall(t))
    eng_words = len(_ENG_WORD_RE.findall(t))
    
    if eng_words >= 8 and dev_count < 20:
        return True
        
    return False

# ─── 3. MAIN PROXY ROUTER ────────────────────────────────────────────
def try_neural_inference(
    query: str, 
    intent: str, 
    raw_body: Dict[str, Any], 
    headers: Dict[str, Any],
    config: Any
) -> Optional[Dict[str, Any]]:
    """
    Routes to the 18M model. Returns formatted payload or None.
    Implements a Circuit Breaker to protect Firebase Edge from timeouts.
    """
    infer_url = getattr(config, "PYTHON_INFER_URL", "")
    internal_key = getattr(config, "INTERNAL_KEY", "")
    admin_secret = getattr(config, "ADMIN_SECRET", "")
    neural_default = getattr(config, "NEURAL_DEFAULT", False)
    
    if not infer_url or not internal_key or "changeme" in internal_key:
        return None

    force_infer = bool(raw_body.get("force_infer"))
    # Werkzeug headers are case-insensitive, but dict conversion requires lowercase check
    req_admin_secret = headers.get("X-Admin-Secret") or headers.get("x-admin-secret", "")
    is_admin = bool(admin_secret) and req_admin_secret == admin_secret
    
    if not force_infer and not neural_default:
        return None
    if intent not in ("agri", "scheme", "general") and not (force_infer and is_admin):
        return None

    # --- Circuit Breaker Check (thread-safe) ---
    if not _breaker_can_execute():
        logger.warning("[neural_proxy] Circuit open: Skipping inference due to recent failures.")
        return None

    # --- Build Request ---
    max_tokens = 200
    if raw_body.get("max_tokens"):
        try: max_tokens = max(64, min(384, int(raw_body.get("max_tokens"))))
        except Exception: pass
            
    payload = {"query": query, "max_tokens": max_tokens, "force_neural": True}
    if isinstance(raw_body.get("history"), list): 
        payload["history"] = raw_body["history"]

    req_data = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json", "X-Internal-Key": internal_key}
    http_req = urllib.request.Request(f"{infer_url}/infer", data=req_data, headers=req_headers, method="POST")

    # --- Execute with strict 8s timeout ---
    try:
        t0 = time.perf_counter()
        with urllib.request.urlopen(http_req, timeout=8.0) as resp:
            latency = int((time.perf_counter() - t0) * 1000)
            if resp.status != 200:
                raise ValueError(f"Bad status code: {resp.status}")
                
            body = json.loads(resp.read().decode("utf-8"))
            ans = body.get("answer") or body.get("premium", {}).get("direct_answer", "")
            
            # Quality Gate
            if _is_degenerate(ans):
                logger.warning(f"[neural_proxy] Degenerate answer rejected: {ans[:60]!r}...")
                _breaker_record_failure()
                return None
                
            # Success! Reset circuit breaker
            _breaker_record_success()
            
            # Inject metadata
            body.setdefault("neural_used", True)
            prem = body.setdefault("premium", {})
            meta = prem.setdefault("meta", {})
            meta["quality_gate"] = "passed"
            meta["latency_ms"] = latency
            meta["mode"] = "neural_krushi_infer"
            
            return body

    except Exception as e:
        logger.error(f"[neural_proxy] Inference failed/timeout: {e}")
        _breaker_record_failure()
        return None


# Backwards-compatible aliases for tests / external callers that expect these names
can_execute = _breaker_can_execute
record_success = _breaker_record_success
record_failure = _breaker_record_failure
