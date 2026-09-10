"""Offline provider contracts and real LangGraph/SQLite lifecycle regressions."""
import asyncio
import json
import time
import httpx
import pytest
from products.farmer.knowledge.search_service import SearchService, SearchResponse, public_url
from core.agents.langgraph_orchestrator.web_grounding import generate_web_queries, build_web_citations
from core.agents.langgraph_orchestrator.tools.web_search import run_web_search_tool


def row(url="https://example.org/advisory"):
    return {"title": "Cotton advisory", "url": url, "description": "Inspect cotton plants weekly."}


def service(handler, **kwargs):
    return SearchService(brave_key="test-key", tavily_key="", transport=httpx.MockTransport(handler), **kwargs)


@pytest.mark.parametrize("url", ["javascript:alert(1)", "https://", "http://127.0.0.1/x", "http://10.1.2.3",
    "https://user:secret@example.org/a", "http://localhost/x", "http://a.internal", "http://[::1]/x",
    "https://example.org\n/x", "https://example.org:8000/a"])
def test_unsafe_source_urls_rejected(url):
    assert not public_url(url)


def test_preserve_question_and_future_year():
    from core.agents.langgraph_orchestrator.web_grounding import plan_needs_web_search
    q = "Compare drought resistant cotton research in 2031"
    assert generate_web_queries(q, language="en")[0] == q
    assert generate_web_queries("hello", language="en") == ["hello"]
    assert plan_needs_web_search([], q, [], web_enabled=True)[0]


@pytest.mark.asyncio
async def test_brave_request_dedup_cache_and_provenance():
    calls = []
    async def handler(request):
        calls.append(request)
        assert request.headers["X-Subscription-Token"] == "test-key"
        assert request.url.params["freshness"] == "pd"
        assert request.url.params["safesearch"] == "strict"
        return httpx.Response(200, json={"web": {"results": [row(), row()]}})
    s = service(handler, cache_ttl=60)
    a = await s.search("cotton", freshness="pd")
    original_time = a.results[0]["fetched_at"]
    assert len(a.results) == 1 and a.results[0]["evidence_scope"] == "search_excerpt"
    a.results[0]["title"] = "mutation"
    b = await s.search("cotton", freshness="pd")
    assert len(calls) == 1 and b.results[0]["title"] == "Cotton advisory"
    assert b.results[0]["cache_hit"] and b.results[0]["fetched_at"] == original_time
    citation = build_web_citations(b.results, "newer-query-time")[0]
    assert citation["fetched_at"] == original_time
    assert citation["published_at"] is None and citation["claim_verified"] is False


@pytest.mark.asyncio
async def test_retry_and_fallback_never_cites_generated_answer():
    calls = []
    async def handler(request):
        calls.append(request.url.host)
        if request.url.host == "api.search.brave.com":
            return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "secret"})
        assert request.url.host == "api.tavily.com"
        assert json.loads(request.content)["include_answer"] is False
        return httpx.Response(200, json={"answer": "Invented answer", "results": [
            {"title": "Research", "url": "https://example.org/research", "content": "Actual excerpt"}]})
    s = SearchService(brave_key="test", tavily_key="test", transport=httpx.MockTransport(handler))
    result = await s.search("cotton")
    assert calls == ["api.search.brave.com", "api.search.brave.com", "api.tavily.com"]
    assert result.results[0]["snippet"] == "Actual excerpt"
    assert "secret" not in repr(result) and "Invented answer" not in repr(result)


@pytest.mark.asyncio
async def test_keyless_capability():
    async def handler(request):
        return httpx.Response(200, json={"query": {"search": [{"title": "Cotton", "snippet": "A crop"}]}})
    s = SearchService(brave_key="", tavily_key="", transport=httpx.MockTransport(handler))
    assert (await s.search("cotton")).capability == "encyclopedia_lookup"
    result = await s.search("cotton", kind="images")
    assert not result.results and result.error_code == "IMAGE_SEARCH_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_image_source_and_asset_are_distinct():
    async def handler(request):
        assert request.url.path.endswith("images/search")
        return httpx.Response(200, json={"results": [{"title": "Cotton", "url": "https://example.org/page",
            "properties": {"url": "https://images.example.org/cotton.jpg", "width": 1200, "height": 800},
            "thumbnail": {"src": "https://images.example.org/thumb.jpg"}},
            {"title": "Unsafe", "url": "https://example.org/page", "properties": {"url": "http://127.0.0.1/a"}}]})
    result = await service(handler).search("cotton", kind="images")
    assert len(result.results) == 1
    r = result.results[0]
    assert r["source_page_url"] != r["image_url"]
    assert r["license"] is None and r["evidence_scope"] == "image_metadata"


