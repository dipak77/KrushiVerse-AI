# MWF Decision Lock — Phase 0

**Date:** 2026-08-01  
**Status:** Approved and in force  
**Phase:** 0 (foundation)  
**Program:** Model Worker Factory (MWF) v2  

---

## One-sentence architecture

Use **factory** as the only autonomous stage-wise builder; keep one **18M Pro** model family (`kv-agri-18m`) that progresses version-by-version; put shared code in **core**; put official releases in the **registry**; use continuous **SFT/LoRA + RAG refresh** for self-learning, not a second parallel model stack.

---

## Phase 0 decisions (locked)

| # | Decision | Value |
|---|---|---|
| D1 | Canonical model family | `kv-agri-18m` (MiniLMPro, ~18.12M, GQA) |
| D2 | Architecture source | `core/models/v3_18M_pro.py` |
| D3 | Training / DAG builder | **`factory/` only** |
| D4 | Shared ML library | **`core/` only** (formerly `mini`) |
| D5 | Official release pointer | `factory/registry/MODEL_REGISTRY.json` |
| D6 | Production version (seed) | `3.0.0` → factory SFT checkpoint |
| D7 | Canonical config | `configs/config_v3_18M_pro.json` |
| D8 | Continuous learning default | LoRA / light SFT preferred; full pretrain only for major jumps |
| D9 | Knowledge freshness | RAG / KG reindex **independent** of weight training |
| D10 | Legacy model lines | **Frozen** — not for new production training |

---

## Rules (must follow)

1. **Do not** train new production versions under `core/models/v0.x`.  
2. **Do not** introduce a second orchestrator that competes with `factory.planner`.  
3. **Do** register every releaseable checkpoint in `factory/registry`.  
4. **Do** serve product traffic from registry `production` pointer only.  
5. **Do** prefer LoRA/SFT for weekly learning; full pretrain only for major jumps.  
6. **Do** treat `mini.*` imports as a **compatibility shim** only — new code imports `core.*`.  
7. **Do** bump versions as `3.0.0 → 3.1.0 → …` on the same family, not new parallel families.

---

## Package roles

```text
factory/     ONLY autonomous builder (planner, workers, train engines, registry, checkpoints)
core/        Shared libraries only (model code, tokenizer, lake, eval, inference helpers)
configs/     Canonical train/serve JSON configs
artifacts/   Official promoted release copies (after Phase 2 layout)
apps/        Product (chat, RAG, agents) — consumes registry production
mini/        Shim → core (legacy import path only)
```

---

## Frozen legacy lines (do not extend as production)

- `v0.3-instruct`
- `v0.4-agri-qa`
- `v0.5-quant` / `v0.5-reasoning-lite`
- `v0.6-base`
- `v2-12M-fixed` (alias / docs only)

These may remain on disk for regression tests and historical eval. They are **not** the self-learning target.

---

## How to train (only allowed path)

```powershell
python -m factory.planner init --template v3_18m_pro
python -m factory.planner run --execute
python -m factory.registry status
```

Not allowed for new production:

```powershell
# LEGACY — do not use for new production versions
python -m core.orchestrator pretrain --execute
python -m core.orchestrator sft --execute
```

---

## Tracking

Phase status and continue-work checklist:  
[`docs/plans/MWF_PHASE_TRACKING.md`](./MWF_PHASE_TRACKING.md)
