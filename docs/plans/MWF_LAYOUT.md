# KrushiVerse layout (MWF Phase 4 — docs match code)

```text
KrushiVerse-AI/
├── apps/                      # Product applications
│   ├── farmer_client_app/     # FastAPI farmer API + agents + RAG + UI
│   ├── krushiverse_chat_app/  # Node public gateway (preferred public edge)
│   ├── qa_eval_app/           # Eval / bulk QA UI
│   └── pipeline_monitor_app/  # Pipeline monitor UI
├── core/                      # Shared ML libraries ONLY (not train control plane)
│   ├── models/                # MiniLMPro + frozen v0.x archives
│   ├── tokenizer/
│   ├── lake/ inference/ eval/
│   └── LIBRARY.md
├── factory/                   # ONLY autonomous model builder (MWF)
│   ├── planner.py             # DAG scheduler
│   ├── workers/               # Stage adapters
│   ├── learning/              # Phase 3 continuous learning
│   ├── registry/              # Official production pointer
│   ├── checkpoints/           # Working train weights
│   └── CANONICAL.md
├── configs/                   # Canonical train/serve JSON
├── artifacts/                 # Promoted release copies
├── data/                      # Lake, KB, feedback, deltas
├── deploy/                    # Gateway, docker, firebase
├── docs/plans/                # MWF tracking + decision lock
├── scripts/                   # smoke_phase1/2/3.ps1
└── mini/                      # Shim → core (legacy imports only)
```

## Production serve path

```text
Browser → Node gateway (rate limit, CORS, App Check)
        → factory.server_hardened  OR  apps FastAPI (internal)
        → StandaloneModelGenerator ← factory.registry production SFT
```

## Train path

```text
factory.planner (TASK_DAG) → factory workers → checkpoints → registry promote
```
