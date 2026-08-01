# Core — shared ML library only (Phase 0)

`core/` (formerly `mini/`) holds **libraries**, not the autonomous training control plane.

## Allowed here

- Model architectures (`models/v3_18M_pro.py`, `models/model.py`)
- Tokenizer training helpers (`tokenizer/`)
- Data lake IO (`lake/`, `paths.py`)
- Eval metrics / gold sets (`eval/`)
- Inference helpers (`inference/`)
- Taxonomy / contracts

## Not allowed here (use factory instead)

- New production training runs for `kv-agri-18m`
- Competing DAG orchestrator as the primary builder
- Declaring a second “latest production” model line under `models/v0.x`

## Legacy freeze

Directories `models/v0.3-*` … `v0.6-*` and related serve packages are **archived / frozen**.  
See each folder’s `FROZEN.md` and `docs/plans/MWF_DECISION_LOCK.md`.

## Compatibility

`import mini.*` still works via the `mini/` shim and resolves to `core.*`.  
**New code must `import core.*`.**
