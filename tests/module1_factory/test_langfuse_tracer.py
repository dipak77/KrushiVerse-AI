"""Langfuse tracer unit tests (offline, no credentials, no network).

Contract under test (core/observability/langfuse_tracer.py):
- Without SDK keys every helper is a silent no-op (never raises).
- With a client, spans/score calls carry scrubbed, bounded payloads.
- The LangGraph runner wires CallbackHandler + trace attributes via config.
"""

import importlib

import pytest

import core.observability.langfuse_tracer as tracer

KEYS = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_ENABLED")


@pytest.fixture()
def clean_env(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("LANGFUSE_BASE_URL", raising=False)
    monkeypatch.delenv("LANGFUSE_HOST", raising=False)
    yield


@pytest.fixture()
def reset_client():
    old_client, old_failed = tracer._client, tracer._client_failed
    tracer._client, tracer._client_failed = None, None
    try:
        yield
    finally:
        tracer._client, tracer._client_failed = old_client, old_failed


class _FakeSpan:
    def __init__(self):
        self.updates = []
        self.kwargs = None

    def update(self, *args, **kwargs):
        self.updates.append(kwargs)

    def end(self, *args, **kwargs):
        return None


class _FakeCM:
    def __init__(self, record, kwargs):
        self._record = record
        self._kwargs = kwargs
        self._span = _FakeSpan()

    def __enter__(self):
        self._record.append(self._kwargs)
        return self._span

    def __exit__(self, *args):
        return False


class _FakeClient:
    def __init__(self):
        self.spans = []
        self.scores = []
        self.flushed = 0

    def start_as_current_observation(self, **kwargs):
        return _FakeCM(self.spans, kwargs)

    def create_score(self, **kwargs):
        self.scores.append(kwargs)

    def get_current_trace_id(self):
        return "trace-test-123"

    def get_trace_url(self, trace_id):
        return f"https://langfuse.example/traces/{trace_id}"

    def flush(self):
        self.flushed += 1


def test_disabled_without_keys_is_noop(clean_env, reset_client):
    assert tracer.is_enabled() is False
    assert tracer.get_client() is None
    with tracer.trace_span("x", input="hi") as span:
        span.update(output="y")
    with tracer.trace_generation("g", model="m", input="hi"):
        pass
    assert tracer.current_trace_id() is None
    assert tracer.trace_url("abc") is None
    assert tracer.score_trace("abc", "s", 1) is False
    assert tracer.langchain_callbacks() == []
    tracer.flush()  # must not raise
    assert tracer.status()["enabled"] is False


def test_explicit_disable_wins_over_keys(monkeypatch, reset_client):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    monkeypatch.setenv("LANGFUSE_ENABLED", "false")
    assert tracer.is_enabled() is False
    assert tracer.get_client() is None


def test_span_scrubs_pii_and_truncates(clean_env, reset_client, monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    fake = _FakeClient()
    tracer._client = fake
    long_query = "call 9876543210 now " + "what is cotton dose? " * 200
    with tracer.trace_span("t", input=long_query, user_id="FARM_1") as span:
        span.update(output="ok")
    assert len(fake.spans) == 1
    sent = fake.spans[0]["input"]
    assert "9876543210" not in sent
    assert "[REDACTED_PHONE]" in sent
    assert len(sent) <= 2100


def test_score_trace_forwards(clean_env, reset_client, monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    fake = _FakeClient()
    tracer._client = fake
    assert tracer.score_trace("tid-1", "user_rating", 2.0, comment="c") is True
    assert fake.scores[0]["trace_id"] == "tid-1"
    assert fake.scores[0]["value"] == 2.0
    assert tracer.score_trace(None, "user_rating", 2.0) is False


def test_status_reports_honestly(clean_env, reset_client):
    st = tracer.status()
    assert st["enabled"] is False
    assert st["sdk_version"] != "missing"  # SDK installed in this env
    assert st["init_error"] is None


@pytest.mark.asyncio
async def test_runner_wires_callbacks_and_trace_attributes(monkeypatch, clean_env, reset_client):
    """run_agri_graph passes CallbackHandler + langfuse_* metadata in config."""
    import sys
    from types import SimpleNamespace

    from core.agents.langgraph_orchestrator import runner

    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    fake = _FakeClient()
    tracer._client = fake

    sentinel = object()

    class _FakeHandler:
        def __init__(self, *args, **kwargs):
            pass

    langchain_mod = importlib.import_module("langfuse.langchain")
    monkeypatch.setattr(langchain_mod, "CallbackHandler", _FakeHandler, raising=False)

    seen = {}

    class _FakeApp:
        def get_state(self, config):
            seen["get_state_config"] = config
            return SimpleNamespace(values={}, tasks=(), next=None)

        async def aget_state(self, config):
            return self.get_state(config)

        async def aupdate_state(self, config, values):
            return None

        async def ainvoke(self, payload, config=None, context=None):
            seen["config"] = config
            seen["payload"] = payload
            return {}

    out = await runner.run_agri_graph(
        "cotton dose?", language="mr", farmer_id="FARM_7", app=_FakeApp()
    )
    assert out.kind == "COMPLETED"
    config = seen["config"]
    assert len(config["callbacks"]) == 1
    assert isinstance(config["callbacks"][0], _FakeHandler)
    assert config["metadata"]["langfuse_session_id"]
    assert config["metadata"]["langfuse_user_id"] == "FARM_7"
    assert "langgraph" in config["metadata"]["langfuse_tags"]


@pytest.mark.asyncio
async def test_runner_omits_callbacks_when_disabled(clean_env, reset_client):
    from types import SimpleNamespace

    from core.agents.langgraph_orchestrator import runner

    seen = {}

    class _FakeApp:
        def get_state(self, config):
            return SimpleNamespace(values={}, tasks=(), next=None)

        async def aget_state(self, config):
            return self.get_state(config)

        async def aupdate_state(self, config, values):
            return None

        async def ainvoke(self, payload, config=None, context=None):
            seen["config"] = config
            return {}

    out = await runner.run_agri_graph("cotton dose?", app=_FakeApp())
    assert out.kind == "COMPLETED"
    assert seen["config"].get("callbacks", []) == []
    # Metadata keys are still present (harmless without a handler).
    assert seen["config"]["metadata"]["langfuse_user_id"] == "FARM_101"
