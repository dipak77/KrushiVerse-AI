"""F09/F10 regression: acquisition truthfulness — explicit modes, no live
claims without live bytes, versioned records that preserve history.
"""

import json
from unittest.mock import patch

from core.lake.autonomous_discovery import AutonomousAgriDiscoveryEngine
from core.lake.providers import AgmarknetProvider, ICARProvider, IMDAgrometProvider


def test_f09_offline_providers_return_no_live_records():
    """No network live bytes => no items claimed live (IMD) or static items
    honestly labeled (ICAR)."""
    assert IMDAgrometProvider().fetch_knowledge("soybean") == []

    cotton = ICARProvider().fetch_knowledge("cotton")
    assert len(cotton) >= 1
    assert all(r.get("acquisition_mode") == "curated_static" for r in cotton)

    assert AgmarknetProvider().fetch_knowledge("wheat") == []


def test_f09_mocked_live_endpoint_yields_live_api():
    import io
    import urllib.request

    payload = json.dumps(
        {
            "bulletins": [
                {
                    "title": "Pune advisory",
                    "text": "Light rain expected in Pune district tomorrow.",
                    "url": "https://agromet.imd.gov.in/b/1",
                    "district": "Pune",
                    "issued_at": "2026-09-07T00:00:00Z",
                    "valid_until": "2026-09-08T00:00:00Z",
                }
            ]
        }
    ).encode()

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return payload

    with patch.object(urllib.request, "urlopen", return_value=_Resp()):
        items = IMDAgrometProvider().fetch_knowledge("soybean")
    assert len(items) == 1
    assert items[0]["acquisition_mode"] == "live_api"
    assert items[0]["district"] == "Pune"
    assert "48" not in items[0]["content"]


def _mandi(market: str, content: str) -> dict:
    return {
        "crop": "cotton",
        "title": f"t-{market}",
        "pest": "mandi_price",
        "authority": "Agmarknet",
        "content": content,
        "lang": "mr",
        "source_url": "https://agmarknet.gov.in",
        "provider_id": "agmarknet_api",
        "acquisition_mode": "live_api",
        "market": market,
        "commodity": "Cotton",
        "variety": "Shankar",
        "arrival_date": "01/01/2026",
    }


def test_f10_two_markets_remain_two_records(tmp_path):
    engine = AutonomousAgriDiscoveryEngine(data_dir=tmp_path)
    m1 = _mandi("Pune", "Pune market cotton rate text here.")
    m2 = _mandi("Nagpur", "Nagpur market cotton rate text here.")
    engine._generate_okf_entry("cotton", m1, m1["content"])
    engine._generate_okf_entry("cotton", m2, m2["content"])
    files = list((tmp_path / "okf_registry" / "staging").glob("cotton_mandi_*.md"))
    assert len(files) == 2


def test_f10_identical_content_from_distinct_sources_is_preserved(tmp_path):
    engine = AutonomousAgriDiscoveryEngine(data_dir=tmp_path)
    first = _mandi("Pune", "Same advisory wording from two authorities.")
    first.update({"provider_id": "imd_agromet", "source_url": "https://imd.example/a", "district": "Pune", "issued_at": "2026-09-07T00:00:00Z", "source_record_id": "A-1"})
    second = dict(first)
    second.update({"provider_id": "sau_extension", "source_url": "https://sau.example/a", "source_record_id": "B-9"})

    engine._generate_okf_entry("cotton", first, first["content"])
    engine._generate_okf_entry("cotton", second, second["content"])

    files = list((tmp_path / "okf_registry" / "staging").glob("cotton_mandi_Pune_*.md"))
    assert len(files) == 2
    triples = [json.loads(line) for line in open(tmp_path / "kg" / "graph_triples.jsonl", encoding="utf-8")]
    assert len(triples) == 2
    assert {t["source_record_id"] for t in triples} == {"A-1", "B-9"}
    assert all(t["issued_at"] == "2026-09-07T00:00:00Z" for t in triples)


def test_f10_revision_adds_version_and_retry_is_idempotent(tmp_path):
    engine = AutonomousAgriDiscoveryEngine(data_dir=tmp_path)
    m1 = _mandi("Pune", "Pune market cotton rate text here.")
    engine._generate_okf_entry("cotton", m1, m1["content"])
    rev = _mandi("Pune", "Pune market cotton rate REVISED text here.")
    engine._generate_okf_entry("cotton", rev, rev["content"])
    pune = list((tmp_path / "okf_registry" / "staging").glob("cotton_mandi_Pune_*.md"))
    assert len(pune) == 2
    # Exact retry: no fourth file, no duplicate triple.
    engine._generate_okf_entry("cotton", m1, m1["content"])
    assert (
        len(list((tmp_path / "okf_registry" / "staging").glob("cotton_mandi_*.md")))
        == 2
    )
    triples = [
        json.loads(line)
        for line in open(
            tmp_path / "kg" / "graph_triples.jsonl", encoding="utf-8"
        )
    ]
    assert len(triples) == 2
    assert all(t.get("source_url") == "https://agmarknet.gov.in" for t in triples)
    assert all(t.get("acquisition_mode") == "live_api" for t in triples)
    assert len({t.get("content_sha8") for t in triples}) == 2


def test_f09_discovery_summary_counts_modes_without_live_claim(tmp_path):
    engine = AutonomousAgriDiscoveryEngine(data_dir=tmp_path)
    res = engine.discover_and_acquire(force=True, dry_run=True)
    assert res["status"] == "dry_run"
    assert res["live_fetch"] is False
    assert res["acquisition_modes"]["live_api"] == 0
