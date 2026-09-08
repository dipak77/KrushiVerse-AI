"""
Execution Runner & Tagged-Union Lifecycle for KrushiVerse-AI LangGraph.

Guarantees:
1. Tagged-Union outcome contract: COMPLETED | INTERRUPTED | DEGRADED | ERROR.
2. In LangGraph 1.2.11, Pregel suppresses top-level GraphInterrupt; pause is detected via
   result channels (__interrupt__) and app.get_state(config).
3. Command(resume=...) protocol for multi-turn human-in-the-loop (HITL) resumption.
4. Dict-like interface on GraphOutcome for backwards-compatible test assertion.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4
from pydantic import BaseModel, Field

from langgraph.types import Command
from langgraph.errors import GraphInterrupt

from core.agents.langgraph_orchestrator.checkpointer import (
    CheckpointerFactory,
    SessionIdentityMismatchError,
    make_thread_id,
    verify_session_identity,
)
from core.agents.langgraph_orchestrator.state import (
    AgriState,
    GraphPrincipal,
    RequestOptions,
)

logger = logging.getLogger("AgriGraphRunner")


class GraphOutcome(BaseModel):
    """Tagged-union result from graph execution."""
    model_config = {"extra": "allow"}

    kind: Literal["COMPLETED", "INTERRUPTED", "ERROR", "DEGRADED"]
    thread_id: str
    state: dict = Field(default_factory=dict)
    interrupt_payload: Optional[dict] = None
    error_code: Optional[str] = None

    # Dict-like compatibility interface
    def __getitem__(self, item: str) -> Any:
        if item in self.__dict__:
            return getattr(self, item)
        return self.state[item]

    def get(self, key: str, default: Any = None) -> Any:
        if hasattr(self, key) and getattr(self, key) is not None:
            return getattr(self, key)
        return self.state.get(key, default)

    def __contains__(self, key: str) -> bool:
        return key in self.__dict__ or key in self.state

    def keys(self):
        return set(self.__dict__.keys()) | set(self.state.keys())

    def values(self):
        merged = dict(self.state)
        merged.update(self.__dict__)
        return merged.values()

    def items(self):
        merged = dict(self.state)
        merged.update(self.__dict__)
        return merged.items()


def _interrupt_payload_from_obj(obj: Any) -> Optional[dict]:
    """Normalizes Interrupt / tuple / dict into standard {question, type, raw}."""
    if obj is None:
        return None
    if isinstance(obj, dict) and (obj.get("question") or obj.get("value") or obj.get("type")):
        return {
            "question": obj.get("question") or obj.get("value"),
            "type": obj.get("type"),
            "raw": obj,
        }
    data = getattr(obj, "value", None) or getattr(obj, "data", None) or obj
    if isinstance(data, (list, tuple)) and data:
        return _interrupt_payload_from_obj(data[0])
    if isinstance(data, dict):
        return {
            "question": data.get("question") or data.get("value"),
            "type": data.get("type"),
            "raw": data,
        }
    return {"question": str(data), "raw": data}


def detect_interrupt(app: Any, config: Dict[str, Any], invoke_result: Any) -> Optional[dict]:
    """
    Detects if the graph paused on an interrupt() node in LangGraph 1.2.11.
    Checks:
      1. invoke_result['__interrupt__'] if present.
      2. app.get_state(config).tasks[*].interrupts.
      3. snapshot.next non-empty with pending_clarification.
    """
    if isinstance(invoke_result, dict) and invoke_result.get("__interrupt__"):
        return _interrupt_payload_from_obj(invoke_result["__interrupt__"])

    try:
        snap = app.get_state(config)
    except Exception as err:
        logger.debug("get_state failed during detect_interrupt: %s", err)
        snap = None

    if snap is None:
        return None

    for task in getattr(snap, "tasks", ()) or ():
        ints = getattr(task, "interrupts", None) or ()
        if ints:
            return _interrupt_payload_from_obj(ints)

    values = getattr(snap, "values", None) or {}
    if getattr(snap, "next", None) and values.get("pending_clarification"):
        return {
            "question": values.get("clarification_prompt"),
            "type": (values.get("pending_clarification") or {}).get("clarification_type"),
            "raw": values.get("pending_clarification"),
        }

    return None


async def run_agri_graph(
    query: str,
    *,
    principal: Optional[GraphPrincipal] = None,
    session_id: Optional[str] = None,
    language: Optional[str] = None,
    farm_profile: Optional[Dict[str, Any]] = None,
    farmer_id: Optional[str] = None,
    tenant_id: str = "default",
    run_timeout_sec: float = 20.0,
    options: Optional[Any] = None,
    resume: Optional[str] = None,
    new_turn: bool = False,
    image_bytes: Optional[bytes] = None,
    checkpointer: Optional[Any] = None,
    app: Optional[Any] = None,
) -> GraphOutcome:
    """
    Asynchronously executes a turn on the AgriStateGraph.
    Returns a typed GraphOutcome.
    """
    from core.agents.langgraph_orchestrator.graph import get_agri_graph_app

    # 1. Resolve Principal & Thread ID
    f_id = principal.farmer_id if principal else (farmer_id or (farm_profile.get("farm_id") if farm_profile else "FARM_101"))
    s_id = principal.session_id if principal else (session_id or f"sess_{uuid4().hex[:8]}")
    t_id = principal.tenant_id if principal else tenant_id
    thread_id = make_thread_id(t_id, f_id, s_id)

    config = {
        "configurable": {
            "thread_id": thread_id,
        },
        "recursion_limit": 25,
    }

    # 2. Compile or retrieve graph app
    compiled_app = app or get_agri_graph_app(checkpointer=checkpointer)

    # 3. Security: Check Session Identity
    try:
        prev_snapshot = compiled_app.get_state(config)
        prev_values = getattr(prev_snapshot, "values", None) or {}
        if prev_values:
            verify_session_identity(prev_values, requested_farmer_id=f_id, requested_tenant_id=t_id)
    except SessionIdentityMismatchError:
        raise
    except Exception as e:
        logger.debug("Identity verification inspection skipped: %s", e)

    # 4. Normalize RequestOptions
    now_m = time.monotonic()
    deadline_m = now_m + run_timeout_sec
    req_opts: Dict[str, Any] = {}
    if isinstance(options, dict):
        req_opts = dict(options)
    elif hasattr(options, "model_dump"):
        req_opts = options.model_dump()

    if "deadline_monotonic" not in req_opts or req_opts["deadline_monotonic"] is None:
        req_opts["deadline_monotonic"] = deadline_m
    if image_bytes is not None:
        req_opts["image_bytes"] = image_bytes

    # 5. Build Initial State Payload
    # Note: Durable keys persist; ephemeral keys will be reset by node_turn_reset.
    profile = farm_profile if farm_profile is not None else {"farm_id": f_id, "known": False}

    payload: Dict[str, Any] = {
        "session_id": s_id,
        "tenant_id": t_id,
        "farmer_id": f_id,
        "farm_profile": profile,
        "raw_query": query,
        "language": language or "mr",
        "options": req_opts,
        "image_bytes_present": image_bytes is not None,
    }

    t_start = time.perf_counter()

    # 6. Execute Graph with Timeout
    try:
        if resume is not None:
            final = await asyncio.wait_for(
                compiled_app.ainvoke(Command(resume=resume), config=config),
                timeout=run_timeout_sec,
            )
        else:
            final = await asyncio.wait_for(
                compiled_app.ainvoke(payload, config=config),
                timeout=run_timeout_sec,
            )
    except asyncio.TimeoutError:
        logger.error("LangGraph execution timed out after %.2fs", run_timeout_sec)
        dur = round((time.perf_counter() - t_start) * 1000, 2)
        fallback_ans = "विनंती वेळेत पूर्ण होऊ शकली नाही (वेळ मर्यादा संपली). कृपया पुन्हा प्रयत्न करा." if language == "mr" else "अनुरोध समय सीमा में पूर्ण नहीं हो सका। कृपया पुनः प्रयास करें।"
        err_state = {
            "session_id": s_id,
            "final_answer": fallback_ans,
            "execution_status": "ERROR",
            "grounded": False,
            "latency_ms": dur,
            "safety_violations": [{"code": "EXECUTION_TIMEOUT", "severity": "HIGH"}],
        }
        return GraphOutcome(kind="ERROR", thread_id=thread_id, state=err_state, error_code="TimeoutError")
    except GraphInterrupt as gi:
        # Nested graph safety net
        dur = round((time.perf_counter() - t_start) * 1000, 2)
        payload_data = _interrupt_payload_from_obj(gi)
        return GraphOutcome(
            kind="INTERRUPTED",
            thread_id=thread_id,
            interrupt_payload=payload_data,
            state={"latency_ms": dur},
        )
    except SessionIdentityMismatchError:
        raise
    except Exception as e:
        dur = round((time.perf_counter() - t_start) * 1000, 2)
        logger.error("Unexpected error during LangGraph execution: %s", e, exc_info=True)
        fallback_ans = "क्षमस्व, प्रणालीमध्ये अनपेक्षित त्रुटी आली आहे." if language == "mr" else "क्षमा करें, प्रणाली में अप्रत्याशित त्रुटि आई है।"
        err_state = {
            "session_id": s_id,
            "final_answer": fallback_ans,
            "execution_status": "ERROR",
            "grounded": False,
            "latency_ms": dur,
            "safety_violations": [{"code": type(e).__name__, "severity": "CRITICAL"}],
        }
        return GraphOutcome(kind="ERROR", thread_id=thread_id, state=err_state, error_code=type(e).__name__)

    # 7. Check for Interrupted State
    paused = detect_interrupt(compiled_app, config, final)
    if paused:
        snap = compiled_app.get_state(config)
        state_dict = dict(getattr(snap, "values", None) or (final if isinstance(final, dict) else {}))
        q_text = paused.get("question") or state_dict.get("clarification_prompt")
        if q_text and not state_dict.get("final_answer"):
            state_dict["final_answer"] = q_text
        state_dict["execution_status"] = "CLARIFICATION"
        state_dict["grounded"] = False
        traces = list(state_dict.get("trace_events") or [])
        if not any(t.get("node") == "node_clarify" for t in traces):
            traces.append({"node": "node_clarify", "action": "INTERRUPT_WAITING", "prompt": q_text})
        state_dict["trace_events"] = traces
        return GraphOutcome(
            kind="INTERRUPTED",
            thread_id=thread_id,
            interrupt_payload=paused,
            state=state_dict,
        )

    # 8. Check Status & Finalize
    final_dict = final if isinstance(final, dict) else {}
    status = final_dict.get("execution_status")
    if status == "DEGRADED":
        return GraphOutcome(kind="DEGRADED", thread_id=thread_id, state=final_dict)

    return GraphOutcome(kind="COMPLETED", thread_id=thread_id, state=final_dict)