@pytest.mark.asyncio
async def test_deadline_cancels_http():
    cancelled = asyncio.Event()
    async def handler(request):
        try:
            await asyncio.sleep(10)
        finally:
            cancelled.set()
    started = time.monotonic()
    result = await service(handler).search("cotton", timeout=.05)
    assert time.monotonic() - started < .5
    assert cancelled.is_set() and not result.results and result.error_code


@pytest.mark.asyncio
async def test_expired_worker_never_calls_provider(monkeypatch):
    async def bad(*args, **kwargs):
        pytest.fail("expired deadline must not start I/O")
    monkeypatch.setattr(SearchService, "search", bad)
    result = await run_web_search_tool({"payload": {"query": "latest cotton"}, "deadline_monotonic": time.monotonic()-1})
    assert result.error_code == "WEB_TIMEOUT"


@pytest.mark.asyncio
async def test_partial_queries_keep_success_and_filter_stubs(monkeypatch):
    async def fake(self, query, **kwargs):
        if query.startswith("latest"):
            return SearchResponse(error_code="SEARCH_TIMEOUT")
        r = {**row(), "snippet": "A real snippet", "acquisition_mode": "live_api"}
        return SearchResponse(results=[r, r, {**r, "is_synthetic_stub": True}])
    monkeypatch.setattr(SearchService, "search", fake)
    result = await run_web_search_tool({"language": "en", "payload": {"query": "latest cotton", "intents": ["crop"]}})
    assert result.status == "ok" and len(result.citations) == 1
    assert result.data["partial"] and result.data["excluded_non_evidence"] == 1


def test_default_option_and_image_routing():
    from core.agents.langgraph_orchestrator.planner_node import decide_planner, resolve_allowlisted_city
    from core.agents.langgraph_orchestrator.graph import route_after_planner
    decision = decide_planner("show cotton pictures", {"crops": ["Cotton"]}, {"known": False}, {"enable_web": None})
    assert "image_search" in decision.selected_tools and "vision" not in decision.selected_tools
    assert not decide_planner("show cotton pictures", {}, {}, {"enable_web": False}).selected_tools
    packets = route_after_planner({"selected_tools": ["web_search"], "options": {"enable_web": None}})
    assert all(p.arg["enable_web"] for p in packets)
    assert resolve_allowlisted_city([], {"known": True}, "") is None


def test_identity_keys_do_not_collide():
    from core.agents.langgraph_orchestrator.checkpointer import make_thread_id, parse_thread_id
    assert make_thread_id("a:b", "x", "s") != make_thread_id("a_b", "x", "s")
    assert parse_thread_id(make_thread_id("a:b", "x", "s:1"))["s"] == "s:1"


@pytest.mark.asyncio
async def test_sqlite_restart_interrupt_resume_refreshes_deadline(tmp_path):
    from core.agents.langgraph_orchestrator.checkpointer import CheckpointerFactory
    from core.agents.langgraph_orchestrator.graph import build_agri_graph
    from core.agents.langgraph_orchestrator.runner import run_agri_graph
    db = tmp_path / "checkpoints.sqlite"
    args = {"session_id": "resume", "farmer_id": "test", "language": "en",
            "farm_profile": {"known": False}, "options": {"enable_web": False, "use_local_llm": False}}
    async with CheckpointerFactory.get_sqlite_saver_cm(db) as saver:
        app = build_agri_graph(saver)
        first = await run_agri_graph("spray dosage", app=app, **args)
        assert first.kind == "INTERRUPTED"
        config = {"configurable": {"thread_id": first.thread_id}}
        await app.aupdate_state(config, {"options": {"enable_web": False, "use_local_llm": False, "deadline_monotonic": 0}})
    async with CheckpointerFactory.get_sqlite_saver_cm(db) as saver:
        second = await run_agri_graph("Cotton", resume="Cotton", app=build_agri_graph(saver), **args)
        assert second.kind == "COMPLETED"
        assert second.state["options"]["deadline_monotonic"] > time.monotonic()
        assert "Cotton" in second.state["entities"]["crops"]


