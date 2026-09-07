from __future__ import annotations

import importlib

from fastapi.testclient import TestClient


infer_module = importlib.import_module("serve.infer.app")
client = TestClient(infer_module.app)


class _StubGenerator:
    model_ready = True
    ckpt_loaded = "checkpoint_sft_final.pt"

    def generate_chat_response(self, query: str, **kwargs: object) -> dict[str, object]:
        self.last_kwargs = kwargs
        return {
            "answer": f"answer:{query}",
            "neural_used": True,
            "mode": "neural_agri",
            "latency_ms": 12,
        }


def test_health_does_not_load_model(monkeypatch):
    monkeypatch.setattr(
        infer_module,
        "get_generator",
        lambda: (_ for _ in ()).throw(AssertionError("health loaded model")),
    )
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_infer_requires_internal_key():
    response = client.post("/infer", json={"query": "cotton irrigation"})
    assert response.status_code == 403


def test_infer_uses_real_generator_contract(monkeypatch):
    generator = _StubGenerator()
    monkeypatch.setattr(infer_module, "get_generator", lambda: generator)
    infer_module._infer_cache = infer_module.TTLCache(maxsize=10, ttl=60)
    response = client.post(
        "/infer",
        headers={"X-Internal-Key": infer_module.INTERNAL_KEY},
        json={"query": "cotton irrigation", "force_neural": True},
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "answer:cotton irrigation"
    assert response.json()["neural_used"] is True


def test_infer_accepts_all_force_neural_options(monkeypatch):
    """F11: omitted/true/false force_neural all validate (bool contract);
    the requested language travels through the boundary."""
    generator = _StubGenerator()
    monkeypatch.setattr(infer_module, "get_generator", lambda: generator)
    infer_module._infer_cache = infer_module.TTLCache(maxsize=10, ttl=60)
    for body in (
        {"query": "cotton irrigation"},
        {"query": "cotton irrigation", "force_neural": True},
        {"query": "cotton irrigation", "force_neural": False},
    ):
        response = client.post(
            "/infer",
            headers={"X-Internal-Key": infer_module.INTERNAL_KEY},
            json=body,
        )
        assert response.status_code == 200, body
    response = client.post(
        "/infer",
        headers={"X-Internal-Key": infer_module.INTERNAL_KEY},
        json={"query": "kapus dose", "force_neural": False, "language": "mr"},
    )
    assert response.status_code == 200
    assert response.json()["language"] == "mr"
    assert generator.last_kwargs["language"] == "mr"


def test_readiness_fails_closed(monkeypatch):
    monkeypatch.setattr(
        infer_module,
        "get_generator",
        lambda: (_ for _ in ()).throw(RuntimeError("checkpoint missing")),
    )
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["model_loaded"] is False


def test_factory_eval_route_is_not_deployed():
    assert client.post("/eval_bulk").status_code == 404
