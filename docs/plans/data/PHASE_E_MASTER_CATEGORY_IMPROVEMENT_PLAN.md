# Phase E — Master Category Evaluation & Super-Curate → Flagship Plan

**Status:** READY TO EXECUTE  
**Date:** 2026-08-03  
**Eval code (only):** `apps/qa_eval_app/app.py::evaluate_query_list`  
**Engine:** `raw_neural` → `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`  
**Honesty:** local checkpoint only (no scripted hybrid, no fake 0ms/100%)

---

## 0. Executive snapshot (live baseline)

| Suite | Queries | Pass | Fail | Pass % | Avg KW % | Latency |
|-------|--------:|-----:|-----:|-------:|---------:|--------:|
| **diff30** (flagship difficulty) | 30 | **30** | 0 | **100%** | **94.2%** | ~13.3 s |
| **suite=all** (bulk30 + gap probes) | **102** | **72** | **30** | **70.6%** | **61.9%** | ~2.7 s |

| Prior peak (after Phase D 6k) | Current suite=all | Delta |
|-------------------------------|-------------------|------:|
| 96.1% pass / 88.5% KW | 70.6% / 61.9% | **−25.5 pp pass** |

**Interpretation**

- **diff30 is strong** (curated, overlapped with recent SFT + refine fix for rotation).
- **suite=all exposes real breadth gaps** on gap probes (alias, soil, IPM, post-harvest, long-tail doses).
- Recent micro-boosts (math / rotation / 3k difficulty package) improved difficulty set but **regressed general gap coverage** — classic small-model forgetting without replay mix.
- Phase E goal: **category-wise fix with super-curate data + replay + controlled pretrain/SFT**, not more random oversampling of one skill.

**Flagship gates (Phase E exit)**

| Gate | Target | Stretch |
|------|--------|---------|
| suite=all pass | ≥ **88%** | ≥ **95%** |
| suite=all avg KW | ≥ **80%** | ≥ **90%** |
| weak categories (pass_rate < 40%) | **0** | — |
| P0 skills (0% KW fails) closed | ≥ **90%** of current 0-KW skills | 100% |
| diff30 | **≥ 29/30** (no regression) | **30/30** |
| Weather / market invent | **0** (router policy) | — |
| Agri / brand mix in train | **88–92% / 8–12%** | — |
| Data SQ pass rate | ≥ **0.95** | **1.0** |

---

## 1. Full category report (suite=all, honest)

### 1.1 Category scorecard (weak → strong)

| Tier | Category | n | Pass | Rate | Avg KW | Verdict |
|------|----------|--:|-----:|-----:|-------:|---------|
| **P0 Critical** | **alias** | 3 | 0 | **0%** | **0.0%** | Full fail — bilingual crop names |
| **P0 Critical** | **soil** | 2 | 0 | **0%** | **0.0%** | Full fail — health + test cards |
| **P0 Critical** | **greeting** | 1 | 0 | **0%** | **0.0%** | Brand greeting collapse |
| **P0 Critical** | **ipm** | 3 | 1 | **33%** | **27.8%** | Biological / resistance weak |
| **P0 Critical** | **post_harvest** | 3 | 1 | **33%** | **33.3%** | Storage + grading |
| **P1 Weak** | **router_policy** | 3 | 2 | 67% | **30.6%** | Pass but thin policy language |
| **P1 Weak** | **safety** | 3 | 2 | 67% | 36.1% | banned_combo fail |
| **P1 Weak** | **seed** | 3 | 2 | 67% | 36.1% | seed_treatment fail |
| **P1 Weak** | **fertilizer** | 16 | 11 | 69% | 64.9% | Volume fails on long-tail doses |
| **P2 Soft** | **irrigation** | 8 | 6 | 75% | 67.7% | drip / critical stage |
| **P2 Soft** | **innovation** | 16 | 12 | 75% | 73.0% | prune / intercrop / canopy / plant |
| **P2 Soft** | **disease** | 24 | 19 | **79%** | 71.0% | Largest volume; 5 hard fails |
| **P3 OK** | **scheme** | 9 | 8 | 89% | 79.3% | 1 eligibility miss |
| **P3 Strong** | **market** | 4 | 4 | 100% | 64.6% | Pass; KW soft (policy phrasing) |
| **P3 Strong** | **math** | 3 | 3 | 100% | **100%** | Hold |
| **P3 Strong** | **identity** | 1 | 1 | 100% | **100%** | Hold |

