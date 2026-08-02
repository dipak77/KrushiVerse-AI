# Phase C — Super Quality Data Plan (pre-SFT for next model)

**Status:** Ready to execute  
**Date:** 2026-08-03  
**Depends on:** Phase A (router) · Phase B (seed gold 90/10)  
**Next after C:** Phase D — continue-train SFT from `checkpoint_sft_final.pt`

---

## 1. Goal

Build a **super-quality SFT dataset** that the next training run can trust:

| Goal | Target |
|------|--------|
| Fix known bulk-30 / gap-probe failures | Gold answers with **dose_facts + keywords** |
| Agri skill coverage | All major categories (disease, fertilizer, irrigation, scheme, IPM, math, safety, …) |
| Mix policy | **~90% agri** · **~10% brand** · **0% live weather temps** |
| Quality bar | Pass super-quality gates before train |
| Eval owner | **`apps/qa_eval_app/app.py`** bulk path only (`raw_neural`) |

**Phase C is data-only.** No full pretrain-from-scratch. No claiming model accuracy until Phase D SFT + honest bulk eval.

---

## 2. Why Phase C (not jump to train)

| Evidence | Implication |
|----------|-------------|
| Honest bulk-30 ~**8–12%** keyword | Model lacks memorized POP/dose facts |
| Crop hit often **0%** on honest path | Answers are generic template, not crop-grounded |
| Phase B seed is good but **small / thin lake mix** | Need denser, gated super-quality expansion |
| Lake rows often generic CoT shells | Must filter + rewrite, not just merge volume |
| Weather/market “facts” in old gold | Must stay **router-owned**, not SFT |

Training on weak data again → same 0 ms / fake or low-keyword outcomes.  
**Super quality first → then SFT.**

---

## 3. Layer roles (reminder)

| Folder | Phase C job |
|--------|-------------|
| **`core/`** | Gates helpers, taxonomy, later load model for eval only |
| **`factory/data_ops/`** | Build/filter/merge super-quality JSONL (ops) |
| **`data/lake/gold/phase_c/`** | **Canonical Phase C outputs** |
| **`apps/qa_eval_app/`** | Measure gaps (`--suite all --engine raw_neural`) |
| **`factory/sft_18M_pro.py`** | **Not Phase C** — used in Phase D train |

---

## 4. Inputs (what we already have)

| Input | Path | Use |
|-------|------|-----|
| Bulk-30 expert seed | `data/lake/gold/phase_b/seed_bulk30_gold.json` | Core P0 gold (dose facts) |
| Phase B train mix | `data/lake/gold/phase_b/sft_instruct_phase_b.jsonl` | Baseline to refine |
| Phase B holdout | `data/lake/gold/phase_b/sft_holdout_bulk30.jsonl` | Regression set (do not contaminate train wording randomly) |
| Gap probes | `apps/qa_eval_app/queries/agri_gap_probes_v1.json` | Skill coverage checklist |
| Bulk suite | `apps/qa_eval_app/queries/bulk_queries_30.json` | Eval contract |
| Gap-fill targets | `apps/qa_eval_app/state/last_bulk_eval.json` → `gaps.gap_fill_targets` | Priority write list |
| Legacy gold lakes | `sft_instruct_gapmix.jsonl`, gapfill, super_premium | **Filtered** source only |
| Quality tools | `DataQualityGate`, `super_quality_improver.py`, `audit.py` | Gate pipeline |

---

## 5. Super-quality definition (acceptance gates)

A record is **SQ-pass** only if **all** of the following hold:

### 5.1 Content gates

1. **Non-empty** instruction + answer (≥ 40 chars answer for agri).  
2. **Keyword coverage** ≥ **0.50** when `expected_keywords` present.  
3. **Crop grounding**: expected crop name/synonym appears in answer (unless crop=Generic).  
4. **Dose integrity**: if query asks dose, answer contains numeric unit (ml, g, %, kg, दिवस, टन, …).  
5. **No live invent**: no “today’s °C / today’s mandi ₹ as fixed truth” (policy rows only teach defer).  
6. **No weather-category fake temps** as agri facts.  
7. **Language**: Marathi agri preferred; EN ok for bilingual probes; no pure English PPE boilerplate as whole answer.  
8. **CoT shape** (optional but preferred): short `<think>` + concrete `<answer>` (SFT format).

### 5.2 Structural gates

9. **Dedup**: normalized question Jaccard / exact-norm unique.  
10. **Source tag**: `icar` / `sau` / `phase_c_curated` / `platform_derived` with whitelist host when possible.  
11. **Domain tag**: `agri` | `identity` | `greeting` | `thanks` | `router_policy`.  
12. **skill + category + priority** filled for agri rows.

### 5.3 Mix gates (dataset level)

| Bucket | Share |
|--------|------:|
| Agri (+ router_policy) | **88–92%** |
| Brand (greeting/identity/thanks) | **8–12%** |
| Live weather number rows | **0%** |
| Min agri unique crops | ≥ **20** MH-relevant |
| Min categories | disease, fertilizer, irrigation, scheme, innovation, ipm, safety, math, seed, soil, post_harvest, market_policy |
| Target train size (v1) | **5k–8k** high-quality rows (prefer quality over 50k junk) |
| Holdout | bulk-30 exact + 20% of gap probes (never used in train paraphrases of same id if possible) |

