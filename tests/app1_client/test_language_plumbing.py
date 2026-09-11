"""Language plumbing: explicit language must travel bridge -> router ->
model call, and compat handlers must forward + echo it.

Covers review findings: language dropped at compat handlers, and the
(model-call argument capture the review describes).
"""

import pytest


class _StubGen:
    def __init__(self):
        self.calls = []

    def generate_chat_response(self, query, **kwargs):
        self.calls.append({"query": query, **kwargs})
        return {
            "answer": "stub answer",
            "neural_used": True,
            "mode": "neural_agri",
            "response_language": kwargs.get("language", "mr"),
        }


@pytest.mark.parametrize("lang", ["en", "hi", "mr"])
def test_apply_product_route_forwards_language_to_model(lang):
    from core.inference.product_router import apply_product_route

    gen = _StubGen()
    apply_product_route(gen, "cotton bollworm control", language=lang)
    assert gen.calls, "model was never called"
    assert gen.calls[-1].get("language") == lang


def test_api_chat_alias_forwards_and_echoes_language(monkeypatch):
    import products.farmer.main as api_main
    from core.inference import product_router, standalone_generator

    gen = _StubGen()
    monkeypatch.setattr(standalone_generator, "get_shared_generator", lambda *a, **k: gen)
    seen = {}

    real_route = product_router.apply_product_route

    def _spy(g, query, **kwargs):
        seen.update(kwargs)
        return real_route(g, query, **kwargs)

    monkeypatch.setattr(product_router, "apply_product_route", _spy)
    # NOTE: api_chat_alias does `from ... import apply_product_route` inside
    # the handler, which rebinds from the source module at call time, so the
    # source-level patch above takes effect. get_shared_generator is imported
    # the same way.
    res = api_main.api_chat_alias(api_main.V3ChatRequest(query="cotton dose?", language="hi"))
    assert seen.get("language") == "hi", seen
    assert res["language"] == "hi"


def test_v3_chat_endpoint_forwards_and_echoes_language(monkeypatch):
    import products.farmer.main as api_main
    from core.inference import product_router, standalone_generator

    gen = _StubGen()
    monkeypatch.setattr(standalone_generator, "get_shared_generator", lambda *a, **k: gen)
    seen = {}
    real_route = product_router.apply_product_route

    def _spy(g, query, **kwargs):
        seen.update(kwargs)
        return real_route(g, query, **kwargs)

    monkeypatch.setattr(product_router, "apply_product_route", _spy)
    res = api_main.v3_chat_endpoint(api_main.V3ChatRequest(query="cotton dose?", language="en"))
    assert seen.get("language") == "en", seen
    assert res["language"] == "en"