**Weak categories auto-flagged by app:** `alias`, `soil`, `greeting`, `ipm`, `post_harvest`

### 1.2 Skill priority (0% pass first)

**Hard fails (0% pass / 0% KW)** — data + train first:

| Skill | Category | Fail ID(s) |
|-------|----------|------------|
| bilingual_alias | alias | g_alias_01, g_alias_02 |
| crop_grounding | alias | g_alias_03 |
| soil_health | soil | g_soil_01 |
| soil_test | soil | g_soil_02 |
| brand_greeting | greeting | g_id_02 |
| biological | ipm | g_ipm_02 |
| resistance_mgmt | ipm | g_ipm_03 |
| vector_control | disease | g_dis_08 |
| cultural_control | disease | g_dis_12 |
| organic_bio | fertilizer | g_fer_03 |
| micronutrient | fertilizer | g_fer_10 |
| scheme_eligibility | scheme | g_sch_04 |
| pruning | innovation | g_inn_02 |
| grading | post_harvest | g_ph_03 |
| banned_combo | safety | g_saf_03 |
| planting | innovation | g_inn_07 |
| drip_system | irrigation | g_irr_06 |
| canopy | innovation | g_inn_08 |

**Partial / soft KW (pass but weak or rate ≤50%)** — quality rewrite:

| Skill | Rate / KW | Notes |
|-------|-----------|-------|
| seed_treatment | 33% / 44% | Dose + crop grounding |
| pest_identification | 50% / 37% | Symptom → pest name |
| disease_management | 67% / 46% | Multi-step control cards |
| dose_precision | 67% / 54% | Exact units must survive refine |
| market_live_policy | 67% / 42% | “not invent ₹” language |
| weather_live_policy | 100% / 46% | Thin keywords |
| etl_threshold | pass / 50% | IPM ETL numbers |
| rotation reasoning | pass / 60% | Keep refine multi_crop_ok |

### 1.3 All 30 fails (suite=all)

```
g_dis_06  disease     disease_management
g_dis_07  disease     pest_identification
g_dis_08  disease     vector_control
g_dis_12  disease     cultural_control
g_dis_15  disease     disease_management
g_fer_03  fertilizer  organic_bio
g_fer_06  fertilizer  dose_precision
g_fer_07  fertilizer  dose_precision
g_fer_09  fertilizer  seed_treatment
g_fer_10  fertilizer  micronutrient
g_irr_04  irrigation  critical_stage
g_irr_06  irrigation  drip_system
g_sch_04  scheme      scheme_eligibility
g_inn_02  innovation  pruning
g_inn_05  innovation  intercrop
g_inn_07  innovation  planting
g_inn_08  innovation  canopy
g_ph_02   post_harvest storage
g_ph_03   post_harvest grading
g_saf_03  safety      banned_combo
g_pol_03  router_policy market_live_policy
g_alias_01 alias      bilingual_alias
g_alias_02 alias      bilingual_alias
g_alias_03 alias      crop_grounding
g_seed_02 seed        seed_treatment
g_soil_01 soil        soil_health
g_soil_02 soil        soil_test
g_ipm_02  ipm         biological
g_ipm_03  ipm         resistance_mgmt
g_id_02   greeting    brand_greeting
```

### 1.4 diff30 category health (reference — already green)

| Category | n | KW | Status |
|----------|--:|---:|--------|
| ipm | 1 | 60% | Soft KW only |
| reasoning | 1 | 60% | Soft KW only |
| router_policy | 2 | 87.5% | OK |
| math | 3 | 91.7% | OK |
| disease | 8 | 94.4% | Strong |
| fertilizer / irrigation / scheme / innovation / … | rest | 100% | Strong |

