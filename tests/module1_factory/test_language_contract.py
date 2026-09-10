"""Language and evidence regressions using real routing with stubbed model IO."""
import pytest
from core.inference.language_policy import resolve_response_language, language_matches
from core.inference.product_router import apply_product_route
from products.farmer.llm.generator import MarathiResponseSynthesizer


@pytest.mark.parametrize("query,preferred,expected", [
    ("कापूस फवारणी", "en", "en"), ("cotton irrigation", "hi", "hi"),
    ("cotton irrigation", "mr", "mr"), ("cotton irrigation", "auto", "en"),
    ("फसल में क्या समस्या है", None, "hi"), ("पिकासाठी काय करावे", "auto", "mr"),
    ("cotton", "en-IN", "en"),
])
def test_language_resolution(query, preferred, expected):
    assert resolve_response_language(query, preferred) == expected


@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_model_router_forwards_explicit_language(language):
    class Generator:
        def generate_chat_response(self, query, **kwargs):
            self.args = kwargs
            return {"answer": "stub", "neural_used": True}
    model = Generator()
    apply_product_route(model, "कापूस फवारणी", language=language)
    assert model.args["language"] == language


def test_localized_template_does_not_leak_marathi():
    synth = MarathiResponseSynthesizer()
    outputs = {"crop": {"summary_mr": "ही माहिती मराठीत आहे.", "summary_en": "Inspect crop leaves.", "summary_hi": "फसल की पत्तियां जांचें।"}}
    for language, phrase in [("en", "Inspect crop leaves"), ("hi", "फसल की पत्तियां")]:
        result = synth.synthesize("crop guidance", outputs, language=language, use_local_llm=False)
        assert phrase in result
        assert "मराठीत" not in result


def test_research_fallback_does_not_invent_findings():
    result = MarathiResponseSynthesizer().synthesize("latest drought research", {}, language="en", use_local_llm=False)
    assert "source evidence" in result
    assert "QTL" not in result


def test_postprocessor_keeps_english_and_does_not_invent_reasoning():
    from core.inference.standalone_generator import refine_premium_chat_response
    result = refine_premium_chat_response("Inspect the crop and check soil moisture before irrigation.", "", "agri", query="cotton irrigation", language="en")
    assert result["think"] == ""
    assert result["answer"].startswith("Inspect")
    wrong = refine_premium_chat_response("ही माहिती मराठीत आहे. पिकाची माहिती तपासा.", "", "agri", query="cotton", language="en")
    assert wrong["language_status"] == "mismatch_rejected"
    assert language_matches(wrong["answer"], "en")


def test_citation_provenance_survives_contract():
    from products.farmer.services.response_contract import build_chat_response
    result = build_chat_response(query="research", answer="Source excerpt", language="en", grounded=False,
        citations=[{"title": "Source", "url": "https://example.org/paper", "source_id": "web_123", "content": "Actual indexed excerpt", "fetched_at": "2026-09-10T00:00:00Z"}])
    assert result["sources"][0]["id"] == "web_123"
    assert result["sources"][0]["excerpt"] == "Actual indexed excerpt"
    assert result["summary"]["confidence"]["score"] is None
    assert result["summary"]["confidence"]["basis"] == "sources_retrieved"


def test_long_evidence_keeps_language_instruction_and_current_question():
    from core.inference.language_policy import grounded_prompt_ids
    encode = lambda text: list(text.encode("utf-8"))
    result = grounded_prompt_ids(encode, "current cotton question", "en", "Evidence content " * 1000)
    prompt = bytes(result).decode("utf-8")
    assert len(result) <= 900
    assert "Respond in English" in prompt
    assert "current cotton question" in prompt
    assert "Evidence content" in prompt
    assert prompt.endswith("<|assistant|>\n")


def test_bridge_forwards_language_and_evidence_without_changing_question(monkeypatch):
    import core.inference.standalone_generator as module
    import factory.registry as registry
    from products.farmer.llm.mini_bridge import _run_production_18m
    class Generator:
        def generate_chat_response(self, query, **kwargs):
            self.query, self.kwargs = query, kwargs
            return {"answer": "Source-based answer", "neural_used": True}
    model = Generator()
    monkeypatch.setattr(module, "get_shared_generator", lambda *args: model)
    monkeypatch.setattr(registry, "resolve_checkpoint", lambda **kwargs: {})
    _run_production_18m("latest cotton research", language="en", max_new_tokens=200, version="production", rag_context="[source1] Retrieved evidence")
    assert model.query == "latest cotton research"
    assert model.kwargs["language"] == "en"
    assert model.kwargs["rag_context"] == "[source1] Retrieved evidence"


def test_template_does_not_reuse_previous_neural_metadata():
    synth = MarathiResponseSynthesizer()
    synth.last_meta = {"neural_used": True, "synthesizer": "local_mini_llm"}
    synth.synthesize("cotton guidance", {}, language="en", use_local_llm=False)
    assert not synth.last_meta.get("neural_used")


@pytest.mark.asyncio
async def test_graph_honors_english_for_marathi_query():
    from core.agents.langgraph_orchestrator.graph import build_agri_graph
    from core.agents.langgraph_orchestrator.runner import run_agri_graph
    result = await run_agri_graph("कापूस पिकाची माहिती", app=build_agri_graph(), language="en",
        farm_profile={"known": False}, options={"enable_web": False, "use_local_llm": False})
    assert result.kind == "COMPLETED"
    assert result.state["language"] == "en"
    assert language_matches(result.state["final_answer"], "en")


def test_full_farmer_endpoint_forwards_graph_and_continuation(monkeypatch):
    import products.farmer.main as module
    calls = []
    def capture(**kwargs):
        calls.append(kwargs)
        return {"answer": "ok"}
    monkeypatch.setattr(module.planner_agent, "plan_and_execute", capture)
    request = module.QueryRequest(query="cotton", language="en", session_id="s1", resume="cotton", enable_web=False, use_local_llm=False)
    assert module.process_farmer_query(request)["answer"] == "ok"
    assert calls[0]["use_langgraph"] is True
    assert calls[0]["session_id"] == "s1" and calls[0]["resume"] == "cotton"
    assert calls[0]["language"] == "en"
    assert calls[0]["enable_web"] is False and calls[0]["use_local_llm"] is False


@pytest.mark.asyncio
async def test_graph_english_clarification_and_resume():
    from core.agents.langgraph_orchestrator.graph import build_agri_graph
    from core.agents.langgraph_orchestrator.runner import run_agri_graph
    app = build_agri_graph()
    result = await run_agri_graph("what fertilizer should I use?", app=app, session_id="language-resume", language="en",
        farm_profile={"known": False}, options={"enable_web": False, "use_local_llm": False})
    assert result.kind == "INTERRUPTED"
    assert "crop" in result.state["final_answer"].lower()
    assert language_matches(result.state["final_answer"], "en")
    resumed = await run_agri_graph("cotton", resume="cotton", app=app, session_id="language-resume", language="en",
        farm_profile={"known": False}, options={"enable_web": False, "use_local_llm": False})
    assert resumed.kind in {"COMPLETED", "DEGRADED"}
    assert resumed.state["language"] == "en"
