# Worker tree consolidation (MWF Phase 4)

## Current state (three trees)

| Tree | Role | Action |
|---|---|---|
| `factory/workers/*` | **Canonical** autonomous stage adapters | **Keep / extend** |
| `core/workers/*` | Library workers for lake/eval helpers | Keep as **libraries** only; do not schedule new production trains here |
| `apps/farmer_client_app/workers/*` | Product crawl/quality helpers | Keep for product ops; do not duplicate train DAG |

## Rules

1. **New training / version tasks** → only `factory/workers` + `factory.planner`.  
2. **core/workers** may be called *by* factory adapters, not by a second planner.  
3. **apps/.../workers** stay product-side (truth crawl, quality) — not model factory.  
4. Do not reintroduce `mini.workers` as a third public API (shim only).

## Deprecation notes

- `python -m core.orchestrator pretrain|sft` prints MWF deprecation → use factory.  
- Legacy `core/models/v0.x` is FROZEN (Phase 0).  
- Long-term: move any remaining product crawl scripts under `apps/.../workers` only; delete dead duplicates when unused.

## Mapping (factory adapter → core)

| Factory worker | Typical core/lib call |
|---|---|
| training / continuous_sft | `factory.pretrain_18M_pro` / `sft_18M_pro` / `core.models.v3_18M_pro` |
| tokenizer | `core.tokenizer` / factory tokenizer worker |
| eval / compare | `core.eval` + `factory.learning.compare` |
| register / gate / promote | `factory.registry` + `factory.manifest` |