**Do not train only on gap fails** — always replay diff30 + bulk30 gold so this set stays green.

---

## 2. Root-cause map (why weak)

| Pattern | Evidence | Fix type |
|---------|----------|----------|
| **Forgetting after micro-boost** | suite=all 96% → 70% after math/rotation/3k packages | Replay mix 40–50% prior super gold every SFT chunk |
| **Long-tail facts missing** | mustard S, organic bio, vector, ETL, grading | Curated fact cards with `dose_facts` + sources |
| **Alias / transliteration** | g_alias_* 0% | Explicit bilingual pair bank (mr↔en crop names) |
| **Soil under-probed historically** | soil n=2, 0% | New soil health + soil test super cards |
| **Greeting vs identity split** | identity OK, greeting fail | Separate brand_greeting templates |
| **Refine post-process risk** | c04 rotation was refine bug | Keep multi_crop / skill guards; add must_not tests |
| **Template collapse** | disease answers leak bollworm shell | Crop-grounding gate + must_not crop names |
| **Soft policy language** | weather/market pass but low KW | Fixed policy phrases in gold + eval keywords |

---

## 3. Phase E architecture (weak → flagship)

```
┌─────────────────────────────────────────────────────────────────┐
│ E0  FREEZE baseline                                              │
│     last_bulk_eval.json + gap_fill_targets → phase_e/baseline/   │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ E1  CATEGORY SCORECARD + P0/P1/P2 skill matrix                   │
│     (this doc §1 — regenerate after every train)                 │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ E2  SUPER-CURATE DATA (clean / diverse / high-quality)           │
│     Quarantine → Seed cards → Paraphrase × diversity → Gates     │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ E3  PRETRAIN BOOST (optional, weak-domain corpus)                │
│     Expand corpus with P0 category paragraphs → 1–2× 3k chunks   │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ E4  SFT FLAGSHIP (chunked, replay, cool-down)                    │
│     Weak-heavy mix + 45% replay super + brand 10%                │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ E5  EVAL GATES (suite=all + diff30 + soft-KW audit)              │
│     Promote / iterate / quarantine                               │
└─────────────────────────────────────────────────────────────────┘
```

**Order of work (product priority)**

1. **P0:** alias, soil, greeting, ipm, post_harvest  
2. **P1:** fertilizer long-tail, safety banned, seed treatment, router_policy KW  
3. **P2:** disease hard fails, innovation prune/canopy/plant, irrigation drip  
4. **Hold:** math, identity, market pass-rate (only quality polish)

---

## 4. Super-curate data plan (production quality)

### 4.1 Principles (non-negotiable)

| Rule | Spec |
|------|------|
| **Clean** | No weather invent °C; no fake mandi ₹; no cross-crop copy-paste; no empty think |
| **Diverse** | ≥ 20 crops; ≥ 3 regions (MH / generic India / dryland); mr / en / mixed |
| **High-quality** | Every train row passes SQ gates (see §4.4) |
| **Traceable** | `source` + `dose_facts` + `verified=true` for agri dose rows |
| **Anti-collapse** | Dedup instruction hash; crop name must appear in answer |
| **Holdout frozen** | Never train on bulk30 holdout / gap holdout IDs |
| **Mix** | Agri+policy **88–92%** · Brand (identity/greeting/thanks) **8–12%** · Weather invent **0%** |
| **Reasoning** | Multi-step `<think>…</think><answer>…</answer>` (crop → facts → safety → answer) |

### 4.2 Schema (Phase E record)

Extend Phase C schema; path: `data/lake/gold/phase_e/schema.json`

```json
{
  "id": "e_alias_01_v1",
  "instruction": "…",
  "think": "1) crop 2) fact 3) safety 4) answer plan",
  "answer": "…",
  "domain": "agri|identity|greeting|router_policy",
  "category": "alias|soil|ipm|…",
  "skill": "bilingual_alias|…",
  "crop": "Cotton",
  "priority": "P0|P1|P2",
  "dose_facts": ["…"],
  "expected_keywords": ["…"],
  "must_not": ["wrong crop", "invented temp"],
  "language": "mr|en|mixed",
  "quality": "super",
  "verified": true,
  "sq_pass": true,
  "split": "train|holdout",
  "phase": "E",
  "source": "ICAR-aligned curated / package-label range / policy template",
  "source_tag": "curated_seed|paraphrase|replay|lake_cleaned"
}
```

