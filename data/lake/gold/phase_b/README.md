# Phase B — Gold SFT data (agri-first)

## Goal

Train the **next** checkpoint from `checkpoint_sft_final.pt` with **correct** data:

| Bucket | Target | Contents |
|--------|--------|----------|
| **Agri domain** | ~90% | Bulk-30 gold doses/facts + paraphrases + filtered lake agri |
| **Brand surface** | ~10% | Greeting / identity / thanks (DipTech AI, Dipak Harane) |
| **Weather live temps** | **0%** | Owned by **Phase A router + Open-Meteo**, not SFT |

Also includes **router policy** rows: “do not invent weather / mandi prices”.

## Files

| Path | Role |
|------|------|
| `schema.json` | Record field definitions |
| `seed_bulk30_gold.json` | Expert answers for all 30 bulk queries (dose facts + keywords) |
| `sft_instruct_phase_b.jsonl` | **Train mix** for `factory/sft_18M_pro.py` |
| `sft_holdout_bulk30.jsonl` | Exact bulk-30 gold for regression / keyword checks |
| `phase_b_mix_report.json` | Mix % and counts |
| `phase_b_rejected.jsonl` | Filtered weather-contaminated lake rows |

Pointer: `data/lake/gold/PHASE_B_LATEST.json`

## Build

```powershell
.\venv\Scripts\python.exe -m factory.data_ops.phase_b_gold_builder
# optional sizes (default 2700 agri + 300 brand ≈ 90/10)
.\venv\Scripts\python.exe -m factory.data_ops.phase_b_gold_builder --target-agri 2700 --target-brand 300
# bulk + brand only (no lake merge)
.\venv\Scripts\python.exe -m factory.data_ops.phase_b_gold_builder --no-lake
```

## Train (Phase C preview)

```powershell
.\venv\Scripts\python.exe -m factory.sft_18M_pro --data data/lake/gold/phase_b/sft_instruct_phase_b.jsonl
```

SFT resolver now prefers Phase B JSONL automatically when present.

## Eval after train

```powershell
.\venv\Scripts\python.exe factory/eval_bulk30_neural.py --force-neural --max-tokens 250
```

Promotion bar (from upgrade plan): avg keyword ≥ 35%, content pass ≥ 50%, weather probes invent 0 temps.

## Quality rules

1. Seed answers must cover expected_keywords from `bulk_queries_30.json`.
2. Lake merge **drops** weather-category / live-forecast invention rows.
3. Market “today price” rows teach **defer to live feed**, not hard-coded rupees.
4. Holdout keeps exact bulk-30 wording for honest regression.
