# Flagship Speed Plan — JSON RAG Router (Implemented)

**Source pack:** `grok_code_agent_rag_prompt_pack.md`  
**Status:** Implemented in `factory/rag/flagship_rag.py` + `factory/server.py`  
**Weather rule:** **LIVE Open-Meteo only** — no weather static RAG.

## Target architecture

```
User Query → Tiny intent router
  ├── Identity     → cache (~5ms)
  ├── Greeting     → cache (~10ms)
  ├── Weather      → Open-Meteo LIVE API (+ short process cache)  [NO JSON weather RAG]
  ├── Scheme/Mandi → Flagship JSON RAG (~5–25ms)
  ├── Agri         → JSON RAG hit (~10–30ms) else neural 18M
  └── General      → JSON RAG try → else web/search grounding
```

## Latency budget (flagship)

| Path | Target | Mechanism |
|------|--------|-----------|
| Identity | 5ms | In-memory cache |
| Greeting | 10ms | In-memory cache |
| Scheme RAG | ≤25ms | Keyword inverted index + score |
| Agri RAG hit | ≤30ms | Same engine, agri domain |
| Weather | 50–200ms | Live Open-Meteo |
| Agri neural miss | ~600ms+ | Existing generator |

## Data files (this folder)

| File | Role |
|------|------|
| `schemes_rag_db.json` | 5 high-quality core schemes |
| `schemes_rag_db_expanded.json` | ~500 scheme/mandi variants |
| `agri_rag_db.json` | ~2970 agri crop/intent records |
| `flagship_rag_db_3500.json` | Combined fill (~3950) |
| `flagship_rag_keyword_index.json` | Prebuilt inverted index seed |

Runtime also copies under `factory/data/rag/` for deploy packaging.

## Lookup algorithm

1. Normalize query tokens (Latin + Devanagari).  
2. Inverted keyword map: phrase ∈ query (longer phrases score higher).  
3. Token overlap boost + crop/intent boosts.  
4. Rank candidates; require `min_score` (default 2.5).  
5. Build premium card (title, direct, sections, safety, reference).  
6. Meta: `neural=false`, `model_name=flagship-json-rag`, `mode=rag_{route}`.

## Explicit non-goals

- No Chroma/Pinecone/vector DB on this path.  
- No static weather JSON — weather always `factory/weather_service.py`.  
- Do not send scheme/agri RAG hits through 18M unless RAG misses.

## Deploy

1. Ensure `factory/data/rag/*.json` present (copy script).  
2. Deploy Cloud Function `api` + chat hosting.  
3. Smoke: scheme query, agri query, weather query (live).

## Smoke examples

- Scheme: `नमो शेतकरी योजना अर्ज` → `mode=rag_scheme`  
- Agri: `कापूस बोंड अळी डोस` → `mode=rag_agri`  
- Weather: `या आठवड्याचा हवामान अंदाज` → `mode=weather_live`, `model=open-meteo`
