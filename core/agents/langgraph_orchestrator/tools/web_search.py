"""LangGraph search workers: bounded async acquisition, explicit provenance."""
from __future__ import annotations

import asyncio
import time

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from core.agents.langgraph_orchestrator.web_grounding import (
    MAX_WEB_RESULTS, build_sources_block, build_web_brief, build_web_citations,
    generate_web_queries, is_live_evidence, search_freshness, utc_now_iso,
)
from products.farmer.knowledge.search_service import search_service, public_url, SearchResponse


async def _run_search(inp: ToolWorkerInput, kind: str) -> ToolResult:
    payload = inp.get("payload") or {}
    query = str(payload.get("query") or "").strip()
    prefix = "IMAGE" if kind == "images" else "WEB"
    if inp.get("enable_web") is False:
        return ToolResult(status="unavailable", evidence_class="unavailable", error_code=f"{prefix}_DISABLED")
    if not query:
        return ToolResult(status="unavailable", evidence_class="unavailable", error_code=f"{prefix}_EMPTY_QUERY")
    deadline = inp.get("deadline_monotonic")
    budget = min(8., float(deadline) - time.monotonic() - .1) if deadline is not None else 8.
    if budget <= 0:
        return ToolResult(status="unavailable", evidence_class="unavailable", error_code=f"{prefix}_TIMEOUT")
    farm = inp.get("farm_profile") or {}
    location = farm.get("location") or {}
    queries = [query[:400]] if kind == "images" else generate_web_queries(
        query, intents=payload.get("intents") or [], entities=payload.get("entities") or {},
        district=location.get("district") if isinstance(location, dict) else None,
        language=inp.get("language") or "mr")

    async def fetch(q):
        try:
            return await asyncio.wait_for(search_service.search(
                q, kind=kind, max_results=4, timeout=budget, freshness=search_freshness(query)), budget)
        except asyncio.TimeoutError:
            return SearchResponse(error_code=f"{prefix}_TIMEOUT")
        except Exception:
            return SearchResponse(error_code="SEARCH_PROVIDER_ERROR")

    # Successful siblings survive a failure. HTTP cancellation leaves no worker threads.
    responses = await asyncio.gather(*(fetch(q) for q in queries))
    rows = [r for response in responses for r in response.results]
    unique = {}
    excluded = 0
    for r in rows:
        valid = (is_live_evidence(r) if kind == "web" else
                 isinstance(r, dict) and r.get("acquisition_mode") == "live_api" and
                 public_url(r.get("image_url")) and public_url(r.get("source_page_url")))
        if not valid:
            excluded += 1
            continue
        unique.setdefault(r.get("image_url") or public_url(r.get("url")), r)
    results = list(unique.values())[:MAX_WEB_RESULTS]
    fetched_at = utc_now_iso()
    data = {"queries": queries, "results": results, "fetched_at": fetched_at,
            "excluded_non_evidence": excluded,
            "attempts": [a for response in responses for a in response.attempts],
            "capabilities": sorted({response.capability for response in responses if response.results}),
            "partial": any(response.error_code for response in responses),
            "errors": [response.error_code for response in responses if response.error_code],
            "claim_verification": "not_performed"}
    if not results:
        return ToolResult(status="unavailable", data=data, evidence_class="unavailable",
                          error_code=next((r.error_code for r in responses if r.error_code), f"{prefix}_NO_LIVE_RESULTS"))
    if kind == "images":
        data["images"] = results
        # Image metadata does not provide evidence for textual claims or diagnoses.
        return ToolResult(status="ok", data=data, evidence_class="live_api")
    data.update(brief=build_web_brief(results, fetched_at), sources_block=build_sources_block(results, fetched_at))
    return ToolResult(status="ok", data=data, evidence_class="live_api",
                      citations=build_web_citations(results, fetched_at))


async def run_web_search_tool(inp: ToolWorkerInput) -> ToolResult:
    return await _run_search(inp, "web")


async def run_image_search_tool(inp: ToolWorkerInput) -> ToolResult:
    return await _run_search(inp, "images")
