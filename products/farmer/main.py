import hmac
import os
from pathlib import Path
import sys

from fastapi import Body, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Any, Optional, Literal

from products.farmer import ui_dashboard
from products.farmer.agents.planner import planner_agent
from products.farmer.config import settings
from products.farmer.knowledge.advanced_rag import advanced_rag
from products.farmer.knowledge.dataset_loader import kb_loader
from products.farmer.knowledge.embeddings import embedding_provider
from products.farmer.knowledge.graph_rag import graph_rag
from products.farmer.knowledge.hybrid_search import hybrid_retriever
from products.farmer.knowledge.tools.registry import tool_registry
from products.farmer.live_feeds.iot_feed import iot_feed
from products.farmer.live_feeds.market_feed import market_feed
from products.farmer.live_feeds.opendata_client import opendata_client
from products.farmer.live_feeds.satellite_feed import satellite_feed
from products.farmer.live_feeds.weather_feed import weather_feed
from products.farmer.memory.farm_memory import farm_memory_store
from products.farmer.predictive.fertilizer_planner import fertilizer_planner
from products.farmer.predictive.irrigation_model import irrigation_model
from products.farmer.predictive.pest_outbreak_model import pest_outbreak_model
from products.farmer.predictive.yield_model import yield_model
from products.farmer.vision.disease_classifier import vision_classifier
from products.farmer.vision.ocr_processor import ocr_processor
from products.farmer.workflows.automation import workflow_engine

# NOTE: bare @observe decorators are intentionally NOT used on chat handlers:
# they capture raw handler args as trace input. Curated spans with explicit
# user-query-in/answer-out live inside each handler instead (see
# core/observability/langfuse_tracer.py).

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="Generation 10.2 — Multi-Source RAG with dense embeddings/Qdrant, data.gov.in Agmarknet, web tools, GraphRAG"
)


@app.on_event("startup")
def preload_local_models():
    """Warm-up production kv-agri-18m (factory registry) for faster first response."""
    try:
        from core.inference.standalone_generator import StandaloneModelGenerator
        from factory.registry import resolve_checkpoint

        resolved = resolve_checkpoint(version="production", stage="sft")
        # Keep a process-level cache attribute so first request is warm
        app.state.production_generator = StandaloneModelGenerator(
            ckpt_path=resolved.get("checkpoint")
        )
        app.state.production_model_variant = resolved.get("model_variant")
    except Exception:
        app.state.production_generator = None

# MWF Phase 4: lock CORS (no wildcard unless CORS_ORIGINS=* explicitly set for local debug)
_cors = list(settings.CORS_ORIGINS or [])
_allow_creds = bool(settings.CORS_ALLOW_CREDENTIALS) and "*" not in _cors
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors,
    allow_credentials=_allow_creds,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

APP_DIR = Path(__file__).resolve().parent
REPO_ROOT = APP_DIR.parent.parent
PUBLIC_DIR = REPO_ROOT / "deploy" / "firebase" / "public"
UI_DIST = APP_DIR / "ui" / "web" / "dist"
UI_PUBLIC = APP_DIR / "ui" / "web" / "public"

def require_admin_auth(
    x_admin_secret: Optional[str] = Header(None, alias="X-Admin-Secret"),
    x_internal_key: Optional[str] = Header(None, alias="X-Internal-Key"),
    authorization: Optional[str] = Header(None)
):
    """Auth gate for administrative and mutating lake/release operations."""
    if os.environ.get("TESTING", "").lower() in ("true", "1", "yes") or "pytest" in sys.modules:
        return True
    if os.environ.get("DISABLE_LAKE_ENDPOINTS", "true").lower() in ("true", "1", "yes"):
        raise HTTPException(
            status_code=403,
            detail="Administrative lake endpoints are disabled by policy. Set DISABLE_LAKE_ENDPOINTS=false to enable."
        )
    expected_admin = str(os.environ.get("ADMIN_SECRET") or getattr(settings, "ADMIN_SECRET", "") or "")
    expected_internal = str(os.environ.get("INTERNAL_KEY") or getattr(settings, "INTERNAL_KEY", "") or "")

    token = x_admin_secret or x_internal_key
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()

    if not (expected_admin or expected_internal):
        raise HTTPException(status_code=403, detail="Admin secret is not configured on server.")
    valid = bool(token) and any(
        expected and hmac.compare_digest(str(token), expected)
        for expected in (expected_admin, expected_internal)
    )
    if not valid:
        raise HTTPException(status_code=403, detail="Forbidden: Invalid administrative credentials.")
    return True

# Request Models
class QueryRequest(BaseModel):
    query: str
    farm_id: Optional[str] = "FARM_101"
    language: Literal["mr", "hi", "en", "auto"] = "auto"
    enable_web: Optional[bool] = None
    use_local_llm: Optional[bool] = None  # True to force local KrushiVerse-AI model (v2-12M-fixed)
    session_id: Optional[str] = Field(default=None, max_length=200)
    resume: Optional[str] = Field(default=None, max_length=8000)
    gateway_request_id: Optional[str] = Field(default=None, max_length=64)

class MiniChatRequest(BaseModel):
    query: str
    language: Optional[str] = "en"
    crop: Optional[str] = None
    location: Optional[str] = "Pune"
    mode: Optional[str] = None  # grounded | open
    enable_web: Optional[bool] = False
    enable_agents: Optional[bool] = True
    max_new_tokens: Optional[int] = None
    seed: Optional[int] = 42


class FeedbackRequest(BaseModel):
    """MWF Phase 3 — continuous learning feedback capture."""
    query: str
    answer: Optional[str] = ""
    rating: Optional[int] = None  # 1–5
    correction: Optional[str] = None
    language: Optional[str] = "mr"
    farm_id: Optional[str] = None
    model_version: Optional[str] = "production"
    labels: Optional[list[str]] = None
    trace_id: Optional[str] = None  # Langfuse trace to score (returned by chat endpoints)

class AdvancedRAGRequest(BaseModel):
    query: str
    crop: Optional[str] = None
    location: Optional[str] = "Pune"
    top_k: Optional[int] = 8
    enable_web: Optional[bool] = True
    enable_tools: Optional[bool] = True
    force_web: Optional[bool] = False

class YieldPredictRequest(BaseModel):
    crop: str
    acreage: float = 2.0
    N_status: Optional[str] = "Medium"
    P_status: Optional[str] = "Medium"
    K_status: Optional[str] = "Medium"
    irrigation_quality: Optional[str] = "Excellent Drip"

