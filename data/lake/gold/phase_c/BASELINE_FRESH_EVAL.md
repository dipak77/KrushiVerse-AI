# Fresh real baseline (pre Phase D train)

**Eval code:** `apps/qa_eval_app/app.py` only  
**Command:** `python -m apps.qa_eval_app.app --suite all --engine raw_neural --max-tokens 180`  
**When:** 2026-08-03 (session)  
**Checkpoint:** `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt` (SFT step 2700)  
**Device:** CUDA  

## Results

| Metric | Value |
|--------|------:|
| Total queries | 102 (bulk30 + gap probes) |
| Passed | **10** |
| Failed | **92** |
| Pass rate | **9.8%** |
| Avg keyword match | **13.3%** |
| Avg latency | **~2319 ms** |
| Honest model eval | **true** |
| Gap fill targets | **91** |

## Weak categories (priority for super data)

market, post_harvest, identity, greeting, innovation, alias, disease, seed, ipm, scheme, fertilizer, irrigation, router_policy, math

## Skill priority (sample)

organic dose accuracy, pest identification, pruning, planting geometry, post-harvest, scheme math, fertilizer dose, critical stage irrigation, rotation, market live policy, …

## Flagship goal after Phase D SFT

| Gate | Target |
|------|--------|
| Avg keyword (suite all) | ≥ **35%** (stretch **50%+**) |
| Pass rate | ≥ **50%** (stretch **70%+**) |
| Weather invent | **0** (router) |
| Reasoning | Stable `<think>` → `<answer>` structure |

Full JSON: `apps/qa_eval_app/state/last_bulk_eval.json`  
Phase C package: `sft_instruct_phase_c_super.jsonl`  