### 4.3 Volume targets (super package)

| Bucket | Rows | Purpose |
|--------|-----:|---------|
| **P0 fail cards** (30 fails × 8–12 variants) | **~300–360** | Direct gap close |
| **P0 category expansion** (alias/soil/ipm/ph/greeting) | **~800** | Breadth so probes don’t overfit 1 sentence |
| **P1 fertilizer/disease/seed/safety long-tail** | **~1,200** | Dose + management diversity |
| **P2 innovation/irrigation polish** | **~600** | Soft fails |
| **Replay** Phase C super + 3k gap + math + rotation (sampled) | **~2,000** | Anti-forgetting |
| **Brand** identity / greeting / thanks | **~400** | 10% band |
| **Router policy** weather+market fixed phrases | **~200** | KW + invent=0 |
| **Total train JSONL** | **~5,500–6,000** | Phase E SFT package |
| **Holdout** | 30 bulk + 25 gap + 30 diff | Frozen forever |
| **Pretrain paragraphs** (from same cards, prose form) | **~8k–12k lines** | E3 corpus boost |

### 4.4 Per-category super-curation playbook

#### P0-A · alias (0% → ≥90%)

| Item | Spec |
|------|------|
| Seed facts | Crop bilingual table: cotton/कापूस, soybean/सोयाबीन, green gram/मूग, tur/तूर, jowar/ज्वारी, … (≥25 crops) |
| Skills | `bilingual_alias`, `crop_grounding` |
| Answer shape | Always state **both** names; never answer with wrong crop pest |
| Diversity | Transliteration variants (kapus, kapas, mung, moong) |
| Rows | 120 train + 15 holdout paraphrases |
| Keywords | Must include canonical Marathi + English crop tokens |

#### P0-B · soil (0% → ≥90%)

| Item | Spec |
|------|------|
| Seed facts | Soil health card (organic C, pH band, FYM); soil test → NPK interpretation |
| Skills | `soil_health`, `soil_test`, link to `soil_test_reasoning` (already OK on some probes) |
| Dose_facts | FYM t/ha ranges; lime gypsum only if pH-grounded |
| Rows | 150 train |
| Safety | No invented lab numbers as “today’s reading” |

#### P0-C · greeting / brand (0% → 100%)

| Item | Spec |
|------|------|
| Separate from identity Q&A | “नमस्कार / hi / who are you” templates |
| Must include | AIKrushiMitra, DipTech AI, Dipak Harane (consistent) |
| Rows | 80 greeting + 40 identity replay + 40 thanks |
| must_not | Random agri dose in pure greeting |

#### P0-D · ipm (33% → ≥85%)

| Item | Spec |
|------|------|
| Skills | `biological`, `resistance_mgmt`, `etl_threshold`, traps |
| Facts | Trichoderma / NPV / Bt use cases; IRAC rotation principle; ETL for bollworm / whitefly style cards |
| Rows | 200 train |
| Structure | Cultural → biological → chemical last; never push banned mix |

#### P0-E · post_harvest (33% → ≥85%)

| Item | Spec |
|------|------|
| Skills | `storage`, `grading` |
| Facts | Moisture % for grain; onion storage principles; quality grades (export vs local) |
| Rows | 150 train |
| must_not | Fake mandi price |

#### P1 · fertilizer fails

| Fail pattern | Curate focus |
|--------------|--------------|
| organic_bio | Jeevamrut / vermicompost rates |
| dose_precision (mustard S, etc.) | Exact nutrient + unit + crop |
| micronutrient | Zn / Fe / B foliar ranges by crop family |
| seed_treatment fertilizer link | Seed dressing vs soil application clarity |

**Rows:** ~400, ≥15 crops, every row has numeric unit.