class IrrigationPredictRequest(BaseModel):
    crop: str
    acreage: float = 2.0
    temperature_c: float = 30.0
    humidity_pct: float = 75.0

class FertilizerPredictRequest(BaseModel):
    crop: str
    acreage: float = 2.0
    N_kg_ha: float = 180.0
    P_kg_ha: float = 22.0
    K_kg_ha: float = 280.0

# Endpoints
@app.get("/api/health")
def api_health():
    # Phase 7-C06: always surface live registry production variant
    model_variant = "kv-agri-18m@production"
    production_version = None
    try:
        from factory.registry import production_version as _prod_ver, resolve_checkpoint

        production_version = _prod_ver()
        resolved = resolve_checkpoint(version="production", stage="sft")
        model_variant = resolved.get("model_variant") or f"kv-agri-18m@{production_version}"
    except Exception:
        pass
    return {
        "platform": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "Online",
        "env": settings.ENV,
        "local_model": f"{model_variant} (MiniLMPro 18M, factory registry)",
        "model_family": "kv-agri-18m",
        "model_variant": model_variant,
        "production_version": production_version,
        "model_builder": "factory",
        "architecture": "Multi-Agent GraphRAG + factory 18M Pro LLM + Dense RAG (Qdrant/local) + data.gov.in/Agmarknet + Web Tools + Predictive AI",
        "supported_languages": ["mr (Marathi)", "en (English)", "hi (Hindi)"],
        "security": {
            "cors_origins": settings.CORS_ORIGINS,
            "cors_allow_credentials": bool(settings.CORS_ALLOW_CREDENTIALS)
            and "*" not in (settings.CORS_ORIGINS or []),
            "public_via_gateway_only": settings.PUBLIC_VIA_GATEWAY_ONLY,
            "vision_mode": "keyword_heuristic",  # not a neural CV model
        },
        "embeddings": embedding_provider.info(),
        "opendata": opendata_client.status(),
        "hybrid_backends": hybrid_retriever.backend_info(),
        "ui": "built" if (UI_DIST / "index.html").exists() else "run npm run build in ui/web",
    }

@app.get("/")
def read_root():
    """Prefer KrushiVerse OS Web UI (deploy/firebase/public/index.html); otherwise return API health JSON."""
    public_index = PUBLIC_DIR / "index.html"
    if public_index.exists():
        return FileResponse(public_index)
    dist_index = UI_DIST / "index.html"
    if dist_index.exists():
        return FileResponse(dist_index)
    return api_health()

@app.post("/api/query")
def process_farmer_query(request: QueryRequest):
    """Canonical farmer chat path (Phase 7-D01): planner + RAG + local LLM + response contract."""
    from core.observability import langfuse_tracer as _lf

    try:
        with _lf.trace_span(
            "farmer-api-query",
            input=request.query,
            metadata={
                "farm_id": request.farm_id,
                "language": request.language,
                "session_id": request.session_id,
                "has_resume": bool(request.resume),
                "enable_web": request.enable_web,
                "use_local_llm": request.use_local_llm,
            },
            user_id=request.farm_id,
            session_id=request.session_id,
            tags=["farmer-api", "chat", "langgraph"],
        ) as _span:
            response = planner_agent.plan_and_execute(
                query=request.query,
                farm_id=request.farm_id,
                language=request.language,
                enable_web=request.enable_web,
                use_local_llm=request.use_local_llm,
                use_langgraph=True,
                session_id=request.session_id,
                resume=request.resume,
            )
            _span.update(
                output=str(response.get("answer") or response.get("synthesized_answer") or ""),
                metadata=(
                    {"gateway_request_id": request.gateway_request_id}
                    if request.gateway_request_id
                    else None
                ),
            )
        _tid = _lf.current_trace_id()
        if _tid:
            response["trace_id"] = _tid
            response["trace_url"] = _lf.trace_url(_tid)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/mini/status")
def mini_status():
    """Mini product integration flags + latest infer report (Sprint 16 / FP-9)."""
    from core.paths import INFERENCE_DIR, MODELS_DIR
    import json
    try:
        from core import __feature_phase__, __sprint__, __version__ as mini_ver
    except Exception:
        mini_ver, __sprint__, __feature_phase__ = "2.0.0-dev", "S20", "v2-15M"

    latest = INFERENCE_DIR / "INFER_LATEST.json"
    infer = None
    if latest.exists():
        try:
            infer = json.loads(latest.read_text(encoding="utf-8"))
        except Exception:
            infer = {"ok": False, "error": "unreadable INFER_LATEST"}
    return {
        "ok": True,
        "mini_version": mini_ver,
        "sprint": __sprint__,
        "feature_phase": __feature_phase__,
        "use_mini_llm": settings.USE_MINI_LLM,
        "mini_default_mode": settings.MINI_DEFAULT_MODE,
        "mini_model_version": settings.MINI_MODEL_VERSION,
        "serve_dir_exists": (MODELS_DIR / "serve").exists(),
        "latest_infer": {
            "ok": (infer or {}).get("ok"),
            "engine": (infer or {}).get("engine"),
            "n_sources": (infer or {}).get("n_sources"),
            "created_at": (infer or {}).get("created_at"),
        }
        if infer
        else None,
    }

