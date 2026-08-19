from __future__ import annotations

import importlib

from fastapi.testclient import TestClient


infer_module = importlib.import_module("serve.infer.app")
client = TestClient(infer_module.app)


class _StubGenerator:
    model_ready = True
    ckpt_loaded = "checkpoint_sft_final.pt"

    def generate_chat_response(self, query: str, **_: object) -> dict[str, object]:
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
    monkeypatch.setattr(infer_module, "get_generator", lambda: _StubGenerator())
    infer_module._infer_cache = infer_module.TTLCache(maxsize=10, ttl=60)
    response = client.post(
        "/infer",
        headers={"X-Internal-Key": infer_module.INTERNAL_KEY},
        json={"query": "cotton irrigation", "force_neural": True},
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "answer:cotton irrigation"
    assert response.json()["neural_used"] is True


def test_infer_rejects_scripted_fallback_mode():
    response = client.post(
        "/infer",
        headers={"X-Internal-Key": infer_module.INTERNAL_KEY},
        json={"query": "cotton irrigation", "force_neural": False},
    )
    assert response.status_code == 422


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