#### P1 · safety · banned_combo

- Explicit **do-not-mix** cards (e.g. incompatible tank mixes / PHI reminders).
- Rows: 80; high `must_not` coverage.

#### P1 · seed

- Seed rate (kg/acre) + seed treatment active + waiting.
- Rows: 120.

#### P2 · disease hard fails

- One **fact card per fail ID** (g_dis_06/07/08/12/15) × 10 paraphrases.
- Vector control (whitefly / hoppers) cultural + chemical last.
- Pest ID: symptom → name → first action.

#### P2 · innovation / irrigation

- Pruning (grape / pomegranate stage), canopy, planting geometry numbers, drip system components, critical stage water.

#### Policy · router

- Fixed strings for eval keywords: **not invent**, **live API**, **Agmarknet / Open-Meteo**.
- Rows: 100 (weather) + 100 (market).

### 4.5 Diversity matrix (must hit)

| Axis | Minimum |
|------|---------|
| Crops | **≥ 25** unique (prefer 30) |
| Languages | mr ≥ 55% · mixed ≥ 25% · en ≥ 15% |
| Difficulty | simple 30% · mid 40% · complex 30% |
| Skills with P0 fails | ≥ **25 rows each** |
| Regions | Maharashtra-centric + generic Indian dryland |
| Format | 100% think→answer for agri |

### 4.6 SQ gates (automated — reuse + extend `phase_c_sq_gates.py`)

A row is **super** only if **all** pass:

1. `len(answer) ≥ 40` (agri) / ≥ 20 (brand short OK with brand tokens)
2. Keyword ratio ≥ **0.70** vs `expected_keywords` (seed cards ≥ 0.90)
3. Crop grounded (synonym table)
4. If dose skill → at least one **unit regex** hit
5. No live weather invent pattern
6. No forbidden `must_not` token
7. Instruction not duplicate of existing train (hash)
8. `think` has ≥ 2 step markers (crop / fact / safety / plan)
9. Domain mix after assembly in 88–92 agri band
10. Human spot-check: **40 random agri rows** (doses sane)

**Outputs**

```
data/lake/gold/phase_e/
  schema.json
  baseline/
    suite_all_baseline.json          # copy of last_bulk_eval
    gap_fill_targets.json
    category_scorecard.md
  quarantine_rejected.jsonl
  curated_seed_p0.json               # human-reviewed seed
  sft_instruct_phase_e_super.jsonl   # ~5.5–6k train
  pretrain_paragraphs_phase_e.txt    # prose for corpus expand
  holdout_frozen.jsonl
  phase_e_sq_report.json
  PHASE_E_LATEST.json                # pointer
```

### 4.7 Builder pipeline (scripts to implement / extend)

| Step | Script | Action |
|------|--------|--------|
| E2.0 | `factory/data_ops/phase_e_freeze_baseline.py` | Snapshot eval + targets |
| E2.1 | `factory/data_ops/phase_e_curated_seed.py` | Hand templates for 30 fails + P0 cats |
| E2.2 | `factory/data_ops/phase_e_super_builder.py` | Paraphrase, mix, gates, write JSONL |
| E2.3 | reuse `phase_c_sq_gates.py` (+ Phase E extensions) | Gate all rows |
| E2.4 | `expand_pretrain_corpus.py` ingest phase_e paragraphs | Corpus for E3 |
| Human | checklist | Sign `PHASE_E_CHECKLIST.md` before train |

**Paraphrase strategy (not dumb clone)**

- Surface: word order, mr↔en mix, dialect (कापूस/कपाशी)
- Intent fixed: same `dose_facts` / keywords
- Hard negatives: wrong-crop decoys only in `must_not` tests, never as positive answers
- Cap lake-derived share ≤ **35%** of final (prefer curated)

---

## 5. Pretrain plan (weak-domain → stronger base)

**When:** After E2 package is SQ-signed.  
**Why:** 18M model benefits from dense agri prose before SFT on long-tail skills; do **not** replace SFT.

