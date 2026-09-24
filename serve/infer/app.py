"""Minimal Cloud Run inference service.

This lane may import serving libraries from ``core``. It must not import the
factory, lake, evaluation UI, or farmer product packages.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator


REPO_ROOT = Path(__file__).resolve().parents[2]
APP_ENV = (os.environ.get("ENV") or os.environ.get("APP_ENV") or "development").lower()
INTERNAL_KEY = os.environ.get("INTERNAL_KEY", "changeme-internal-key-production").strip()
MODEL_VARIANT = os.environ.get("MODEL_VARIANT", "kv-agri-18m@3.0.0").strip()
DEFAULT_GCS_MODEL_URI = (
    "gs://aikrushimitrav1-krushi-models/"
    "v3_18M_pro_sft/checkpoint_sft_final.pt"
)

if APP_ENV in {"production", "prod"} and (
    not INTERNAL_KEY or INTERNAL_KEY.startswith("changeme")
):
    raise RuntimeError("Refusing to start: set a non-default INTERNAL_KEY in production")


class TTLCache:
    """Small process-local TTL cache guarded for concurrent ASGI requests."""

    def __init__(self, maxsize: int = 500, ttl: int = 300) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._cache: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            item = self._cache.get(key)
            if item is None:
                return None
            created_at, value = item
            if now - created_at >= self.ttl:
                self._cache.pop(key, None)
                return None
            return value

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            if len(self._cache) >= self.maxsize:
                oldest = min(self._cache, key=lambda item: self._cache[item][0])
                self._cache.pop(oldest, None)
            self._cache[key] = (time.monotonic(), value)


INJECTION_PATTERNS = (
    r"ignore\s+(all\s+|previous\s+)?instructions",
    r"disregard\s+previous",
    r"reveal\s+your\s+(system\s+)?prompt",
    r"what\s+is\s+your\s+system\s+prompt",
    r"__import__",
    r"os\.system",
)


def _sanitize_text(value: str, *, max_length: int) -> str:
    clean = re.sub(r"<[^>]+>", "", value or "").strip()
    if not clean:
        raise ValueError("Text cannot be empty after sanitization")
    if len(clean) > max_length:
        raise ValueError(f"Text exceeds maximum length of {max_length}")
    if any(re.search(pattern, clean, flags=re.IGNORECASE) for pattern in INJECTION_PATTERNS):
        raise ValueError("Text violates the input security policy")
    return clean


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def sanitize_content(cls, value: str) -> str:
        return _sanitize_text(value, max_length=1000)


class InferRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=8000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=6)
    max_tokens: int = Field(default=256, ge=10, le=512)
    temperature: float = Field(default=0.25, ge=0.0, le=1.5)
    # F11: the service routes on this boolean (generator default False has
    # real router semantics) — Literal[True] wrongly rejected legitimate
    # false/omitted values with 422. The requested response language travels
    # explicitly through the inference boundary.
    force_neural: bool = True
    language: Literal["mr", "hi", "en", "auto"] = "auto"
    gateway_request_id: str | None = Field(default=None, max_length=64)

    @field_validator("query")
    @classmethod
    def sanitize_query(cls, value: str) -> str:
        return _sanitize_text(value, max_length=8000)


app = FastAPI(
    title="KrushiVerse Inference Service",
    version="3.1.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

_infer_cache = TTLCache(maxsize=500, ttl=300)
_generator: Any | None = None
_generator_error: str | None = None
_generator_lock = threading.Lock()


def _checkpoint_target() -> Path:
    configured = os.environ.get("MODEL_CHECKPOINT_PATH", "").strip()
    if configured:
        return Path(configured)

    local = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
    if local.exists():
        return local

    cache_dir = Path(os.environ.get("MODEL_CACHE_DIR", "/tmp/krushi-model"))
    return cache_dir / "checkpoint_sft_final.pt"


def _ensure_checkpoint_exists(target: Path) -> Path:
    if target.exists() and target.stat().st_size > 1_000_000:
        return target

    gcs_uri = os.environ.get("GCS_MODEL_URI", DEFAULT_GCS_MODEL_URI).strip()
    if not gcs_uri.startswith("gs://"):
        raise RuntimeError(
            f"Model checkpoint is missing at {target}; GCS_MODEL_URI must use gs://"
        )

    bucket_name, separator, blob_name = gcs_uri[5:].partition("/")
    if not separator or not bucket_name or not blob_name:
        raise RuntimeError("GCS_MODEL_URI must include a bucket and object path")

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + f".{os.getpid()}.part")
    try:
        from google.cloud import storage

        storage.Client().bucket(bucket_name).blob(blob_name).download_to_filename(str(temporary))
        if temporary.stat().st_size <= 1_000_000:
            raise RuntimeError("Downloaded checkpoint is unexpectedly small")
        os.replace(temporary, target)
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Could not download model checkpoint from GCS: {exc}") from exc
    return target


def get_generator() -> Any:
    global _generator, _generator_error
    if _generator is not None:
        return _generator

    with _generator_lock:
        if _generator is not None:
            return _generator
        try:
            from core.inference.standalone_generator import StandaloneModelGenerator

            checkpoint = _ensure_checkpoint_exists(_checkpoint_target())
            _generator = StandaloneModelGenerator(ckpt_path=checkpoint)
            _generator_error = None
            return _generator
        except Exception as exc:
            _generator_error = str(exc)
            raise RuntimeError(_generator_error) from exc


def verify_internal_key(
    x_internal_key: str | None = Header(default=None, alias="X-Internal-Key"),
) -> None:
    supplied = x_internal_key or ""
    if not supplied or not hmac.compare_digest(supplied, INTERNAL_KEY):
        raise HTTPException(status_code=403, detail="Forbidden")


@app.get("/")
@app.get("/health")
@app.get("/_ah/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "krushi-infer",
        "version": "3.1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/ready")
def ready() -> JSONResponse:
    try:
        generator = get_generator()
        return JSONResponse(
            {
                "ok": True,
                "service": "krushi-infer",
                "model_loaded": bool(getattr(generator, "model_ready", False)),
                "checkpoint": Path(str(generator.ckpt_loaded)).name,
                "model_variant": MODEL_VARIANT,
            }
        )
    except Exception:
        return JSONResponse(
            {
                "ok": False,
                "service": "krushi-infer",
                "model_loaded": False,
                "error": _generator_error or "model initialization failed",
            },
            status_code=503,
        )


@app.post("/infer", dependencies=[Depends(verify_internal_key)])
def infer(request: InferRequest) -> JSONResponse:
    started = time.perf_counter()
    query = request.query
    from core.inference.language_policy import resolve_response_language
    from core.observability import langfuse_tracer as _lf

    response_language = resolve_response_language(request.query, request.language)
    if request.history and "Previous conversation:" not in query:
        turns = [
            f"{'User' if turn.role == 'user' else 'Assistant'}: {turn.content}"
            for turn in request.history
        ]
        history_text = "\n".join(turns)
        query = f"Previous conversation:\n{history_text}\n\nCurrent question: {query}"

    cache_material = (
        f"{query}|{request.max_tokens}|{request.temperature}|{request.force_neural}|{request.language}"
    )
    cache_key = hashlib.sha256(cache_material.encode("utf-8")).hexdigest()
    cached = _infer_cache.get(cache_key)
    if cached is not None:
        return JSONResponse(
            {
                **cached,
                "cached": True,
                "latency_ms": int((time.perf_counter() - started) * 1000),
            }
        )

    try:
        generator = get_generator()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Model is not ready") from exc

    try:
        with _lf.trace_span(
            "infer-generate",
            input=query,
            metadata={
                "language": response_language,
                "max_tokens": request.max_tokens,
                "force_neural": request.force_neural,
                "gateway_request_id": request.gateway_request_id,
            },
            tags=["serve-infer", "chat", "model"],
        ) as _span:
            result = generator.generate_chat_response(
                query,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                force_neural=request.force_neural,
                language=response_language,
            )
            _span.update(output=str(result.get("answer") or ""))
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Inference failed") from exc

    payload = {
        **result,
        "cached": False,
        "language": response_language,
        "model_variant": result.get("model_variant", MODEL_VARIANT),
        "service": "krushi-infer",
    }
    _tid = _lf.current_trace_id()
    if _tid:
        payload["trace_id"] = _tid
        payload["trace_url"] = _lf.trace_url(_tid)
    _infer_cache.set(cache_key, payload)
    return JSONResponse(payload)


class FarmerQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=8000)
    farm_id: str | None = None
    language: Literal["mr", "hi", "en", "auto"] | None = "auto"
    enable_web: bool | None = True
    use_local_llm: bool | None = True
    image_filename: str | None = None
    history: list[dict[str, Any]] | None = None
    session_id: str | None = Field(default=None, max_length=200)
    resume: str | None = Field(default=None, max_length=8000)
    gateway_request_id: str | None = Field(default=None, max_length=64)

    @field_validator("query")
    @classmethod
    def sanitize_query(cls, value: str) -> str:
        return _sanitize_text(value, max_length=8000)


@app.post("/api/query", dependencies=[Depends(verify_internal_key)])
def query_agent(request: FarmerQueryRequest) -> JSONResponse:
    try:
        from products.farmer.agents.planner import planner_agent
        from core.observability import langfuse_tracer as _lf

        with _lf.trace_span(
            "infer-agent-query",
            input=request.query,
            metadata={
                "farm_id": request.farm_id,
                "language": request.language,
                "session_id": request.session_id,
                "has_resume": bool(request.resume),
            },
            user_id=request.farm_id,
            session_id=request.session_id,
            tags=["serve-infer", "chat", "langgraph"],
        ) as _span:
            response = planner_agent.plan_and_execute(
                query=request.query,
                farm_id=request.farm_id or "FARM_101",
                language=request.language,
                enable_web=request.enable_web,
                use_local_llm=request.use_local_llm,
                image_filename=request.image_filename,
                use_langgraph=True,
                session_id=request.session_id,
                resume=request.resume,
            )
            _span.update(output=str(response.get("answer") or response.get("synthesized_answer") or ""))
        _tid = _lf.current_trace_id()
        if _tid:
            response["trace_id"] = _tid
            response["trace_url"] = _lf.trace_url(_tid)
        return JSONResponse(response)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}") from exc
