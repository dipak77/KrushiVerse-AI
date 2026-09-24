"""Langfuse AI observability for KrushiVerse-AI (Python SDK v4).

Single choke point for all Langfuse tracing: FastAPI handlers, the LangGraph
runner (via CallbackHandler), local model generations, and feedback scores.

Prod-grace guarantees:
- Zero-config safe: every public helper is a no-op (never raises, never
  blocks) when the SDK is missing or credentials are absent.
- Data minimization: trace inputs are PII-scrubbed and truncated; farm/user
  identifiers travel as Langfuse user/session attributes, not prompt text.
- Async export: the v4 SDK batches in the background; ``flush()`` is only
  needed in scripts/tests.
"""

from __future__ import annotations

import logging
import os
from contextlib import ExitStack, contextmanager
from typing import Any, Dict, Iterator, List, Optional

logger = logging.getLogger("LangfuseTracer")

SDK_VERSION = "4.15.2"
INPUT_CHAR_LIMIT = 2000

_client: Any = None
_client_failed: Optional[str] = None


def _scrub(text: Any, limit: int = INPUT_CHAR_LIMIT) -> Any:
    if not isinstance(text, str):
        return text
    try:
        from core.gateway.decg.gap_tracker import scrub_pii

        text = scrub_pii(text)
    except Exception:
        pass
    if len(text) > limit:
        text = text[:limit] + "…[truncated]"
    return text


def _scrub_meta(meta: Any) -> Any:
    if isinstance(meta, dict):
        return {k: _scrub_meta(v) for k, v in meta.items()}
    if isinstance(meta, (list, tuple)):
        return [_scrub_meta(v) for v in meta]
    return _scrub(meta, limit=500)


def is_enabled() -> bool:
    """True only when tracing can actually emit (SDK + credentials present)."""
    if os.environ.get("LANGFUSE_ENABLED", "").strip().lower() in ("0", "false", "no", "off"):
        return False
    try:
        import langfuse  # noqa: F401
    except Exception:
        return False
    return bool(
        os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")
    )


def get_client() -> Any:
    """Lazy singleton Langfuse client, or None when disabled/unavailable."""
    global _client, _client_failed
    if _client is not None:
        return _client
    if _client_failed is not None or not is_enabled():
        return None
    try:
        from langfuse import Langfuse

        kwargs: Dict[str, Any] = {}
        sample_rate = os.environ.get("LANGFUSE_SAMPLE_RATE", "").strip()
        if sample_rate:
            kwargs["sample_rate"] = float(sample_rate)
        environment = os.environ.get("LANGFUSE_ENVIRONMENT", "").strip()
        if environment:
            kwargs["environment"] = environment
        _client = Langfuse(**kwargs)
        return _client
    except Exception as exc:
        _client_failed = str(exc)
        logger.warning("Langfuse client init failed (tracing disabled): %s", exc)
        return None


class _NoOpObservation:
    """Drop-in stub so instrumented code needs no enabled-checks."""

    def update(self, *args: Any, **kwargs: Any) -> None:
        return None

    def end(self, *args: Any, **kwargs: Any) -> None:
        return None

    def __enter__(self) -> "_NoOpObservation":
        return self

    def __exit__(self, *args: Any) -> bool:
        return False


_NOOP = _NoOpObservation()


def _enter_observation(
    stack: ExitStack,
    client: Any,
    *,
    name: str,
    as_type: str,
    input: Any = None,
    metadata: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
    version: Optional[str] = None,
    model: Optional[str] = None,
    trace_name: Optional[str] = None,
) -> Any:
    """Enter observation + trace-attribute propagation on the stack.

    Trace-level attributes (user/session/tags/name) use the official
    ``propagate_attributes`` context — they are NOT kwargs of
    ``start_as_current_observation`` in SDK v4.
    """
    from langfuse import propagate_attributes

    kwargs: Dict[str, Any] = {"name": name, "as_type": as_type}
    if input is not None:
        kwargs["input"] = _scrub(input)
    if metadata:
        kwargs["metadata"] = _scrub_meta(metadata)
    if version:
        kwargs["version"] = str(version)
    if model:
        kwargs["model"] = str(model)
    span = stack.enter_context(client.start_as_current_observation(**kwargs))
    stack.enter_context(
        propagate_attributes(
            user_id=str(user_id) if user_id else None,
            session_id=str(session_id) if session_id else None,
            tags=[str(t) for t in tags] if tags else None,
            trace_name=str(trace_name or name),
        )
    )
    return span