### 5.4 Eval gates (before Phase D train)

Run:

```powershell
.\venv\Scripts\python.exe -m apps.qa_eval_app.app --suite all --engine raw_neural
```

**Note:** Pre-train baseline will still be low. Phase C **data** gate is SQ report pass rate; **model** gate is Phase D after SFT.

Data package is “ready for SFT” when:

- SQ pass rate on final train file ≥ **0.90**  
- Mix within bands above  
- Every **P0** gap-probe skill has ≥ **5** gold rows  
- Every bulk-30 id has gold with keyword ≥ **0.50**

---

## 6. Skill taxonomy (must cover)

Use these **skill** tags (aligned with `agri_gap_probes_v1.json`):

| Priority | Skills |
|----------|--------|
| **P0** | `dose_precision`, `pest_identification`, `disease_management`, `seed_treatment`, `soil_type_schedule`, `critical_stage`, `scheme_math`, `math_reasoning`, `market_live_policy`, `weather_live_policy`, `crop_grounding`, `bilingual_alias` |
| **P1** | `foliar_nutrition`, `organic_bio`, `timing`, `ipm_traps`, `vector_control`, `intercrop`, `rotation`, `sowing_window`, `sowing_geometry`, `pruning`, `storage`, `safety_ppe`, `etl_threshold` |
| **P2** | `micronutrient`, `variety`, `export_registration`, `canopy`, `resistance_mgmt`, brand skills |

**Crops (MH focus):** Cotton, Soybean, Onion, Gram, Green Gram, Black Gram, Sugarcane, Grapes, Tomato, Pomegranate, Jowar, Bajra, Sunflower, Sesame, Turmeric, Ginger, Banana, Chilli, Mango, Groundnut, Maize, Rice, Wheat, Mustard, Potato, Tur, Generic.

---

## 7. Pipeline stages (execute in order)

```text
C0  Baseline measure (qa_eval_app all raw_neural) → gap_fill_targets
C1  Inventory & quarantine (drop weather invent, cross-talk, empty)
C2  Curate P0 gold cards (bulk30 + gap probes) — human/ICAR style
C3  Expand: 3–5 paraphrases per gold card (MR/EN mix)
C4  Lake harvest: filter gapmix/premium through SQ gates only
C5  Brand 10% refresh (identity/greeting/thanks) + router_policy
C6  Merge + dedup + balance by category/crop
C7  Super-quality report + holdout freeze
C8  Promote pointer PHASE_C_LATEST → ready for Phase D SFT
```

### C0 — Baseline measure

```powershell
.\venv\Scripts\python.exe -m apps.qa_eval_app.app --suite all --engine raw_neural
# Report: apps/qa_eval_app/state/last_bulk_eval.json
```

Export `gaps.gap_fill_targets` → `data/lake/gold/phase_c/gap_fill_targets.json`.

### C1 — Inventory & quarantine

- Scan Phase B + legacy gold.  
- Reject: weather invent, duplicate answers across different crops, empty think-only shells.  
- Write: `phase_c/quarantine_rejected.jsonl` + counts.

### C2 — Curate P0 gold (core of super quality)

For each target in gap_fill + bulk seed:

```json
{
  "id": "sq_cotton_neem_001",
  "instruction": "...",
  "think": "short reason",
  "answer": "crop-named steps + exact dose",
  "category": "disease",
  "skill": "dose_precision",
  "crop": "Cotton",
  "dose_facts": ["5% निंबोळी", "50 ml/10 L"],
  "expected_keywords": ["कापूस", "निंबोळी", "5%"],
  "source": "https://icar.gov.in / curated",
  "source_tag": "phase_c_curated",
  "domain": "agri",
  "priority": "P0",
  "quality": "super",
  "verified": true,
  "phase": "C"
}
```

**Minimum:**  
- 30 bulk-30 cards (already in Phase B seed — upgrade to `quality=super`)  
- ≥ 1 gold card per P0 gap probe (72 probes → at least all P0/P1)  
- Target **≥ 400** hand-curated / tightly supervised agri cards before paraphrase

### C3 — Controlled expansion

Per gold card:

- 3 Marathi paraphrases  
- 1 English/Minglish if skill is bilingual  
- Keep **same answer + dose_facts** (do not dilute facts)

Stop expansion if keyword coverage of answer vs keywords drops (answer is fixed).

### C4 — Lake harvest (volume with brakes)

From `sft_instruct_gapmix.jsonl` / super_premium:

- Keep only SQ-pass rows  
- Cap per category (e.g. max 15% soil-generic shells)  
- Cap total lake share of final mix at **≤ 40%** (rest curated + paraphrases)

### C5 — Brand + policy (10%)

- Greeting / identity / thanks: varied surface forms, fixed brand facts  
- Policy: weather live-only, market live-only (no invented numbers)