def test_rag_rejects_offline_pointers():
    from products.farmer.knowledge.web_search import WebSearchProvider
    assert WebSearchProvider().to_rag_docs([{**row(), "snippet": "Pointer", "acquisition_mode": "curated_static"}]) == []


@pytest.mark.asyncio
async def test_market_local_reference_is_not_live(monkeypatch):
    from core.agents.langgraph_orchestrator.tools.market import run_market_tool, _market_agent
    monkeypatch.setattr(type(_market_agent), "execute", lambda *a: {
        "market_summary": {"found": True, "source_mode": "local_or_fallback", "average_modal_price_rs_quintal": 100}})
    result = await run_market_tool({"payload": {"entities": {"crops": ["Cotton"]}}})
    assert result.status == "ok" and result.evidence_class == "rag"
    assert result.citations[0]["acquisition_mode"] == "local_reference"


def test_vision_agent_passes_actual_bytes(monkeypatch):
    from products.farmer.agents.vision_agent import VisionAgent, vision_classifier
    captured = {}
    def diagnose(**kwargs):
        captured.update(kwargs)
        return {"image_bytes_used": True}
    monkeypatch.setattr(vision_classifier, "diagnose_image", diagnose)
    VisionAgent().execute("inspect leaf", {"image_bytes": b"test", "crop": "Cotton", "language": "en"})
    assert captured["image_bytes"] == b"test" and captured["crop_hint"] == "Cotton"


@pytest.mark.asyncio
async def test_image_graph_exposes_assets_without_text_grounding(monkeypatch):
    from core.agents.langgraph_orchestrator.graph import build_agri_graph
    from core.agents.langgraph_orchestrator.runner import run_agri_graph
    async def fake(self, query, **kwargs):
        assert kwargs["kind"] == "images"
        return SearchResponse(results=[{"title": "Cotton", "url": "https://example.org/page",
            "source_page_url": "https://example.org/page", "image_url": "https://example.org/photo.jpg",
            "acquisition_mode": "live_api"}], capability="image_search")
    monkeypatch.setattr(SearchService, "search", fake)
    outcome = await run_agri_graph("show cotton pictures", app=build_agri_graph(), language="en",
                                  farm_profile={"known": False}, options={"use_local_llm": False})
    assert outcome.kind == "COMPLETED"
    assert outcome.state["agent_outputs"]["image_search"]["data"]["images"]
    assert outcome.state["agent_outputs"]["image_search"]["data"]["images"][0]["source_page_url"] == "https://example.org/page"
    assert outcome.state["grounded"] is False
    joins = [t for t in outcome.state["trace_events"] if t["node"] == "node_join_tools"]
    assert len(joins) == 1 and "image_search" in joins[0]["active_tools"]


@pytest.mark.asyncio
async def test_uploaded_bytes_are_runtime_only(monkeypatch):
    from core.agents.langgraph_orchestrator.graph import build_agri_graph
    from core.agents.langgraph_orchestrator.runner import run_agri_graph
    from core.agents.langgraph_orchestrator.state import ToolResult
    import core.agents.langgraph_orchestrator.nodes as nodes
    captured = []
    async def fake(inp):
        captured.append(inp.get("image_bytes"))
        return ToolResult(status="unavailable", evidence_class="unavailable")
    monkeypatch.setattr(nodes, "run_tool", fake)
    app = build_agri_graph()
    result = await run_agri_graph("inspect attached image", image_bytes=b"private-image", app=app,
                                  farm_profile={"known": False}, options={"enable_web": False, "use_local_llm": False})
    assert result.kind == "COMPLETED" and captured == [b"private-image"]
    assert "image_bytes" not in result.state["options"]
    snapshot = await app.aget_state({"configurable": {"thread_id": result.thread_id}})
    assert b"private-image" not in repr(snapshot).encode()


def test_unverified_citations_do_not_display_supported_confidence():
    from products.farmer.services.response_contract import build_chat_response
    response = build_chat_response(query="research", answer="Excerpt", language="en", grounded=False,
                                   citations=[{"title": "Source", "url": "https://example.org"}])
    assert response["summary"]["confidence"]["basis"] == "sources_retrieved"
