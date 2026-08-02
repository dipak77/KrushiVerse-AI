# Phase C — Super Quality Data (pre-SFT)

Full plan: [`docs/plans/PHASE_C_SUPER_QUALITY_DATA_PLAN.md`](../../../../docs/plans/PHASE_C_SUPER_QUALITY_DATA_PLAN.md)

## Goal

Produce **`sft_instruct_phase_c_super.jsonl`** — gated, gap-filled, 90/10 agri/brand mix — for Phase D SFT from `checkpoint_sft_final.pt`.

## Expected outputs

| File | Status |
|------|--------|
| `PHASE_C_CHECKLIST.md` | Checklist template |
| `schema.json` | Super-quality record schema |
| `gap_fill_targets.json` | From qa_eval bulk (fill after C0) |
| `curated_seed.json` | P0/P1 expert cards (C2) |
| `sft_instruct_phase_c_super.jsonl` | Final train (C6–C7) |
| `holdout_bulk30.jsonl` | Frozen bulk-30 |
| `phase_c_sq_report.json` | Gate + mix report |
| `quarantine_rejected.jsonl` | Rejects audit |

## Eval only (no factory bulk for go/no-go)

```powershell
.\venv\Scripts\python.exe -m apps.qa_eval_app.app --suite all --engine raw_neural
```

## Build (after implementer lands builder)

```powershell
# Planned:
.\venv\Scripts\python.exe factory\data_ops\phase_c_super_builder.py
```

## Rules

- 0% live weather temperature invent in SFT  
- Market “today price” → defer to live feed  
- Prefer quality 5k–8k over dirty 50k  
- Holdout bulk-30 wording frozen  