@app.post("/api/mini/chat")
def mini_chat(request: MiniChatRequest):
    """Legacy direct model chat — wrapped in Phase 7-D response contract for consistency."""
    if os.environ.get("DISABLE_LEGACY_CHAT", "true").lower() in ("true", "1", "yes"):
        raise HTTPException(
            status_code=410,
            detail="Legacy /api/mini/chat is disabled. Please migrate to /api/chat or /api/v3/chat."
        )
    try:
        from products.farmer.llm.mini_bridge import run_mini_chat
        from products.farmer.services.response_contract import Timer, build_chat_response
        from core.observability import langfuse_tracer as _lf

        timer = Timer()
        with _lf.trace_span(
            "farmer-mini-chat",
            input=request.query,
            metadata={"language": request.language, "crop": request.crop, "mode": request.mode},
            tags=["farmer-api", "chat", "mini-legacy"],
        ) as _span:
            raw = run_mini_chat(
                request.query,
                language=request.language or "en",
                crop=request.crop,
                location=request.location or "Pune",
                mode=request.mode or settings.MINI_DEFAULT_MODE,
                enable_web=bool(request.enable_web) if request.enable_web is not None else False,
                enable_agents=bool(request.enable_agents) if request.enable_agents is not None else True,
                max_new_tokens=request.max_new_tokens,
                seed=int(request.seed or 42),
            )
            answer = raw.get("answer") or raw.get("synthesized_answer") or ""
            _span.update(output=answer)
        contract = build_chat_response(
            query=request.query,
            answer=answer,
            language=request.language or "en",
            crop=request.crop,
            location=request.location or "Pune",
            citations=raw.get("citations"),
            chat_path="api_mini_chat",
            engine=raw.get("engine") or "local_llm",
            latency_ms=timer.ms(),
            grounded=bool(raw.get("citations")),
            extra={"legacy_mini": raw, "synthesized_answer": answer},
        )
        contract["synthesized_answer"] = contract["answer"]
        _tid = _lf.current_trace_id()
        if _tid:
            contract["trace_id"] = _tid
            contract["trace_url"] = _lf.trace_url(_tid)
        return contract
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/observability/langfuse")
def langfuse_status():
    """Langfuse AI-observability status: configured or not, SDK, last error.

    No network calls — safe for health checks and the admin suite. When
    unconfigured, all tracing helpers are silent no-ops by design.
    """
    from core.observability import langfuse_tracer as _lf

    return {"ok": True, **_lf.status()}


@app.post("/api/feedback")
def submit_feedback(request: FeedbackRequest):
    """Capture farmer/expert feedback for continuous SFT delta (MWF Phase 3).

    When the client returns the ``trace_id`` issued with the answer, the
    rating/correction is also attached to that Langfuse trace as a score —
    closing the loop between user feedback and trace observability.
    """
    try:
        from factory.learning.feedback import append_feedback, feedback_stats
        from core.observability import langfuse_tracer as _lf

        row = append_feedback(
            query=request.query,
            answer=request.answer or "",
            rating=request.rating,
            correction=request.correction,
            labels=request.labels,
            language=request.language or "mr",
            farm_id=request.farm_id,
            model_version=request.model_version or settings.MINI_MODEL_VERSION,
            source="api",
        )
        scored: dict[str, Any] = {"rating": False, "correction": False}
        if request.trace_id:
            if request.rating is not None:
                scored["rating"] = _lf.score_trace(
                    request.trace_id,
                    "user_rating",
                    float(request.rating),
                    metadata={"farm_id": request.farm_id, "language": request.language},
                )
            if request.correction:
                scored["correction"] = _lf.score_trace(
                    request.trace_id,
                    "expert_correction",
                    request.correction,
                    metadata={"farm_id": request.farm_id},
                )
        return {"ok": True, "feedback": row, "stats": feedback_stats(), "langfuse_scored": scored}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/feedback/stats")