@contextmanager
def trace_span(
    name: str,
    *,
    input: Any = None,
    metadata: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
    version: Optional[str] = None,
) -> Iterator[Any]:
    """Context manager yielding a span (or no-op). Never raises."""
    client = get_client()
    if client is None:
        try:
            yield _NOOP
        except Exception:
            pass
        return
    try:
        with ExitStack() as stack:
            span = _enter_observation(
                stack,
                client,
                name=name,
                as_type="span",
                input=input,
                metadata=metadata,
                user_id=user_id,
                session_id=session_id,
                tags=tags,
                version=version,
                trace_name=name,
            )
            yield span
    except Exception as exc:
        logger.debug("Langfuse span '%s' failed: %s", name, exc)
        try:
            yield _NOOP
        except Exception:
            pass


@contextmanager
def trace_generation(
    name: str,
    *,
    model: Optional[str] = None,
    input: Any = None,
    metadata: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Iterator[Any]:
    """Context manager yielding a generation observation (or no-op)."""
    client = get_client()
    if client is None:
        try:
            yield _NOOP
        except Exception:
            pass
        return
    try:
        with ExitStack() as stack:
            gen = _enter_observation(
                stack,
                client,
                name=name,
                as_type="generation",
                input=input,
                metadata=metadata,
                user_id=user_id,
                session_id=session_id,
                tags=tags,
                model=model,
            )
            yield gen
    except Exception as exc:
        logger.debug("Langfuse generation '%s' failed: %s", name, exc)
        try:
            yield _NOOP
        except Exception:
            pass


def current_trace_id() -> Optional[str]:
    try:
        client = get_client()
        if client is None:
            return None
        return client.get_current_trace_id()
    except Exception:
        return None


def trace_url(trace_id: Optional[str]) -> Optional[str]:
    if not trace_id:
        return None
    try:
        client = get_client()
        if client is None:
            return None
        return client.get_trace_url(str(trace_id))
    except Exception:
        return None


def score_trace(
    trace_id: Optional[str],
    name: str,
    value: Any,
    *,
    comment: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """Attach a score to a trace. Returns False when skipped/failed."""
    if not trace_id:
        return False
    try:
        client = get_client()
        if client is None:
            return False
        client.create_score(
            name=name,
            value=value,
            trace_id=str(trace_id),
            comment=_scrub(comment, limit=1000) if comment else None,
            metadata=_scrub_meta(metadata) if metadata else None,
        )
        return True
    except Exception as exc:
        logger.debug("Langfuse score '%s' failed: %s", name, exc)
        return False


def langchain_callbacks(extra_tags: Optional[List[str]] = None) -> List[Any]:
    """Langfuse CallbackHandler for LangGraph/LangChain runs, or []."""
    try:
        if get_client() is None:
            return []
        from langfuse.langchain import CallbackHandler

        return [CallbackHandler()]
    except Exception as exc:
        logger.debug("Langfuse CallbackHandler unavailable: %s", exc)
        return []


def flush() -> None:
    try:
        client = get_client()
        if client is not None:
            client.flush()
    except Exception as exc:
        logger.debug("Langfuse flush failed: %s", exc)


def status() -> Dict[str, Any]:
    """Honest configuration status (no network calls, safe for health checks)."""
    try:
        import langfuse as _lf

        sdk_version = getattr(_lf, "__version__", "unknown")
    except Exception:
        sdk_version = "missing"
    host = (
        os.environ.get("LANGFUSE_BASE_URL")
        or os.environ.get("LANGFUSE_HOST")
        or None
    )
    return {
        "enabled": is_enabled(),
        "sdk": "langfuse",
        "sdk_version": sdk_version,
        "pinned_sdk_version": SDK_VERSION,
        "host": host,
        "environment": os.environ.get("LANGFUSE_ENVIRONMENT") or None,
        "sample_rate": os.environ.get("LANGFUSE_SAMPLE_RATE") or "1.0",
        "client_initialized": _client is not None,
        "init_error": _client_failed,
    }
