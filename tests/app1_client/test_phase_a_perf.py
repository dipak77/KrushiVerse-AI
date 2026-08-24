"""Phase A2 — performance guards: single torch generator instance; non-blocking vision."""

import threading

import pytest

import core.inference.standalone_generator as sg


@pytest.fixture(autouse=True)
def _isolated_generator_cache():
    sg._clear_shared_generators()
    yield
    sg._clear_shared_generators()


def test_shared_generator_is_singleton_per_ckpt(monkeypatch):
    constructed = []

    class FakeGen:
        def __init__(self, ckpt_path=None):
            constructed.append(ckpt_path)
            self.tag = len(constructed)

    monkeypatch.setattr(sg, "StandaloneModelGenerator", FakeGen)

    g1 = sg.get_shared_generator()
    g2 = sg.get_shared_generator()
    g3 = sg.get_shared_generator("some/other.pt")

    assert g1 is g2, "same default ckpt must reuse one instance"
    assert g3 is not g1, "different ckpt gets its own slot"
    assert len(constructed) == 2, f"expected 2 constructions, got {len(constructed)}"


def test_shared_generator_thread_safe_construction(monkeypatch):
    calls = {"n": 0}
    lock = threading.Lock()

    class SlowFake:
        def __init__(self, ckpt_path=None):
            with lock:
                calls["n"] += 1

    monkeypatch.setattr(sg, "StandaloneModelGenerator", SlowFake)

    threads = [threading.Thread(target=sg.get_shared_generator) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert calls["n"] == 1, "double-checked lock must construct exactly once"


def test_mini_bridge_uses_shared_generator(monkeypatch):
    """_run_production_18m must not construct StandaloneModelGenerator directly."""
    import inspect

    from products.farmer.llm import mini_bridge

    src = inspect.getsource(mini_bridge._run_production_18m)
    assert "StandaloneModelGenerator(" not in src, (
        "per-request construction found — switch to get_shared_generator()"
    )
    assert "get_shared_generator" in src


def test_v3_chat_endpoint_uses_shared_generator():
    import inspect

    import products.farmer.main as api_main

    src = inspect.getsource(api_main.v3_chat_endpoint)
    assert "StandaloneModelGenerator()" not in src
    assert "get_shared_generator" in src


def test_vision_diagnosis_offloaded_to_threadpool():
    """async vision endpoint must delegate CPU work via run_in_threadpool."""
    import inspect

    import products.farmer.main as api_main

    src = inspect.getsource(api_main.diagnose_leaf_image)
    assert "run_in_threadpool" in src
