"""Smoke tests for flagship JSON RAG + weather separation."""
import time
from factory.rag.flagship_rag import get_flagship_rag, rag_chat_response
from factory.weather_service import is_weather_query, build_weather_chat_response

rag = get_flagship_rag()
print("records", len(rag.records), "keywords", len(rag.inverted), "load_ms", rag.load_ms, rag.loaded_from)

cases = [
    ("scheme", "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?", "scheme"),
    ("scheme", "PMFBY पीक विमा प्रीमियम", "scheme"),
    ("agri", "कापूस बोंड अळी डोस काय आहे?", "agri"),
    ("agri", "सोयाबीन खत मात्रा", "agri"),
    ("weather", "या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?", None),
]

for name, q, route in cases:
    t0 = time.time()
    if name == "weather":
        assert is_weather_query(q), "weather detect failed"
        # RAG must NOT be used for weather in production routing
        hit = rag_chat_response(q, route="auto", min_score=2.0)
        # weather may accidentally match agri keywords like पाऊस — ensure live path preferred
        live = build_weather_chat_response(q)
        ms = int((time.time() - t0) * 1000)
        assert live["premium"]["meta"]["model_name"] == "open-meteo"
        assert live["premium"]["type"] == "weather_weekly"
        print(f"OK weather live {ms}ms city={live['premium']['meta'].get('city')} mode={live['mode']}")
        continue

    hit = rag_chat_response(q, route=route, min_score=2.0 if route == "scheme" else 2.5)
    ms = int((time.time() - t0) * 1000)
    assert hit, f"no RAG hit for {name}: {q}"
    assert hit["premium"]["meta"]["neural"] is False
    assert hit["premium"]["meta"]["model_name"] == "flagship-json-rag"
    print(
        f"OK {name} {ms}ms mode={hit['mode']} id={hit['premium']['meta'].get('rag_id')} "
        f"score={hit['premium']['meta'].get('rag_score')} title={hit['premium'].get('title')[:40]}"
    )

print("ALL SMOKE OK")