### C6 — Merge & balance

| Component | Share of final |
|-----------|----------------|
| Curated agri + paraphrases | ≥ 50% |
| Lake SQ-pass | ≤ 40% |
| Brand + policy | 8–12% |

Balance so no single category > 25% unless intentional (disease often large is ok up to 30%).

### C7 — Report & freeze

Outputs under `data/lake/gold/phase_c/`:

| File | Role |
|------|------|
| `sft_instruct_phase_c_super.jsonl` | **Train file for Phase D** |
| `holdout_bulk30.jsonl` | Exact bulk-30 |
| `holdout_gap_sample.jsonl` | Sample gap probes |
| `phase_c_sq_report.json` | Gate pass rates, mix, crop coverage |
| `gap_fill_targets.json` | From latest qa_eval |
| `quarantine_rejected.jsonl` | Audit trail |
| `PHASE_C_CHECKLIST.md` | Human sign-off |

Pointer: `data/lake/gold/PHASE_C_LATEST.json`

### C8 — Ready for Phase D

Only when checklist signed:

```powershell
# Phase D (later)
.\venv\Scripts\python.exe -m factory.sft_18M_pro --data data/lake/gold/phase_c/sft_instruct_phase_c_super.jsonl
.\venv\Scripts\python.exe -m apps.qa_eval_app.app --suite all --engine raw_neural
```

---

## 8. Proposed builder modules (implementation order)

| # | Module | Owner path | Job |
|---|--------|------------|-----|
| 1 | `phase_c_collect_gaps.py` | `factory/data_ops/` or `apps/qa_eval_app/` | Read `last_bulk_eval.json` → targets |
| 2 | `phase_c_sq_gates.py` | `factory/data_ops/` | Pure functions: keyword, crop, dose, weather-ban, dedup |
| 3 | `phase_c_curated_seed.json` | `data/lake/gold/phase_c/` | Human/expert gold cards |
| 4 | `phase_c_super_builder.py` | `factory/data_ops/` | Expand + lake filter + mix + report |
| 5 | CLI | `python factory/data_ops/phase_c_super_builder.py` | One command build |

**Eval stays in `apps/qa_eval_app/app.py` only** (no factory bulk for go/no-go).

---

## 9. Category volume targets (illustrative for ~6k agri)

| Category | ~Share | Notes |
|----------|--------|--------|
| disease / IPM | 28% | Doses, ID, vector, traps |
| fertilizer / soil / seed | 22% | NPK, organic, gypsum, rhizobium |
| irrigation / post_harvest | 12% | Stage water, storage |
| scheme / math | 10% | PMFBY, pond subsidy, arithmetic |
| innovation (intercrop, rotation, geometry) | 12% | MH systems |
| safety + router_policy | 6% | PPE, live defer |
| other agri | 10% | alias, bilingual |

Brand 10% outside this table.

---

## 10. Risks & mitigations

| Risk | Mitigation |
|------|------------|
| Curated answers wrong (dose error) | Prefer ICAR/SAU ranges; dual review on P0 doses |
| Paraphrases collapse under dedup | Unique surface forms; id-based keep |
| Lake generic shells dominate | Cap 40%; category caps; keyword gate |
| Train on holdout wording | Freeze holdout ids; paraphrases only in train |
| Weather leaks back | Hard reject regex + category ban |
| Eval confusion (scripted 100%) | Always `raw_neural` for model claims |

---

## 11. Success criteria (Phase C complete)

- [ ] `sft_instruct_phase_c_super.jsonl` exists  
- [ ] SQ report: pass_rate ≥ 0.90  
- [ ] Mix agri 88–92% / brand 8–12% / weather invent 0%  
- [ ] All bulk-30 seeds keyword ≥ 0.50  
- [ ] All P0 skills ≥ 5 rows  
- [ ] ≥ 20 crops represented  
- [ ] `PHASE_C_LATEST.json` written  
- [ ] Checklist signed → unlock Phase D SFT  

**Not required for Phase C complete:** model bulk keyword ≥ 35% (that is Phase D).

---

## 12. Immediate next steps (this week)

1. **C0:** Run `qa_eval_app` `--suite all --engine raw_neural` (or use last report if fresh).  
2. **C1:** Implement `phase_c_sq_gates.py` + quarantine pass on Phase B file.  
3. **C2:** Expand `seed_bulk30_gold` → `phase_c/curated_seed.json` with gap-probe P0 answers.  
4. **C3–C6:** Implement `phase_c_super_builder.py` (target 5k–8k).  
5. **C7:** Generate SQ report; freeze holdouts.  
6. **Stop** and review mix before any long GPU SFT.

---

## 13. Out of scope (later phases)

| Item | Phase |
|------|--------|
| Continue-train SFT on GPU | **D** |
| Pretrain from scratch / larger model | Later |
| Historical weather RAG lake | Later (router + external) |
| Product RAG as “model score” | Never for capability claims |

---

*Plan owner: data + model factory track. Eval owner: `apps/qa_eval_app/app.py`.*
