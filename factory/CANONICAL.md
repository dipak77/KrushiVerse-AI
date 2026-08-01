# Factory — canonical autonomous builder (Phase 0)

This package is the **only** place for stage-wise model training and version orchestration.

## Model family

| Field | Value |
|---|---|
| Family | `kv-agri-18m` |
| Architecture | MiniLMPro (GQA) in `core/models/v3_18M_pro.py` |
| Config | `configs/config_v3_18M_pro.json` |
| Registry | `factory/registry/MODEL_REGISTRY.json` |
| Working checkpoints | `factory/checkpoints/v3_18M_pro*` |

## Entry commands

```powershell
python -m factory.planner init --template v3_18m_pro
python -m factory.planner status
python -m factory.planner run --dry-run
python -m factory.planner run --execute --auto
python -m factory.registry status
python -m factory.registry resolve --stage sft
```

## Stage pipeline (high level)

```text
data → quality → tokenizer → kg → synth
  → pretrain → sft → eval → safety → quant → test → deploy
  → register → gate → promote
```

## What does not belong here

- Product UI / farmer RAG agents → `apps/`
- Pure model class definitions → `core/models/`
- Second competing training stack → **forbidden**

See `docs/plans/MWF_DECISION_LOCK.md`.
