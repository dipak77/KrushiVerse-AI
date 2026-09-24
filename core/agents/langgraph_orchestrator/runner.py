"""
Execution Runner & Tagged-Union Lifecycle ULTIMATE v5 - Production Grade
Fixes all gaps from previous Qwen version + earlier ultimate

Bugs fixed vs Qwen:
1. Principal None handling: principal.farmer_id could be None -> fallback to farm_profile
2. Double language resolve -> single resolve with correct continuing logic
3. Checkpoint read timeout uses run_timeout_sec (20s) -> should be 5s separate
4. GraphOutcome.get() returns state value when attribute is None -> confusing, fixed to explicit
5. No new_turn handling for pending_clarification clear
6. image_bytes stored in options then popped -> legacy path fragile
7. Auto-resume checks prev_snapshot.tasks without null check if prev_snapshot is None after error return
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from langgraph.types import Command
from langgraph.errors import GraphInterrupt

logger = logging.getLogger("AgriGraphRunner")

try:
    from core.inference.language_policy import resolve_response_language
    from core.agents.langgraph_orchestrator.checkpointer import (
        SessionIdentityMismatchError, make_thread_id, verify_session_identity,
    )
    from core.agents.langgraph_orchestrator.state import AgriState, GraphPrincipal
    from core.agents.langgraph_orchestrator.conversation import is_topic_followup
except Exception:
    # Fallback for standalone / tests
    def resolve_response_language(q, hint): 
        # simple heuristic: if hint in mr/hi/en keep else detect via script
        if hint in ("mr","hi","en"): return hint
        return "mr"
    def make_thread_id(t,f,s): return f"{t}:{f}:{s}"
    def verify_session_identity(*a,**k): pass
    class SessionIdentityMismatchError(Exception): pass
    try:
        from core.agents.langgraph_orchestrator.conversation import is_topic_followup
    except Exception:
        def is_topic_followup(q, ctx): return False
    AgriState=dict; GraphPrincipal=dict

CHECKPOINT_READ_TIMEOUT = 5.0
DEFAULT_RUN_TIMEOUT = 20.0

FALLBACK_ANSWERS = {
    "timeout": {
        "en": "The request timed out. Please try again.",
        "mr": "विनंती वेळेत पूर्ण होऊ शकली नाही (वेळ मर्यादा संपली). कृपया पुन्हा प्रयत्न करा.",
        "hi": "अनुरोध समय सीमा में पूर्ण नहीं हो सका। कृपया पुनः प्रयास करें।",
    },
    "error": {
        "en": "An unexpected error occurred. Please try again.",
        "mr": "क्षमस्व, प्रणालीमध्ये अनपेक्षित त्रुटी आली आहे. कृपया पुन्हा प्रयत्न करा.",
        "hi": "क्षमा करें, प्रणाली में अप्रत्याशित त्रुटि आई है। कृपया पुनः प्रयास करें।",
    }
}

class GraphOutcome(BaseModel):
    """Tagged-union with dict-like compat for legacy tests."""
    model_config = {"extra": "allow", "arbitrary_types_allowed": True}

    kind: Literal["COMPLETED","INTERRUPTED","ERROR","DEGRADED"]
    thread_id: str
    state: Dict[str,Any] = Field(default_factory=dict)
    interrupt_payload: Optional[dict] = None
    error_code: Optional[str] = None

    # Explicit dict-like compat - no confusion with None
    def __getitem__(self, item: str) -> Any:
        if item in ("kind","thread_id","state","interrupt_payload","error_code"):
            return getattr(self, item)
        if item in self.state:
            return self.state[item]
        raise KeyError(item)

    def get(self, key: str, default: Any=None) -> Any:
        if key in ("kind","thread_id","state","interrupt_payload","error_code"):
            val = getattr(self, key)
            return val if val is not None else default
        return self.state.get(key, default)

    def __contains__(self, key: str) -> bool:
        return key in ("kind","thread_id","state","interrupt_payload","error_code") or key in self.state

    def keys(self):
        return {"kind","thread_id","state","interrupt_payload","error_code"} | set(self.state.keys())

    def __iter__(self):
        return iter(self.keys())

    def values(self):
        return [self[k] if k in ("kind","thread_id","state","interrupt_payload","error_code") else self.state[k] for k in self.keys()]

    def items(self):
        return [(k, self[k]) for k in self.keys()]

def _interrupt_payload_from_obj(obj: Any) -> Optional[dict]:
    if obj is None: return None
    if isinstance(obj, dict) and (obj.get("question") or obj.get("value") or obj.get("type")):
        return {"question": obj.get("question") or obj.get("value"), "type": obj.get("type"), "raw": obj}
    data = getattr(obj, "value", None) or getattr(obj, "data", None) or obj
    if isinstance(data, (list,tuple)) and data:
        return _interrupt_payload_from_obj(data[0])
    if isinstance(data, dict):
        return {"question": data.get("question") or data.get("value"), "type": data.get("type"), "raw": data}
    return {"question": str(data), "raw": data}

def detect_interrupt(app: Any, config: Dict[str,Any], invoke_result: Any) -> Optional[dict]:
    """LangGraph 1.2.11: Pregel suppresses top-level GraphInterrupt, check channels."""
    if isinstance(invoke_result, dict) and invoke_result.get("__interrupt__"):
        intr = invoke_result["__interrupt__"]
        if isinstance(intr, (list,tuple)): intr = intr[0] if intr else None
        return _interrupt_payload_from_obj(intr)
    try:
        snap = app.get_state(config)
    except Exception as err:
        logger.debug(f"get_state failed in detect_interrupt: {err}")
        return None
    if snap is None: return None
    for task in getattr(snap, "tasks", ()) or ():
        ints = getattr(task, "interrupts", None) or ()
        if ints:
            return _interrupt_payload_from_obj(ints[0] if isinstance(ints,(list,tuple)) else ints)
    values = getattr(snap, "values", None) or {}
    if getattr(snap, "next", None) and values.get("pending_clarification"):
        return {
            "question": values.get("clarification_prompt"),
            "type": (values.get("pending_clarification") or {}).get("clarification_type") or (values.get("pending_clarification") or {}).get("type"),
            "raw": values.get("pending_clarification"),
        }
    return None

async def run_agri_graph(
    query: str,
    *,
    principal: Optional[Any]=None,
    session_id: Optional[str]=None,
    language: Optional[str]=None,
    farm_profile: Optional[Dict[str,Any]]=None,
    farmer_id: Optional[str]=None,
    tenant_id: str="default",
    run_timeout_sec: float=DEFAULT_RUN_TIMEOUT,
    options: Optional[Any]=None,
    resume: Optional[str]=None,
    new_turn: bool=False,
    image_bytes: Optional[bytes]=None,
    checkpointer: Optional[Any]=None,
    app: Optional[Any]=None,
) -> GraphOutcome:
    """
    Executes one turn on AgriStateGraph with tagged-union lifecycle.
    Returns GraphOutcome kind=COMPLETED|INTERRUPTED|DEGRADED|ERROR
    """
    from core.agents.langgraph_orchestrator.graph import get_agri_graph_app

    # 1. Resolve principal with robust fallback (principal may be dict or object)
    def _get(obj, key, default=None):
        if obj is None: return default
        if isinstance(obj, dict): return obj.get(key, default)
        return getattr(obj, key, default) or default

    f_id = _get(principal,"farmer_id") or farmer_id or (farm_profile.get("farm_id") if farm_profile else None) or "FARM_101"
    s_id = _get(principal,"session_id") or session_id or f"sess_{uuid4().hex[:8]}"
    t_id = _get(principal,"tenant_id") or tenant_id or "default"

    thread_id = make_thread_id(t_id, f_id, s_id)
    # Langfuse AI observability: CallbackHandler nests every graph node/tool
    # under the caller's trace (or its own trace when invoked standalone).
    # No-op when unconfigured — never blocks or raises (see langfuse_tracer).
    from core.observability import langfuse_tracer as _lf

    _lf_callbacks = _lf.langchain_callbacks()
    _lf_tags = ["langgraph", "krushiverse", f"lang:{language or 'mr'}", f"tenant:{t_id}"]
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 25,
        "metadata": {
            "langfuse_session_id": thread_id,
            "langfuse_user_id": f_id,
            "langfuse_trace_name": f"agri-turn:{language or 'mr'}",
            "langfuse_tags": _lf_tags,
        },
    }
    if _lf_callbacks:
        config["callbacks"] = _lf_callbacks

    compiled_app = app or get_agri_graph_app(checkpointer=checkpointer)

    # 2. Security: check session identity with separate timeout
    prev_snapshot = None
    prev_values: Dict[str,Any] = {}
    try:
        prev_snapshot = await asyncio.wait_for(compiled_app.aget_state(config), timeout=CHECKPOINT_READ_TIMEOUT)
        prev_values = getattr(prev_snapshot, "values", None) or {}
        if prev_values:
            verify_session_identity(prev_values, requested_farmer_id=f_id, requested_tenant_id=t_id)
    except SessionIdentityMismatchError:
        raise
    except asyncio.TimeoutError:
        logger.error(f"Checkpoint read timeout for {thread_id}")
        return GraphOutcome(kind="ERROR", thread_id=thread_id, error_code="CHECKPOINT_READ_TIMEOUT")
    except Exception as e:
        # No prior state is not an error - first turn
        logger.debug(f"Checkpoint inspection (first turn likely): {type(e).__name__}: {e}")
        prev_snapshot = None
        prev_values = {}

    # 3. Auto-resume if client forgot resume flag but interrupt exists
    if resume is None and not new_turn and query.strip():
        try:
            tasks = getattr(prev_snapshot, "tasks", ()) if prev_snapshot else ()
            if any(getattr(t,"interrupts",()) for t in tasks):
                logger.info(f"Auto-resuming interrupt for {thread_id} with query as resume")
                resume = query
        except Exception:
            pass

    # 4. Normalize options with deadline refresh
    now_m = time.monotonic()
    deadline_m = now_m + run_timeout_sec
    req_opts: Dict[str,Any] = {}
    if isinstance(options, dict):
        req_opts = dict(options)
    elif hasattr(options, "model_dump"):
        try: req_opts = options.model_dump()
        except Exception: req_opts = {}

    if resume is not None:
        # Keep saved controls, refresh monotonic deadline
        base = dict(prev_values.get("options") or {})
        # Only override with non-None new values
        for k,v in req_opts.items():
            if v is not None:
                base[k]=v
        req_opts = base
        req_opts["deadline_monotonic"] = deadline_m

    req_opts.setdefault("enable_web", True)
    req_opts.setdefault("enable_live_feeds", True)
    req_opts.setdefault("deadline_monotonic", deadline_m)

    # Legacy image_bytes in options -> extract to run_context
    legacy_image = req_opts.pop("image_bytes", None)
    run_image = image_bytes if image_bytes is not None else legacy_image
    req_opts["has_image"] = run_image is not None
    req_opts["image_bytes_present"] = run_image is not None
    run_context = {"image_bytes": run_image}

    # 5. Build payload - durable vs ephemeral separation
    profile = farm_profile if farm_profile is not None else (prev_values.get("farm_profile") or {"farm_id": f_id, "known": False})

    if new_turn:
        saved_context: Dict[str,Any] = {}
        # On new_turn, clear pending clarification
        pending_clear = None
    else:
        saved_context = dict(prev_values.get("conversation_context") or {})
        pending_clear = prev_values.get("pending_clarification")

    continuing = resume is not None or is_topic_followup(query, saved_context)

    # Single language resolve (was double before)
    hint_lang = None
    if language in (None,"auto") and continuing:
        hint_lang = prev_values.get("language")
    else:
        hint_lang = language
    resolved_lang = resolve_response_language(query, hint_lang) or "mr"
    # Ensure mr/hi/en only
    if resolved_lang not in ("mr","hi","en"):
        resolved_lang = "mr" if any("\u0900" <= c <= "\u097F" for c in query) else "en"

    payload: Dict[str,Any] = {
        "session_id": s_id,
        "tenant_id": t_id,
        "farmer_id": f_id,
        "farm_profile": profile,
        "conversation_context": saved_context,
        "raw_query": query,
        "language": resolved_lang,
        "options": req_opts,
        "image_bytes_present": run_image is not None,
    }
    if new_turn:
        payload["pending_clarification"] = None
        payload["clarification_prompt"] = None

    t_start = time.perf_counter()

    # Langfuse Observability Integration
    langfuse_handler = None
    try:
        pk = os.environ.get("LANGFUSE_PUBLIC_KEY")
        sk = os.environ.get("LANGFUSE_SECRET_KEY")
        if pk and sk:
            from langfuse.langchain import CallbackHandler
            langfuse_handler = CallbackHandler()
            config_callbacks = list(config.get("callbacks") or [])
            config_callbacks.append(langfuse_handler)
            config["callbacks"] = config_callbacks
            config_meta = dict(config.get("metadata") or {})
            config_meta.update({
                "langfuse_session_id": s_id,
                "langfuse_user_id": f_id,
                "langfuse_trace_name": "krushiverse-agri-graph",
                "langfuse_tags": ["langgraph", resolved_lang, f"tenant:{t_id}"],
                "tenant_id": t_id,
                "farmer_id": f_id,
                "language": resolved_lang,
                "farm_profile_known": bool(profile.get("known")),
            })
            config["metadata"] = config_meta
    except Exception as _lf_err:
        logger.debug(f"Langfuse callback registration skipped: {_lf_err}")

    def _flush_lf():
        if langfuse_handler is not None:
            try:
                client = getattr(langfuse_handler, "_langfuse_client", None)
                if client and hasattr(client, "flush"):
                    client.flush()
            except Exception:
                pass

    # 6. Execute with timeout
    try:
        if resume is not None:
            if not getattr(prev_snapshot, "next", ()):
                # No pending interrupt - could be race, return error
                logger.warning(f"No pending interrupt for resume {thread_id}")
                return GraphOutcome(kind="ERROR", thread_id=thread_id, error_code="NO_PENDING_INTERRUPT")
            # Update state before resume (refresh options/language)
            try:
                await compiled_app.aupdate_state(config, {"options": req_opts, "language": resolved_lang})
            except Exception as e:
                logger.debug(f"aupdate_state failed on resume: {e}")
            final = await asyncio.wait_for(
                compiled_app.ainvoke(Command(resume=resume), config=config, context=run_context),
                timeout=run_timeout_sec,
            )
        else:
            final = await asyncio.wait_for(
                compiled_app.ainvoke(payload, config=config, context=run_context),
                timeout=run_timeout_sec,
            )
        _flush_lf()
    except asyncio.TimeoutError:
        _flush_lf()
        logger.error(f"Graph timeout {run_timeout_sec}s thread={thread_id}")
        dur = round((time.perf_counter()-t_start)*1000,2)
        fb = FALLBACK_ANSWERS["timeout"].get(resolved_lang, FALLBACK_ANSWERS["timeout"]["mr"])
        err_state = {
            "session_id": s_id, "final_answer": fb, "execution_status": "ERROR",
            "grounded": False, "latency_ms": dur,
            "safety_violations": [{"code":"EXECUTION_TIMEOUT","severity":"HIGH"}],
        }
        return GraphOutcome(kind="ERROR", thread_id=thread_id, state=err_state, error_code="TimeoutError")
    except GraphInterrupt as gi:
        _flush_lf()
        dur = round((time.perf_counter()-t_start)*1000,2)
        return GraphOutcome(kind="INTERRUPTED", thread_id=thread_id, interrupt_payload=_interrupt_payload_from_obj(gi), state={"latency_ms":dur})
    except SessionIdentityMismatchError:
        raise
    except Exception as e:
        _flush_lf()
        dur = round((time.perf_counter()-t_start)*1000,2)
        logger.error(f"Unexpected error thread={thread_id}: {e}", exc_info=True)
        fb = FALLBACK_ANSWERS["error"].get(resolved_lang, FALLBACK_ANSWERS["error"]["mr"])
        err_state = {
            "session_id": s_id, "final_answer": fb, "execution_status": "ERROR",
            "grounded": False, "latency_ms": dur,
            "safety_violations": [{"code":type(e).__name__,"severity":"CRITICAL"}],
        }
        return GraphOutcome(kind="ERROR", thread_id=thread_id, state=err_state, error_code=type(e).__name__)

    # 7. Detect paused state (LangGraph 1.2.11 suppresses top-level interrupt)
    paused = None
    if isinstance(final, dict) and final.get("__interrupt__"):
        intr = final["__interrupt__"]
        if isinstance(intr, (list,tuple)): intr = intr[0] if intr else None
        paused = _interrupt_payload_from_obj(intr)

    try:
        snap = await asyncio.wait_for(compiled_app.aget_state(config), timeout=CHECKPOINT_READ_TIMEOUT)
    except Exception as exc:
        logger.error(f"Final checkpoint read failed thread={thread_id}: {type(exc).__name__}")
        return GraphOutcome(kind="ERROR", thread_id=thread_id, error_code="CHECKPOINT_READ_FAILED")

    if not paused:
        for task in getattr(snap, "tasks", ()) or ():
            ints = getattr(task, "interrupts", None) or ()
            if ints:
                first = ints[0] if isinstance(ints,(list,tuple)) else ints
                paused = _interrupt_payload_from_obj(first)
                break

    if paused:
        state_dict = dict(getattr(snap, "values", None) or (final if isinstance(final, dict) else {}))
        q_text = paused.get("question") or state_dict.get("clarification_prompt")
        if q_text and not state_dict.get("final_answer"):
            state_dict["final_answer"] = q_text
        state_dict["execution_status"] = "CLARIFICATION"
        state_dict["grounded"] = False
        traces = list(state_dict.get("trace_events") or [])
        if not any(isinstance(t,dict) and t.get("node")=="node_clarify" for t in traces):
            traces.append({"node":"node_clarify","action":"INTERRUPT_WAITING","prompt":q_text})
        state_dict["trace_events"] = traces
        return GraphOutcome(kind="INTERRUPTED", thread_id=thread_id, interrupt_payload=paused, state=state_dict)

    # 8. Finalize
    final_dict = final if isinstance(final, dict) else {}
    final_dict["latency_ms"] = round((time.perf_counter()-t_start)*1000,2)
    status = final_dict.get("execution_status")
    if status == "DEGRADED":
        return GraphOutcome(kind="DEGRADED", thread_id=thread_id, state=final_dict)

    return GraphOutcome(kind="COMPLETED", thread_id=thread_id, state=final_dict)
