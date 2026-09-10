import os
from pathlib import Path
from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv

    _repo_root = Path(__file__).resolve().parent.parent.parent
    _env_file = _repo_root / ".env"
    if _env_file.is_file():
        load_dotenv(_env_file)
    else:
        load_dotenv()
except ImportError:
    pass

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _env_bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in ("1", "true", "yes", "on")


def _cors_origins() -> list[str]:
    """MWF Phase 4: no wildcard in production. Comma-separated CORS_ORIGINS env.

    Dev default allows local UI only. Set CORS_ORIGINS=* only for local debugging.
    """
    raw = (os.getenv("CORS_ORIGINS") or "").strip()
    if not raw:
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]
    if raw == "*":
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


class Settings(BaseModel):
    APP_NAME: str = "KrushiVerse-AI — Autonomous Agriculture Platform"
    VERSION: str = "10.2.0"
    DEFAULT_LANGUAGE: str = "mr"  # Marathi by default
    DATA_DIR: str = os.getenv("KRUSHI_DATA_DIR", os.path.join(_REPO_ROOT, "data"))
    CACHE_DIR: str = os.getenv("KRUSHI_CACHE_DIR", os.path.join(_REPO_ROOT, ".cache"))

    # MWF Phase 4 — public API surface
    ENV: str = os.getenv("ENV", os.getenv("APP_ENV", "development"))
    CORS_ORIGINS: list[str] = Field(default_factory=_cors_origins)
    CORS_ALLOW_CREDENTIALS: bool = _env_bool("CORS_ALLOW_CREDENTIALS", "false")
    # Prefer Node gateway (deploy/gateway or apps/krushiverse_chat_app) in production
    PUBLIC_VIA_GATEWAY_ONLY: bool = _env_bool("PUBLIC_VIA_GATEWAY_ONLY", "false")

    # Advanced RAG / web tools
    ENABLE_WEB_RAG: bool = _env_bool("ENABLE_WEB_RAG", "true")
    ENABLE_TOOL_RAG: bool = _env_bool("ENABLE_TOOL_RAG", "false")
    WEB_CACHE_TTL_SEC: int = int(os.getenv("WEB_CACHE_TTL_SEC", "300"))
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "4"))

    # Local LLM product integration (MWF Phase 1)
    # Default ON — production pointer is factory registry kv-agri-18m (not legacy v0.4)
    USE_MINI_LLM: bool = _env_bool("USE_MINI_LLM", "true")
    MINI_DEFAULT_MODE: str = os.getenv("MINI_DEFAULT_MODE", "instruct")
    MINI_MAX_NEW_TOKENS: int = int(os.getenv("MINI_MAX_NEW_TOKENS", "256"))
    # production | latest | 3.0.0 | kv-agri-18m@3.0.0 — resolved via factory.registry
    MINI_MODEL_VERSION: str = os.getenv("MINI_MODEL_VERSION", "production")
    MINI_MODEL_STAGE: str = os.getenv("MINI_MODEL_STAGE", "sft")
    MINI_TEMPERATURE: float = float(os.getenv("MINI_TEMPERATURE", "0.7"))
    MINI_TOP_P: float = float(os.getenv("MINI_TOP_P", "0.9"))

    # Stateful LangGraph Orchestration
    USE_LANGGRAPH: bool = _env_bool("USE_LANGGRAPH", "false")

    # Embeddings + Qdrant
    # backend: auto | hash | minilm | openai
    EMBEDDING_BACKEND: str = os.getenv("EMBEDDING_BACKEND", "auto")
    EMBEDDING_DIM: int = int(os.getenv("EMBEDDING_DIM", "384"))
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    ENABLE_DENSE_RAG: bool = _env_bool("ENABLE_DENSE_RAG", "true")
    QDRANT_URL: str | None = os.getenv("QDRANT_URL") or (
        f"http://{os.getenv('QDRANT_HOST')}:{os.getenv('QDRANT_PORT', '6333')}"
        if os.getenv("QDRANT_HOST")
        else None
    )
    QDRANT_API_KEY: str | None = os.getenv("QDRANT_API_KEY")
    QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "krushiverse_agri_kb")
    QDRANT_RECREATE: bool = _env_bool("QDRANT_RECREATE", "false")

    # Open data: data.gov.in / Agmarknet-style commodity prices
    DATA_GOV_IN_API_KEY: str | None = os.getenv("DATA_GOV_IN_API_KEY")
    DATA_GOV_IN_BASE_URL: str = os.getenv("DATA_GOV_IN_BASE_URL", "https://api.data.gov.in")
    # Public resource often used for daily Agmarknet commodity prices (override if changed)
    AGMARKNET_RESOURCE_ID: str = os.getenv(
        "AGMARKNET_RESOURCE_ID",
        "9ef84268-d588-465a-a308-a864a43d0070",
    )
    ENABLE_LIVE_AGMARKNET: bool = _env_bool("ENABLE_LIVE_AGMARKNET", "true")
    OPENDATA_CACHE_TTL_SEC: int = int(os.getenv("OPENDATA_CACHE_TTL_SEC", "600"))
    OPENDATA_TIMEOUT_SEC: float = float(os.getenv("OPENDATA_TIMEOUT_SEC", "10"))

    # Optional external API settings
    BRAVE_SEARCH_API_KEY: str | None = os.getenv("BRAVE_SEARCH_API_KEY")
    TAVILY_API_KEY: str | None = os.getenv("TAVILY_API_KEY")
    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")
    XAI_API_KEY: str | None = os.getenv("XAI_API_KEY")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    # When using xAI embeddings-compatible endpoint if available
    XAI_BASE_URL: str = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1")
    QDRANT_HOST: str | None = os.getenv("QDRANT_HOST")
    NEO4J_URI: str | None = os.getenv("NEO4J_URI")
    OPENWEATHER_API_KEY: str | None = os.getenv("OPENWEATHER_API_KEY")


settings = Settings()
