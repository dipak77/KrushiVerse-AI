from __future__ import annotations

import httpx

from core.lake import ingest
from core.lake.registry import SourceRegistry, SourceSpec


class _Response:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"records": [{"commodity": "Onion", "market": "Pune"}]}


def test_agmarknet_ingest_uses_core_http_adapter(monkeypatch, tmp_path):
    captured: dict[str, object] = {}

    def fake_get(url: str, **kwargs: object) -> _Response:
        captured.update(url=url, **kwargs)
        return _Response()

    monkeypatch.setenv("DATA_GOV_IN_API_KEY", "test-key")
    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(ingest, "LAKE_RAW", tmp_path)
    monkeypatch.setattr(ingest, "relative_to_repo", lambda path: str(path))
    source = SourceSpec(
        id="datagov_agmarknet",
        name="Agmarknet",
        type="http_api",
        url="https://api.data.gov.in",
        domain="market",
        requires_env=["DATA_GOV_IN_API_KEY"],
    )
    engine = ingest.IngestEngine(SourceRegistry(sources=[]))

    result = engine._ingest_agmarknet(source, dry_run=True)

    assert result[0].action == "fetched"
    assert "api.data.gov.in/resource/" in str(captured["url"])
    assert captured["params"]["filters[state]"] == "Maharashtra"