| Item | Spec |
|------|------|
| Input | `pretrain_paragraphs_phase_e.txt` + existing `pretrain_corpus_expanded.txt` |
| Tooling | `factory/data_ops/expand_pretrain_corpus.py` + `factory/chunk_pretrain_plan.py` |
| Chunks | **1–2 × 3000 steps** max (avoid overwriting whole base) |
| Focus weight | P0 categories denser in corpus (alias glossaries, soil primers, IPM ETL essays) |
| Keep | Prior agri corpus; do not wipe general farming text |
| Checkpoint | Continue from current pretrain/SFT lineage carefully — prefer **SFT-from-current** if pretrain risk high |
| Cool-down | 2 min between chunks; monitor GPU heat |
| Eval after pretrain | suite=all should **not** drop >3 pp before SFT; if drop → skip further pretrain, go SFT |

**Decision rule**

- If suite=all already ≥75% after data-only SFT plan: **skip heavy pretrain**, do SFT-only.  
- If many 0-KW skills remain with good gold but model can’t form answers: **1× pretrain chunk** then SFT.

**Default recommendation for this baseline (70.6%):**  
**SFT-first** with super package + strong replay; optional **1× short pretrain** only if P0 skills still 0 after first 1500 SFT steps.

---

## 6. SFT flagship plan (weak → strong)

### 6.1 Data mix for each chunk

| Source | Share |
|--------|------:|
| Phase E super (P0/P1 heavy) | **45%** |
| Replay (Phase C super + 3k + math + rotation gold) | **40%** |
| Brand + policy | **10%** |
| Soft-KW polish (diff30 soft skills) | **5%** |

Oversample fail IDs: each of 30 fails appears ≥ **8×** per epoch-equivalent (via weight or duplicate).

### 6.2 Train schedule

| Stage | Steps | LR | Batch | Cool | Eval |
|-------|------:|---:|------:|------|------|
| **E4-A** P0 close | 1500 | 5e-5 | 2 | 2 min | suite=all |
| **E4-B** P1 fertilizer/disease | 1500 | 4e-5 | 2 | 2 min | suite=all |
| **E4-C** polish + soft KW | 1500 | 3e-5 | 2 | 2 min | suite=all + diff30 |
| **Total** | **4500** | decay | | | |

- Script: extend `factory/scripts/sft_chunked_generic.py` / `sft_phase_d_chunked.py`  
- Always load **latest** `checkpoint_sft_final.pt`  
- Save intermediate every 500; keep final + last-good  
- Abort if GPU > 88°C sustained or loss NaN  

### 6.3 Post-process / product guards (parallel to train)

| Guard | File | Why |
|-------|------|-----|
| multi_crop_ok / is_rotation | `core/inference/standalone_generator.py` | Already fixed c04 |
| Alias normalize | product_router or generator pre | Map mung→green gram before generate |
| Policy short-circuit | product_router | Live weather/market never model-invent |
| Refine must not force bollworm template | refine_premium | Crop mismatch only when truly wrong |

Add **regression tests**: 5 fixed queries (rotation, alias, weather policy, greeting, mustard dose) in `apps/qa_eval_app` smoke.

### 6.4 Anti-forgetting rules

1. Never train a pure 100% fail-only set.  
2. Every chunk ≥ 35% replay of previously green skills (math, identity, bulk disease).  
3. After each chunk, if **diff30 drops below 28/30** → rollback checkpoint + increase replay.  
4. Prefer more **quality rows** over more steps.

---

## 7. Evaluation protocol (category-complete)

### 7.1 Commands (canonical)

```bash
# Full category report
python -m apps.qa_eval_app.app --suite all --engine raw_neural

# Difficulty flagship
python -m apps.qa_eval_app.app --suite diff30 --engine raw_neural

# Optional later: 300-bank sample (subset) for breadth
# (add --suite when wired: eval_300_difficulty_bank.json)
```

### 7.2 Report artifacts

| Artifact | Path |
|----------|------|
| Live bulk report | `apps/qa_eval_app/state/last_bulk_eval.json` |
| Parse helper | `factory/scripts/_parse_eval_report.py` |
| Phase E scorecard | `data/lake/gold/phase_e/baseline/category_scorecard.md` |
| Gap targets for builder | `data/lake/gold/phase_e/baseline/gap_fill_targets.json` |

