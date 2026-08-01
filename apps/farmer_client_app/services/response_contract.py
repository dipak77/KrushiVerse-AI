"""Phase 7 Wave D — unified farmer chat response contract.

Every product chat path should return this shape so clients see one clear
contract: answer + model version + citations + safety + latency.
"""

from __future__ import annotations

import time
from typing import Any


SAFETY_FOOTER_MR = (
    "\n\n---\n"
    "⚠️ **सुरक्षा सूचना:** फवारणी/खत मात्रा लेबल व स्थानिक कृषी तज्ञांनुसार तपासा. "
    "PPE (मास्क, हातमोजे) वापरा. ही प्रणाली सामान्य मार्गदर्शन देते — वैयक्तिक प्रिस्क्रिप्शन नाही.\n"
    "📌 **सल्ला स्रोत:** ICAR / SAU / शासकीय व स्थानिक RAG संदर्भ (उपलब्ध असल्यास)."
)

SAFETY_FOOTER_EN = (
    "\n\n---\n"
    "⚠️ **Safety:** Follow label rates and local agri-expert advice. Use PPE. "
    "This system gives general guidance — not a personal prescription.\n"
    "📌 **Sources:** ICAR / SAU / government and local RAG citations when available."
)


def resolve_model_variant() -> dict[str, Any]:
    """Live registry production pointer."""
    out = {
        "model_family": "kv-agri-18m",
        "model_variant": "kv-agri-18m@production",
        "production_version": None,
        "checkpoint": None,
        "builder": "factory",
    }
    try:
        from factory.registry import production_version, resolve_checkpoint

        ver = production_version()
        res = resolve_checkpoint(version="production", stage="sft")
        out["production_version"] = ver
        out["model_variant"] = res.get("model_variant") or f"kv-agri-18m@{ver}"
        out["checkpoint"] = res.get("checkpoint_repo_relative") or res.get("checkpoint")
    except Exception as exc:
        out["registry_error"] = str(exc)
    return out


def ensure_safety_footer(answer: str, language: str = "mr") -> str:
    text = (answer or "").rstrip()
    if not text:
        return text
    # Avoid double footer
    if "सुरक्षा सूचना" in text or "**Safety:**" in text or "Safety:**" in text:
        return text
    lang = (language or "mr").lower()
    footer = SAFETY_FOOTER_MR if lang in ("mr", "marathi", "hi", "hindi") else SAFETY_FOOTER_EN
    return text + footer


def normalize_citations(citations: list | None, *, limit: int = 6) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for c in citations or []:
        if not isinstance(c, dict):
            continue
        out.append(
            {
                "title": c.get("title") or c.get("source") or c.get("origin") or "source",
                "source": c.get("source") or "",
                "origin": c.get("origin") or "",
                "url": c.get("url") or "",
                "score": c.get("score") or c.get("fusion_score"),
            }
        )
        if len(out) >= limit:
            break
    return out


def build_chat_response(
    *,
    query: str,
    answer: str,
    language: str = "mr",
    farm_id: str | None = None,
    crop: str | None = None,
    location: str | None = None,
    citations: list | None = None,
    chat_path: str = "api_query",
    engine: str | None = None,
    active_agents: list[str] | None = None,
    latency_ms: float | None = None,
    extra: dict[str, Any] | None = None,
    grounded: bool | None = None,
) -> dict[str, Any]:
    """Canonical product response for all farmer chat entrypoints."""
    model = resolve_model_variant()
    cites = normalize_citations(citations)
    final = ensure_safety_footer(answer, language=language)
    if grounded is None:
        grounded = bool(cites) or bool(active_agents)

    payload: dict[str, Any] = {
        "ok": bool(final and final.strip()),
        "query": query,
        "answer": final,
        "language": language,
        "farm_id": farm_id,
        "crop": crop,
        "location": location,
        "chat_path": chat_path,
        "engine": engine or "planner+rag+local_llm",
        "model_family": model["model_family"],
        "model_variant": model["model_variant"],
        "production_version": model.get("production_version"),
        "model_builder": model.get("builder"),
        "citations": cites,
        "n_sources": len(cites),
        "grounded": grounded,
        "active_agents": active_agents or [],
        "latency_ms": round(float(latency_ms), 1) if latency_ms is not None else None,
        "latency_budget_ms": {
            "target_p95": 2500,
            "note": "Text path target; live feeds may add network latency",
        },
        "safety": {
            "footer_applied": True,
            "disclaimer": "general_guidance_not_prescription",
        },
    }
    if extra:
        # Do not overwrite core contract keys
        for k, v in extra.items():
            if k not in payload:
                payload[k] = v
    return payload


class Timer:
    def __init__(self) -> None:
        self.t0 = time.perf_counter()

    def ms(self) -> float:
        return (time.perf_counter() - self.t0) * 1000.0