def get_feedback_stats():
    """Feedback store stats for continuous learning dashboard."""
    try:
        from factory.learning.feedback import feedback_stats

        return {"ok": True, **feedback_stats()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class V3ChatRequest(BaseModel):
    query: str
    language: Optional[str] = "en"
    session_id: Optional[str] = "default_user"
    location: Optional[str] = None


@app.post("/api/chat")
def api_chat_alias(request: V3ChatRequest):
    """Local/dev compatibility route matching the Node gateway contract.

    Production serves /api/chat from the hardened infer server; locally the
    gateway forwards here. Returns grounded RAG + session-aware neural answers.
    """
    try:
        from core.inference.standalone_generator import get_shared_generator, resolve_active_model_variant
        from core.inference.product_router import apply_product_route
        from core.observability import langfuse_tracer as _lf

        gen = get_shared_generator()
        with _lf.trace_span(
            "farmer-api-chat",
            input=request.query,
            metadata={"language": request.language, "session_id": request.session_id},
            tags=["farmer-api", "chat", "router"],
        ) as _span:
            res = apply_product_route(
                gen,
                request.query,
                max_tokens=240,
                language=request.language,
                city=request.location,
                session_id=request.session_id,
            )
            _span.update(output=str(res.get("answer") or ""))
        intent = res.get("intent")
        kind = (
            "greeting" if intent in ("greeting", "identity", "thanks")
            else "weather" if intent == "weather"
            else "general"
        )
        answer = res.get("answer", "")
        out = {
            "ok": True,
            "query": request.query,
            "answer": answer,
            "answer_clean": answer,
            "kind": kind,
            "language": res.get("response_language") or request.language or "mr",
            "latency_ms": res.get("latency_ms", 0),
            "model_variant": resolve_active_model_variant(),
            "mode": res.get("mode"),
            "intent": intent,
            "neural_used": res.get("neural_used", False),
            "citations": res.get("citations") or [],
            "tools_used": res.get("tools_used") or [],
            "trace": {"neural": bool(res.get("neural_used")), "mode": res.get("mode"), "cached": False},
        }
        _tid = _lf.current_trace_id()
        if _tid:
            out["trace_id"] = _tid
            out["trace_url"] = _lf.trace_url(_tid)
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v3/chat")
def v3_chat_endpoint(request: V3ChatRequest):
    """v3 chat: Phase A product router + grounded RAG + session memory."""
    try:
        from core.inference.standalone_generator import get_shared_generator
        from core.inference.product_router import apply_product_route
        from core.observability import langfuse_tracer as _lf

        gen = get_shared_generator()
        with _lf.trace_span(
            "farmer-v3-chat",
            input=request.query,
            metadata={"language": request.language, "session_id": request.session_id},
            tags=["farmer-api", "chat", "router", "v3"],
        ) as _span:
            res = apply_product_route(
                gen,
                request.query,
                max_tokens=240,
                language=request.language,
                city=request.location,
                session_id=request.session_id,
            )
            _span.update(output=str(res.get("answer") or ""))
        out = {
            "ok": True,
            "query": request.query,
            "answer": res.get("answer", ""),
            "think": res.get("think", ""),
            "language": res.get("response_language") or request.language or "mr",
            "latency_ms": res.get("latency_ms", 0),
            "device": str(res.get("device", "cpu")),
            "checkpoint_loaded": str(res.get("checkpoint_loaded", "checkpoint_sft_final.pt")),
            "gen_tokens": res.get("gen_tokens", 0),
            "mode": res.get("mode", "neural"),
            "intent": res.get("intent"),
            "neural_used": res.get("neural_used", False),
            "citations": res.get("citations") or [],
            "tools_used": res.get("tools_used") or [],
            "product_route": res.get("product_route"),
            "formatted_response": res.get("formatted_response", "")
        }
        _tid = _lf.current_trace_id()
        if _tid:
            out["trace_id"] = _tid
            out["trace_url"] = _lf.trace_url(_tid)
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v3/chat/stream")
def v3_chat_stream_endpoint(request: V3ChatRequest):
    """SSE streaming endpoint for progressive v3 grounded chat rendering."""
    import json as _json

    payload = v3_chat_endpoint(request)
    from core.inference.voice_bridge import format_for_tts

    payload["tts_text"] = format_for_tts(str(payload.get("answer") or ""))

    def _stream():
        meta = {
            "mode": payload.get("mode"),
            "citations": payload.get("citations") or [],
            "tools_used": payload.get("tools_used") or [],
            "language": payload.get("language"),
        }
        yield f"event: meta\ndata: {_json.dumps(meta, ensure_ascii=False)}\n\n"
        txt = str(payload.get("answer") or "")
        for idx_c in range(0, len(txt), 24):
            yield f"event: token\ndata: {_json.dumps({'delta': txt[idx_c : idx_c + 24]}, ensure_ascii=False)}\n\n"
        yield f"event: done\ndata: {_json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(_stream(), media_type="text/event-stream")


@app.get("/api/voice/status")
def voice_status():
    """Return bilingual voice/ASR/TTS capability flags."""
    from core.inference.voice_bridge import voice_capabilities

    return voice_capabilities()


@app.post("/api/voice/normalize")
def normalize_voice_transcript(transcript: str = Body(..., embed=True)):
    """Normalize speech transcript and detect Indian agricultural language locale."""
    from core.inference.voice_bridge import prepare_voice_query

    return prepare_voice_query(transcript)


@app.get("/api/mini/release", dependencies=[Depends(require_admin_auth)])
def mini_release_status():
    """Latest Mini v1.0 release gate report (Sprint 17)."""
    from core.paths import REPO_ROOT
    import json

    latest = REPO_ROOT / "mini" / "release" / "RELEASE_LATEST.json"
    checklist = REPO_ROOT / "mini" / "release" / "CHECKLIST_SIGNED.json"
    out: dict = {}
    if latest.exists():
        out = json.loads(latest.read_text(encoding="utf-8"))
    if checklist.exists():
        out["checklist_signed"] = json.loads(checklist.read_text(encoding="utf-8")).get("summary")
    if out:
        return out
    return {"ok": False, "message": "No release yet. POST /api/mini/release?execute=true"}

@app.post("/api/mini/release", dependencies=[Depends(require_admin_auth)])
def mini_release_run(
    execute: bool = False,
    run_eval: bool = True,
    run_smoke: bool = True,
    eval_version: str = "v0.4",
    smoke_rounds: int = 2,
    seed: int = 42,
):
    """Run W-RELEASE v1.0 RC gate (checklist + optional eval + load smoke)."""
    from core.workers.base import get_worker

    result = get_worker("W-RELEASE").run(
        dry_run=not execute,
        run_eval=run_eval,
        run_smoke=run_smoke,
        eval_version=eval_version,
        smoke_rounds=smoke_rounds,
        seed=seed,
    )
    return result.model_dump()

@app.post("/api/rag/advanced")
def advanced_rag_search(request: AdvancedRAGRequest):
    """Advanced multi-source RAG: local hybrid + GraphRAG + external tools + web search fusion."""
    try:
        return advanced_rag.retrieve(
            request.query,
            crop=request.crop,
            location=request.location or "Pune",
            top_k=request.top_k or settings.RAG_TOP_K,
            enable_web=request.enable_web if request.enable_web is not None else settings.ENABLE_WEB_RAG,
            enable_tools=request.enable_tools if request.enable_tools is not None else settings.ENABLE_TOOL_RAG,
            force_web=bool(request.force_web),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/knowledge/stats")
def knowledge_stats():
    """Expanded open-source knowledge base statistics."""
    return {
        "version": settings.VERSION,
        "stats": kb_loader.knowledge_stats(),
        "web_rag_enabled": settings.ENABLE_WEB_RAG,
        "tool_rag_enabled": settings.ENABLE_TOOL_RAG,
        "dense_rag_enabled": settings.ENABLE_DENSE_RAG,
        "embeddings": embedding_provider.info(),
        "hybrid_backends": hybrid_retriever.backend_info(),
        "opendata": opendata_client.status(),
        "tools": tool_registry.list_tools(),
    }

@app.get("/api/opendata/agmarknet")
def agmarknet_prices(
    commodity: Optional[str] = None,
    district: Optional[str] = None,
    state: str = "Maharashtra",
    limit: int = 40,
):
    """Live Agmarknet commodity prices via data.gov.in (falls back to local open KB)."""
    return opendata_client.fetch_commodity_prices(
        state=state,
        district=district,
        commodity=commodity,
        limit=limit,
    )

@app.get("/api/rag/backends")
def rag_backends():
    return {
        "version": settings.VERSION,
        "embeddings": embedding_provider.info(),
        "hybrid": hybrid_retriever.backend_info(),
        "opendata": opendata_client.status(),
        "qdrant_url": settings.QDRANT_URL,
        "collection": settings.QDRANT_COLLECTION,
    }

@app.get("/api/taxonomy")
def taxonomy_summary_api():
    """Frozen agriculture domain taxonomy (Sprint 1)."""
    from core.taxonomy.service import taxonomy_service

    return {
        "summary": taxonomy_service.summary(),
        "categories": taxonomy_service.category_details(),
        "crops": taxonomy_service.crops(),
        "stages": taxonomy_service.stages(),
        "languages": ["en", "mr", "hi"],
    }

@app.get("/api/taxonomy/validate")
def taxonomy_validate_api():
    from core.taxonomy.service import taxonomy_service

    report = taxonomy_service.validate()
    if not report.get("ok"):
        # still 200 with ok=false so clients can display errors; use 422 if preferred
        return report
    return report

@app.get("/api/taxonomy/resolve")
def taxonomy_resolve(crop: Optional[str] = None, district: Optional[str] = None, text: Optional[str] = None):
    from core.taxonomy.service import taxonomy_service

    return {
        "crop": taxonomy_service.resolve_crop(crop or text or "") if (crop or text) else None,
        "crops_in_text": taxonomy_service.extract_crops(text or crop or ""),
        "region": taxonomy_service.resolve_region(district=district) if district else None,
        "categories": taxonomy_service.detect_category(text or crop or "") if (text or crop) else [],
    }

@app.get("/api/lake/status", dependencies=[Depends(require_admin_auth)])
def lake_status_api():
    """Data lake raw inventory (Sprint 2)."""
    from core.lake.ingest import lake_tree_summary
    from core.lake.registry import load_source_registry

    return {
        "registry": load_source_registry().summary(),
        "lake": lake_tree_summary(),
    }

@app.post("/api/lake/ingest", dependencies=[Depends(require_admin_auth)])
def lake_ingest_api(execute: bool = False, skip_http: bool = False):
    """Trigger W-INGEST (default dry-run unless execute=true)."""
    from core.workers.base import get_worker

    result = get_worker("W-INGEST").run(dry_run=not execute, include_http=not skip_http)
    return result.model_dump()

@app.get("/api/lake/quality", dependencies=[Depends(require_admin_auth)])
def lake_quality_status():
    """Latest quality pipeline report if present."""
    from pathlib import Path
    from core.paths import LAKE_ROOT
    import json

    latest = LAKE_ROOT / "QUALITY_LATEST.json"
    if not latest.exists():
        return {"ok": False, "message": "No quality report yet. Run POST /api/lake/quality?execute=true"}
    return json.loads(latest.read_text(encoding="utf-8"))

@app.post("/api/lake/quality", dependencies=[Depends(require_admin_auth)])
def lake_quality_run(execute: bool = False, near_threshold: float = 0.92):
    """Run validate → clean → dedup quality pipeline."""
    from core.workers.base import get_worker

    result = get_worker("W-QUALITY").run(
        dry_run=not execute,
        near_threshold=near_threshold,
    )
    return result.model_dump()

@app.get("/api/lake/standard", dependencies=[Depends(require_admin_auth)])
def lake_standard_status():
    """Latest standardized dataset export report."""
    from pathlib import Path
    from core.paths import LAKE_ROOT, DATASETS_DIR
    import json

    latest = LAKE_ROOT / "STANDARD_LATEST.json"
    ver = DATASETS_DIR / "LATEST_VERSION.json"
    out = {"ok": latest.exists() or ver.exists()}
    if latest.exists():
        out["standard"] = json.loads(latest.read_text(encoding="utf-8"))
    if ver.exists():
        out["latest_version"] = json.loads(ver.read_text(encoding="utf-8"))
    if not out["ok"]:
        out["message"] = "No standard export yet. POST /api/lake/standard?execute=true"
    return out

@app.post("/api/lake/standard", dependencies=[Depends(require_admin_auth)])
def lake_standard_run(execute: bool = False):
    """Extract Schema v1 StandardRecords and export train/val/test (+ parquet)."""
    from core.workers.base import get_worker

    result = get_worker("W-STANDARDIZE").run(dry_run=not execute)
    return result.model_dump()

@app.get("/api/lake/analyze", dependencies=[Depends(require_admin_auth)])
def lake_analyze_status():
    """Latest coverage analysis report."""
    from core.paths import LAKE_ROOT
    import json

    latest = LAKE_ROOT / "ANALYZE_LATEST.json"
    if not latest.exists():
        return {
            "ok": False,
            "message": "No analysis yet. POST /api/lake/analyze?execute=true",
        }
    return json.loads(latest.read_text(encoding="utf-8"))

@app.post("/api/lake/analyze", dependencies=[Depends(require_admin_auth)])
def lake_analyze_run(execute: bool = False):
    """Run W-ANALYZE coverage/quality intelligence."""
    from core.workers.base import get_worker

    result = get_worker("W-ANALYZE").run(dry_run=not execute)
    return result.model_dump()

@app.get("/api/lake/qasynth", dependencies=[Depends(require_admin_auth)])
def lake_qasynth_status():
    """Latest QA synthesis export report."""
    from core.paths import LAKE_ROOT
    import json

    latest = LAKE_ROOT / "QASYNTH_LATEST.json"
    if not latest.exists():
        return {"ok": False, "message": "No synth run yet. POST /api/lake/qasynth?execute=true"}
    return json.loads(latest.read_text(encoding="utf-8"))

@app.post("/api/lake/qasynth", dependencies=[Depends(require_admin_auth)])
def lake_qasynth_run(execute: bool = False, target: int = 62500):
    """Run W-QASYNTH multilingual expert QA synthesis (S7 default ≥50k train)."""
    from core.workers.base import get_worker

    result = get_worker("W-QASYNTH").run(dry_run=not execute, target_min_total=target)
    return result.model_dump()

@app.get("/api/lake/kg", dependencies=[Depends(require_admin_auth)])
def lake_kg_status():
    """Latest knowledge graph build report (W-KGBUILD)."""
    from core.paths import DATASETS_DIR, LAKE_ROOT
    import json

    for path in (DATASETS_DIR / "KG_LATEST.json", LAKE_ROOT / "KG_LATEST.json"):
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if "meta" in data:
                return {"ok": True, **(data.get("meta") or {}), "path": str(path)}
            return {"ok": True, **data, "path": str(path)}
    return {"ok": False, "message": "No KG build yet. POST /api/lake/kg?execute=true"}

@app.post("/api/lake/kg", dependencies=[Depends(require_admin_auth)])
def lake_kg_run(execute: bool = False, write_seed: bool = False):
    """Run W-KGBUILD automated knowledge graph construction (S8)."""
    from core.workers.base import get_worker

    result = get_worker("W-KGBUILD").run(
        dry_run=not execute,
        write_platform_seed=write_seed,
    )
    return result.model_dump()

@app.get("/api/lake/tokenizer", dependencies=[Depends(require_admin_auth)])
def lake_tokenizer_status():
    """Latest domain tokenizer report (W-TOKEN)."""
    from core.paths import TOKENIZER_DIR
    import json

    latest = TOKENIZER_DIR / "TOKENIZER_LATEST.json"
    if not latest.exists():
        return {"ok": False, "message": "No tokenizer yet. POST /api/lake/tokenizer?execute=true"}
    return json.loads(latest.read_text(encoding="utf-8"))

@app.post("/api/lake/tokenizer", dependencies=[Depends(require_admin_auth)])
def lake_tokenizer_run(execute: bool = False, vocab_size: int = 32000, version: str = "v0.1"):
    """Run W-TOKEN agriculture SentencePiece training (S9 default 32k vocab)."""
    from core.workers.base import get_worker

    result = get_worker("W-TOKEN").run(
        dry_run=not execute,
        vocab_size=vocab_size,
        version=version,
    )
    return result.model_dump()

@app.get("/api/lake/pretrain", dependencies=[Depends(require_admin_auth)])
def lake_pretrain_status():
    """Latest Mini pretrain/smoke report (W-PRETRAIN)."""
    from core.paths import MODELS_DIR
    import json

    latest = MODELS_DIR / "PRETRAIN_LATEST.json"
    param = MODELS_DIR / "PARAM_COUNT.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    if param.exists():
        return {"ok": True, "param_count": json.loads(param.read_text(encoding="utf-8"))}
    return {"ok": False, "message": "No pretrain run yet. POST /api/lake/pretrain?execute=true"}

@app.post("/api/lake/pretrain", dependencies=[Depends(require_admin_auth)])
def lake_pretrain_run(
    execute: bool = False,
    steps: int = 200,
    mode: str = "domain",
    seed: int = 42,
    batch_size: int = 8,
):
    """Run W-PRETRAIN domain pretrain (S11 v0.2-base) or smoke."""
    from core.workers.base import get_worker

    result = get_worker("W-PRETRAIN").run(
        dry_run=not execute,
        mode=mode,
        steps=steps,
        seed=seed,
        batch_size=batch_size,
    )
    return result.model_dump()

@app.get("/api/lake/sft", dependencies=[Depends(require_admin_auth)])
def lake_sft_status():
    """Latest Mini SFT report (W-SFT v0.3/v0.4)."""
    from core.paths import MODELS_DIR
    import json

    latest = MODELS_DIR / "SFT_LATEST.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    return {"ok": False, "message": "No SFT run yet. POST /api/lake/sft?execute=true"}

@app.post("/api/lake/sft", dependencies=[Depends(require_admin_auth)])
def lake_sft_run(
    execute: bool = False,
    steps_v03: int = 120,
    steps_v04: int = 120,
    seed: int = 42,
    batch_size: int = 4,
    max_train: int = 4000,
    max_val: int = 400,
):
    """Run W-SFT instruction + agri-QA fine-tune (S12 v0.3-instruct → v0.4-agri-qa)."""
    from core.workers.base import get_worker

    result = get_worker("W-SFT").run(
        dry_run=not execute,
        steps_v03=steps_v03,
        steps_v04=steps_v04,
        seed=seed,
        batch_size=batch_size,
        max_train=max_train,
        max_val=max_val,
    )
    return result.model_dump()

@app.get("/api/lake/eval", dependencies=[Depends(require_admin_auth)])
def lake_eval_status():
    """Latest Mini eval scorecard (W-EVAL)."""
    from core.paths import EVAL_DIR
    import json

    latest = EVAL_DIR / "EVAL_LATEST.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    return {"ok": False, "message": "No eval run yet. POST /api/lake/eval?execute=true"}

@app.post("/api/lake/eval", dependencies=[Depends(require_admin_auth)])
def lake_eval_run(
    execute: bool = False,
    version: str = "v0.4",
    profile: str = "default",
    seed: int = 42,
    max_new_tokens: int = 28,
    max_gold: Optional[int] = None,
):
    """Run W-EVAL gold + probes + gates (S13). ok=false when gates fail."""
    from core.workers.base import get_worker

    result = get_worker("W-EVAL").run(
        dry_run=not execute,
        version=version,
        gate_profile=profile,
        seed=seed,
        max_new_tokens=max_new_tokens,
        max_gold=max_gold,
    )
    return result.model_dump()

@app.get("/api/lake/quant", dependencies=[Depends(require_admin_auth)])
def lake_quant_status():
    """Latest Mini quantization report (W-QUANT)."""
    from core.paths import MODELS_DIR
    import json

    latest = MODELS_DIR / "QUANT_LATEST.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    return {"ok": False, "message": "No quant run yet. POST /api/lake/quant?execute=true"}

@app.post("/api/lake/quant", dependencies=[Depends(require_admin_auth)])
def lake_quant_run(
    execute: bool = False,
    version: str = "v0.4",
    include_int4: bool = True,
    seed: int = 42,
    latency_runs: int = 6,
):
    """Run W-QUANT INT8/INT4 export + size/latency benchmarks (S14)."""
    from core.workers.base import get_worker

    result = get_worker("W-QUANT").run(
        dry_run=not execute,
        version=version,
        include_int4=include_int4,
        seed=seed,
        latency_runs=latency_runs,
    )
    return result.model_dump()

@app.get("/api/lake/deploy", dependencies=[Depends(require_admin_auth)])
def lake_deploy_status():
    """Latest Mini deploy package / version registry (W-DEPLOY)."""
    from core.paths import MODELS_DIR
    import json

    latest = MODELS_DIR / "DEPLOY_LATEST.json"
    reg = MODELS_DIR / "VERSION_REGISTRY.json"
    out: dict = {}
    if latest.exists():
        out = json.loads(latest.read_text(encoding="utf-8"))
    if reg.exists():
        out["registry"] = json.loads(reg.read_text(encoding="utf-8"))
    if out:
        return out
    return {"ok": False, "message": "No deploy package yet. POST /api/lake/deploy?execute=true"}

@app.post("/api/lake/deploy", dependencies=[Depends(require_admin_auth)])
def lake_deploy_run(
    execute: bool = False,
    version: str = "v0.4",
    tag: str = "v0.5-quant",
    force: bool = True,
    include_quant: bool = True,
    reasoning_lite: bool = True,
):
    """Run W-DEPLOY package-only publish (S14)."""
    from core.workers.base import get_worker

    result = get_worker("W-DEPLOY").run(
        dry_run=not execute,
        source_version=version,
        tag=tag,
        force=force,
        include_quant=include_quant,
        reasoning_lite=reasoning_lite,
    )
    return result.model_dump()

@app.get("/api/lake/infer", dependencies=[Depends(require_admin_auth)])
def lake_infer_status():
    """Latest Mini inference report (W-INFER)."""
    from core.paths import INFERENCE_DIR
    import json

    latest = INFERENCE_DIR / "INFER_LATEST.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    return {"ok": False, "message": "No infer run yet. POST /api/lake/infer?execute=true"}

@app.post("/api/lake/infer", dependencies=[Depends(require_admin_auth)])
def lake_infer_run(
    execute: bool = False,
    query: str = "How do I manage pink bollworm in cotton with IPM in Maharashtra?",
    mode: str = "grounded",
    crop: Optional[str] = None,
    location: str = "Pune",
    version: str = "auto",
    enable_web: bool = False,
    enable_agents: bool = True,
    max_new_tokens: int = 40,
    seed: int = 42,
):
    """Run W-INFER grounded chain: intent → RAG → Mini → validate (S15)."""
    from core.workers.base import get_worker

    result = get_worker("W-INFER").run(
        dry_run=not execute,
        query=query,
        mode=mode,
        crop=crop,
        location=location,
        version=version,
        enable_web=enable_web,
        enable_agents=enable_agents,
        max_new_tokens=max_new_tokens,
        seed=seed,
    )
    return result.model_dump()

@app.get("/api/tools")
def list_external_tools():
    return {"tools": tool_registry.list_tools()}

@app.post("/api/tools/{tool_name}")
def run_external_tool(tool_name: str, params: Optional[dict] = None):
    result = tool_registry.run(tool_name, params or {})
    if not result.get("ok") and result.get("error", "").startswith("Unknown tool"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result

@app.post("/api/vision/diagnose")
async def diagnose_leaf_image(
    file: Optional[UploadFile] = File(None),
    crop_hint: Optional[str] = Form(None),
    query: Optional[str] = Form(None),
    language: Optional[str] = Form("mr"),
    temperature: Optional[float] = Form(None),
    humidity: Optional[float] = Form(None),
    session_id: Optional[str] = Form("default_user"),
):
    """Vision AI endpoint for plant disease classification from uploaded leaf images."""
    filename = file.filename if file else "leaf_sample.jpg"
    image_bytes = await file.read() if file else None

    env_context = None
    if temperature is not None or humidity is not None:
        env_context = {
            "temperature": float(temperature) if temperature is not None else 28.0,
            "humidity": float(humidity) if humidity is not None else 70.0,
        }

    # Phase A2: cv2/numpy decode + CNN inference are CPU-bound; run them in the
    # threadpool so one large upload cannot freeze the event loop for all requests.
    from fastapi.concurrency import run_in_threadpool

    result = await run_in_threadpool(
        vision_classifier.diagnose_image,
        image_bytes=image_bytes,
        filename=filename,
        crop_hint=crop_hint,
        query=query,
        environmental_context=env_context,
        language=language or "mr",
    )
    sid = (session_id or "default_user").strip() or "default_user"
    try:
        from products.farmer.llm.memory_store import user_memory_store

        disease_name = result.get("disease") or result.get("disease_id") or crop_hint or filename
        conf = result.get("confidence", result.get("confidence_pct", "-"))
        user_memory_store.update_vision_diagnosis(sid, f"{disease_name} (conf={conf})")
        if isinstance(result, dict):
            result["session_id"] = sid
            result["vision_memory_saved"] = True
    except Exception:
        pass
    return result

@app.post("/api/soil/ocr")
def process_soil_health_card(raw_ocr_text: Optional[str] = Form(None)):
    """OCR processing endpoint for Soil Health Cards."""
    sample_text = raw_ocr_text or "pH: 7.4, EC: 0.45, Organic Carbon: 0.52%, Nitrogen: 180 kg/ha, Phosphorus: 22 kg/ha, Potassium: 280 kg/ha"
    result = ocr_processor.process_soil_card(sample_text)
    return result

@app.get("/api/live/weather")
def get_weather(location: str = "Pune"):
    return weather_feed.get_weather(location)

@app.get("/api/live/market")
def get_market(crop: Optional[str] = None, district: Optional[str] = None):
    """Labeled market payload: mode/source provenance so stale KB snapshots are never
    mistaken for live Agmarknet data (honesty contract)."""
    records = market_feed.get_market_prices(crop=crop, district=district)
    if not records:
        return {
            "mode": "not_found",
            "source": None,
            "acquisition_mode": "unavailable",
            "disclaimer": "No market data — not live Agmarknet",
            "records": [],
            "note": (
                f"No price rows matched crop={crop!r} district={district!r}. "
                "Try a nearby mandi or check spelling (English or Marathi)."
            ),
        }
    is_live = any(
        m.get("acquisition_mode") == "live_api"
        or m.get("source_mode") == "live"
        or m.get("source") == "data.gov.in"
        or "live" in str(m.get("source", "")).lower()
        for m in records
    )
    if is_live:
        return {"mode": "live", "source": "data.gov.in/Agmarknet", "acquisition_mode": "live_api", "records": records}
    dates = sorted({str(m.get("date")) for m in records if m.get("date")})
    return {
        "mode": "local_kb_snapshot",
        "source": "local open-market snapshot (Agmarknet-style)",
        "acquisition_mode": "local_kb_fallback",
        "disclaimer": "Local curated KB snapshot — not live Agmarknet; set DATA_GOV_IN_API_KEY for live",
        "as_of_label": dates[-1] if dates else None,
        "records": records,
        "note": "Snapshot prices, not today's mandi rates. Verify with local APMC before selling.",
    }

@app.get("/api/live/iot")
def get_iot_telemetry(farm_id: str = "FARM_101"):
    return iot_feed.get_sensor_telemetry(farm_id)

@app.get("/api/live/satellite")
def get_satellite_telemetry(farm_id: str = "FARM_101", crop: str = "Pomegranate"):
    return satellite_feed.get_satellite_indices(farm_id=farm_id, crop_name=crop)

@app.post("/api/predict/yield")
@app.post("/api/predictive/yield")
def predict_crop_yield(req: YieldPredictRequest):
    return yield_model.predict_yield(
        crop=req.crop,
        acreage=req.acreage,
        N_status=req.N_status,
        P_status=req.P_status,
        K_status=req.K_status,
        irrigation_quality=req.irrigation_quality
    )

@app.post("/api/predict/irrigation")
@app.post("/api/predictive/irrigation")
def predict_irrigation_schedule(req: IrrigationPredictRequest):
    return irrigation_model.calculate_water_requirement(
        crop=req.crop,
        acreage=req.acreage,
        temperature_c=req.temperature_c,
        humidity_pct=req.humidity_pct
    )

@app.post("/api/predict/fertilizer")
@app.post("/api/predictive/fertilizer")
def predict_fertilizer_schedule(req: FertilizerPredictRequest):
    return fertilizer_planner.calculate_fertilizer_bags(
        crop=req.crop,
        acreage=req.acreage,
        N_kg_ha=req.N_kg_ha,
        P_kg_ha=req.P_kg_ha,
        K_kg_ha=req.K_kg_ha
    )

@app.get("/api/memory/{farm_id}")
def get_farm_memory(farm_id: str):
    farm = farm_memory_store.get_farm(farm_id)
    if not farm:
        raise HTTPException(status_code=404, detail=f"Farm ID {farm_id} not found.")
    return farm

@app.get("/api/knowledge/graph/{crop}")
def get_crop_graph(crop: str):
    return graph_rag.get_crop_ecosystem(crop)

@app.post("/api/workflows/audit")
def audit_farm_workflows(farm_id: str = "FARM_101"):
    return workflow_engine.run_farm_health_checks(farm_id)


# --- Unified React OS dashboard data (live when available, else managed static) ---
@app.get("/api/ui/bootstrap")
@app.get("/api/ui/farm")
@app.get("/api/ui/advisor")
def ui_bootstrap(farm_id: str = "FARM_101"):
    return ui_dashboard.bootstrap(farm_id=farm_id)

@app.get("/api/ui/live")
@app.get("/api/ui/market")
@app.get("/api/ui/iot")
def ui_live_feeds(farm_id: str = "FARM_101", location: str = "Solapur", crop: str = "Pomegranate"):
    return ui_dashboard.live_feeds(farm_id=farm_id, location=location, crop=crop)

@app.get("/api/ui/vision/samples")
def ui_vision_samples():
    return ui_dashboard.vision_samples()

@app.get("/api/ui/graph/{crop}")
def ui_graph(crop: str):
    return ui_dashboard.graph_for_ui(crop)

@app.post("/api/ui/soil")
def ui_soil_plan(payload: dict = Body(default={})):
    body = payload or {}
    return ui_dashboard.soil_plan(
        crop=body.get("crop") or "Pomegranate",
        acreage=float(body.get("acreage") or body.get("acres") or 2.5),
        soil_text=body.get("soil_text"),
        farm_id=body.get("farm_id") or "FARM_101",
    )

@app.post("/api/ui/predict")
@app.get("/api/ui/predictive")
@app.post("/api/ui/predictive")
def ui_predict(payload: dict = Body(default={})):
    body = payload or {}
    return ui_dashboard.predictive(
        crop=body.get("crop") or "Pomegranate",
        acreage=float(body.get("acreage") or body.get("acres") or 2.5),
        temperature_c=float(body.get("temperature_c") or 30),
        humidity_pct=float(body.get("humidity_pct") or 75),
        farm_id=body.get("farm_id") or "FARM_101",
    )

@app.get("/api/ui/taxonomy")
def ui_taxonomy():
    return ui_dashboard.taxonomy_bundle()

@app.get("/api/ui/factory")
def ui_factory():
    return ui_dashboard.factory_status()

@app.post("/api/ui/rag")
def ui_rag(payload: dict = Body(default={})):
    body = payload or {}
    return ui_dashboard.rag_explorer(
        query=body.get("query") or "",
        crop=body.get("crop"),
        top_k=int(body.get("top_k") or 8),
        enable_web=bool(body.get("enable_web", True)),
        enable_tools=bool(body.get("enable_tools", True)),
    )


# --- React OS UI (built assets from ui/web) ---
if UI_PUBLIC.exists():
    # public images (field aerial, leaf samples) available at /leaves/*, /field-aerial.jpg
    app.mount("/leaves", StaticFiles(directory=str(UI_PUBLIC / "leaves")), name="leaf-images")

    @app.get("/field-aerial.jpg")
    def field_aerial():
        p = UI_PUBLIC / "field-aerial.jpg"
        if p.exists():
            return FileResponse(p)
        raise HTTPException(404, "field image missing")


@app.get("/ui")
@app.get("/ui/")
@app.get("/dashboard")
def serve_ui_root():
    index = UI_DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    raise HTTPException(
        status_code=503,
        detail="UI not built. From repo: cd ui/web && npm install && npm run build",
    )


@app.get("/ui/{asset_path:path}")
def serve_ui_assets(asset_path: str):
    """SPA fallback for nested client routes with path traversal protection."""
    try:
        candidate = (UI_DIST / asset_path).resolve()
        if candidate.is_relative_to(UI_DIST.resolve()) and candidate.is_file():
            return FileResponse(candidate)
    except Exception:
        pass
    index = UI_DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    raise HTTPException(404, "UI asset not found")


# --- Bulk QA Architect API Endpoints ---
class BulkQARequest(BaseModel):
    queries: Optional[list[dict]] = None
    fast_mode: Optional[bool] = True
    location: Optional[str] = "Pune"

@app.post("/api/bulk-qa", dependencies=[Depends(require_admin_auth)])
def run_bulk_qa_api(payload: BulkQARequest = Body(default={})):
    """Run bulk benchmark queries using KrushiBulkTester and export reports."""
    try:
        from core.eval.bulk_tester import run_bulk_eval
        return run_bulk_eval()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk evaluation failed: {e}") from e

@app.get("/api/bulk-qa/latest", dependencies=[Depends(require_admin_auth)])
def get_latest_bulk_qa():
    """Fetch latest cached bulk evaluation results or return error."""
    from pathlib import Path
    import json
    csv_path = Path("bulk_report.csv")
    json_path = Path("bulk_queries.json")
    if not csv_path.exists() or not json_path.exists():
        raise HTTPException(404, "No recent bulk report found. Run POST /api/bulk-qa first.")

    with open(json_path, "r", encoding="utf-8") as f:
        queries = json.load(f)

    return {
        "status": "ready",
        "total_queries": len(queries),
        "html_report": "/api/bulk-qa/report.html",
        "csv_report": "/api/bulk-qa/report.csv",
    }

@app.get("/api/bulk-qa/report.html", dependencies=[Depends(require_admin_auth)])
def download_bulk_qa_html():
    from pathlib import Path
    p = Path("bulk_report.html")
    if p.exists():
        return FileResponse(p, media_type="text/html")
    raise HTTPException(404, "bulk_report.html not found")

@app.get("/api/bulk-qa/report.csv", dependencies=[Depends(require_admin_auth)])
def download_bulk_qa_csv():
    from pathlib import Path
    p = Path("bulk_report.csv")
    if p.exists():
        return FileResponse(p, media_type="text/csv", filename="bulk_report.csv")
    raise HTTPException(404, "bulk_report.csv not found")