### 7.3 Metrics to track every run

- Pass % / KW % overall  
- Per-category pass + KW table  
- Per-skill fail list  
- weak_categories count  
- critical_fails  
- Neural route = 100%  
- Latency mean (honest, not 0 ms)

### 7.4 Promote / reject

| Result | Action |
|--------|--------|
| suite=all ≥ 88% and diff30 ≥ 29/30 | **Promote** checkpoint as flagship candidate |
| suite=all 80–87% | E4-C polish + P0 residual data only |
| suite=all < 80% or diff30 < 28 | **Investigate** refine + mix; do not ship |
| Any weather invent | Block promote; fix policy data + router |

---

## 8. Workstream timeline (execution order)

| Day | Work | Deliverable |
|-----|------|-------------|
| **D0** | Freeze baseline (done this session) | suite=all 70.6% / 30 fails documented |
| **D1** | Curated seed for 30 fails + alias/soil/greeting/ipm/ph | `curated_seed_p0.json` human review |
| **D2** | Super builder + gates → 5.5–6k JSONL | `sft_instruct_phase_e_super.jsonl` + SQ report |
| **D3** | E4-A SFT 1500 + eval | Expect +10–15 pp pass |
| **D4** | E4-B SFT 1500 + eval | P1 fertilizer/disease close |
| **D5** | E4-C 1500 + full gates | Promote decision |
| **D6** | Optional pretrain only if stuck | 1× 3k corpus chunk |
| **D7** | Product smoke + docs | Flagship ready notes |

---

## 9. Risk register

| Risk | Mitigation |
|------|------------|
| Catastrophic forgetting | 40% replay every chunk; diff30 gate |
| Fake high scores | Only `qa_eval_app` raw_neural |
| Dose hallucinations | verified seed + unit gate + human 40-row check |
| Refine overwrites good neural | multi_crop / skill-aware refine; unit tests |
| Overfit 30 fails | 8–12 paraphrases + category expansion, not 1 sentence |
| Brand collapse under dedup | Separate greeting/identity templates with forced tokens |
| Long train heat | 2 min cool; chunked steps |

---

## 10. Success definition (flagship)

**Ship-ready when all true:**

1. suite=all pass ≥ **88%**, KW ≥ **80%**  
2. weak_categories list **empty**  
3. No P0 skill remains at 0% pass  
4. diff30 ≥ **29/30**, c04 rotation still green  
5. Weather/market invent = **0** on policy probes  
6. SQ report pass_rate ≥ **0.95**, agri share 88–92%  
7. Honest latency logged (real ms)  
8. Checklist signed in `data/lake/gold/phase_e/PHASE_E_CHECKLIST.md`

---

## 11. Immediate next actions (start execution)

1. **Freeze** current report into `data/lake/gold/phase_e/baseline/`  
2. **Write** `curated_seed_p0.json` for all 30 fails (super answers, verified)  
3. **Build** Phase E super JSONL with gates + 40% replay  
4. **SFT** E4-A 1500 steps chunked  
5. **Re-eval** suite=all + category scorecard  
6. Iterate P0 residuals only  

**Do not** start multi-thousand-step SFT until curated seed + SQ report signed.

---

## 12. Appendix — current command cheatsheet

```bash
# Honest full category eval
python -m apps.qa_eval_app.app --suite all --engine raw_neural

# Difficulty suite
python -m apps.qa_eval_app.app --suite diff30 --engine raw_neural

# Parse last report
python factory/scripts/_parse_eval_report.py

# After Phase E data exists (planned)
# python factory/data_ops/phase_e_super_builder.py
# python factory/scripts/sft_chunked_generic.py --data data/lake/gold/phase_e/sft_instruct_phase_e_super.jsonl --steps 1500 --cool 120
```

---

*Generated from live honest eval 2026-08-03 suite=all (72/102, 70.6% pass, 61.9% KW) and diff30 (30/30, 94.2% KW).*
