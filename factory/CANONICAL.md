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

## Entry commands (Phase 7)

```powershell
# Preferred unified CLI (run-isolated)
python -m factory run --template continuous --dry-run
python -m factory run --template continuous --execute --auto
python -m factory run --template v3_18m_pro --execute --auto
python -m factory status --latest
python -m factory logs --tail 50
python -m factory list-runs
python -m factory cancel --run-id <id>
python -m factory registry

# Legacy planner still works (global or --new-run)
python -m factory.planner run --template continuous --new-run --dry-run
python -m factory.registry resolve --stage sft
```

## Stage pipeline (high level)

```text
data → quality → tokenizer → kg → synth
  → pretrain → sft → eval → safety → quant → test → deploy
  → register → gate → promote
```

## What does not belong here

- Public chat / marketing → `products/chat`, `products/marketing`
- Parked farmer API/dashboard → `products/farmer` (not deployed)
- QA eval app → `factory/eval` (shim: `apps.qa_eval_app`)
- Pipeline monitor → `internal/pipeline_monitor`
- Infer ASGI alias → `serve.infer.app` (same routes as `factory.server_hardened`)
- Pure model class definitions → `core/models/`
- Second competing training stack → **forbidden**

See `docs/plans/MWF_DECISION_LOCK.md`.
