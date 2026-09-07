# DECG 2.0 (Dual-Engine Context Gateway) Python Package

`core.gateway.decg` is the official high-performance asynchronous orchestration gateway for KrushiVerse-AI.

## Architecture

- **`types.py`**: Strong Pydantic / dataclass contracts (`GatewayResult`, `RetrievedDocument`, `RouteType`, `SubTask`, `CitationSpan`, `SafetyViolation`).
- **`vernacular_trie.py`**: Unicode NFKC longest-substring entity extractor for Marathi, Hindi, and English agricultural tokens.
- **`okf_router.py`**: Engine Alpha — Deterministic sub-8ms in-memory Knowledge Graph BFS traversal and ICAR SOP lookup.
- **`hybrid_rag.py`**: Engine Beta — Multilingual BM25 lexical matcher plus Jaccard/keyword affinity fallback with token-overlap rerank. All-lexical (F18): no neural dense retriever or cross-encoder here.
- **`live_adapter.py`**: Engine Gamma — Real-time IMD weather and Agmarknet APMC mandi price feeds with circuit breaker and TTL caching.
- **`query_planner.py`**: P0 security injection sanitizer, intent classification, and multi-subtask DAG planner.
- **`fusion.py`**: Priority Reciprocal Rank Fusion (RRF) with authority weighting and shingle-based near-duplicate suppression.
- **`safety_firewall.py`**: CIBRC regulatory compliance check for dosage bounds, banned chemicals, and antibiotic restrictions.
- **`compactor.py`**: Extractive token-budget compactor preserving exact numbers, units, and citation provenance.
- **`gateway.py`**: Main async orchestrator `DualEngineContextGateway`.

## Testing

```bash
.\venv\Scripts\python.exe -m pytest tests/gateway/test_decg_engine.py -v
```
