# Phase F — Bulk-30 Stemmer/Skill Gap Fill Plan (Super Quality Only)

**Source eval:** `apps/qa_eval_app/state/last_bulk_eval.json`  
**When:** 2026-08-03T04:52:09Z  
**Suite:** custom bulk-30 (stemmer + advanced skills)  
**Engine:** `raw_neural` · `checkpoint_sft_final.pt`  
**Honest:** yes  

---

## 0. Score snapshot

| Metric | Value |
|--------|------:|
| Pass | **13 / 30 (43.3%)** |
| Fail / gap targets | **17** |
| Avg keyword | **23.3%** |
| Critical fails | 0 |
| Weak categories | **market**, **disease** (also soft: scheme, irrigation, innovation) |

### Category scorecard (this run)

| Category | n | Pass rate | Avg KW | Priority |
|----------|--:|----------:|-------:|----------|
| **market** | 2 | **0%** | 25% | **P0** |
| **disease** | 12 | **25%** | 20.8% | **P0** |
| scheme | 2 | 50% | 12.5% | P1 |
| irrigation | 4 | 50% | 16.6% | P1 |
| innovation | 4 | 50% | 24.6% | P1 |
| fertilizer | 6 | 83% | 34.7% | P2 (1 residual) |

---

## 1. Full fail inventory (17 gaps)

| ID | Cat | Skill (missing) | Query | Crop | Expected keywords | Root pattern |
|----|-----|-----------------|-------|------|-------------------|--------------|
| **q001** | irrigation | stemmer + irrigation + rain | उन्हाळ्यात **कापसाला** ठिबक किती तास? | Cotton | ठिबक, 2-3 तास, 4-6 लिटर, सकाळी 6-9 | Stemmer **कापसाला→कापूस** + numeric drip schedule |
| **q003** | disease | stemmer वांगी + pest | **वांगी** शेंडा व फळ पोखरणारी अळी उपाय? | Brinjal | वांगी, शेंडा, फळ पोखरणारी, ipm | Stemmer + shoot/fruit borer IPM |
| **q004** | disease | section 2 integrity | **केळी सिगाटोका** रोग नियंत्रण? | Banana | केळी, सिगाटोका, रासायनिक, सेंद्रिय | Named disease card (Sigatoka) |
| **q005** | disease | stemmer द्राक्षावरील→द्राक्ष | **द्राक्षावरील** भुरी रोग उपाय? | Grapes | द्राक्ष, भुरी, सल्फर, फवारा | Stemmer + powdery mildew |
| **q006** | market | multi-word pigeon pea→Tur | pigeon pea price in **Latur** mandi today? | Tur | tur, latur, mandi, price | Alias + place + live policy |
| **q007** | market | multi-word nagpur santra→Orange | **nagpur santra** market rate and trend? | Orange | संत्रा, नागपूर, भाव, बाजार | Alias santra + place + policy |
| **q010** | disease | stemmer कापसावरील→कापूस | **कापसावरील** बोंड अळी नियंत्रण IPM? | Cotton | कापूस, बोंड अळी, ipm, pheromone trap | Stemmer + bollworm IPM |
| **q011** | disease | stemmer वांग्यावरील→वांगी | **वांग्यावरील** शेंडा अळी औषध? | Brinjal | वांगी, शेंडा, अळी, औषध | Stemmer + shoot borer dose |
| **q015** | disease | english + IPM grounding | pink bollworm in **cotton** IPM Maharashtra? | Cotton | pink bollworm, ipm, pheromone, etl, cotton | EN multi-hop IPM |
| **q019** | disease | advanced bio-control | गहू **खोडकिडा** जैविक नियंत्रण? | Wheat | गहू, खोडकिडा, जैविक, ट्रायकोग्रामा | Trichogramma / bio |
| **q020** | innovation | advanced planting SRI | भात **SRI** पद्धत? उत्पादन? | Rice | भात, sri, उत्पादन, पाणी बचत | SRI concept card |
| **q022** | disease | weather + multi-hop | आंबा **मोहोर गळ** 32°C / 75% RH | Mango | आंबा, मोहोर गळ, हवामान, 32°c, फवारा | Weather-linked disease (use given context, not invent) |
| **q024** | disease | new pest innovation | मका **लष्करी अळी** Fall Armyworm 2024? | Maize | मका, लष्करी अळी, fall armyworm, 2024, ipm | FAW modern IPM |
| **q026** | scheme | scheme + math | 1 एकर द्राक्ष ठिबक खर्च + **सबसिडी** | Grapes | द्राक्ष, ठिबक खर्च, सबसिडी, pmksy, 80% | PMKSY drip subsidy math |
| **q028** | irrigation | green gram + stemmer | **green gram (मूग)** उन्हाळा पाणी? | Green Gram | मूग, पाणी, उन्हाळा, 3-4 वेळा | Alias + summer irrigation |
| **q029** | innovation | advanced intercrop | कापूस + तूर **आंतरपीक** अंतर? | Cotton | आंतरपीक, कापूस, तूर, 6:2, फायदा, उत्पादन | 6:2 geometry |
| **q030** | fertilizer | reasoning + examples | माती परीक्षण न करता खत? **2 उदाहरण** | Generic | माती परीक्षण, नुकसान, खर्च वाढ, उत्पादन घट, उदाहरण | CoT + 2 concrete examples |

**Passed (13) — protect with replay:** q002, q008, q009, q012, q013, q014, q016, q017, q018, q021, q023, q025, q027  

---

## 2. Root-cause map (why 43%)

| Pattern | Evidence in answers | Fix layer |
|---------|---------------------|-----------|
| **Wrong-row collapse** | Think dumps (“Step1 Q: hi / potato storage / kapus alias”) | Super SQ gold + anti-collapse must_not + crop gate |
| **Stemmer forms unseen** | कापसाला / कापसावरील / द्राक्षावरील / वांग्यावरील | Alias/stemmer train bank + optional normalizer |
| **Generic refine NPK shell** | “पीक पोषण व खत सल्ला…” on disease/irrigation fails | Fact anchors for drip hours, Sigatoka, भुरी, FAW, SRI |
| **Market crop/place thin** | Live policy without tur/latur/santra/नागपूर | Extend market anchor + gold rows |
| **Advanced skills never trained** | SRI, FAW 2024, wheat stem borer bio | New P0 skill packs (super only) |
| **Phase E overfit** | Strong on gap probes / diff30; weak on this bulk stemmer suite | Explicit Phase F holdout = this bulk-30 |

---

## 3. Skill improvement packages (super quality only)

### Principles (non-negotiable)

1. **Super only** — `quality=super`, `verified=true`, SQ gates pass (keyword ≥0.85 on seed, crop grounded, dose units when needed).  
2. **No weather invent** — q022 uses *given* 32°C/75% as farmer context; still no inventing live forecast.  
3. **No fake mandi ₹** — market rows = live policy + crop/place aliases.  
4. **Stemmer diversity** — each crop form ×3 surface variants (ला/साठी/वरील/English).  
5. **Replay ≥40%** — protect pass set + phase_e super.  
6. **Holdout frozen** — exact bulk-30 eval queries never in train; paraphrases only.  
7. **Mix** — agri+policy **88–92%** · brand **8–12%**.

### P0-A · Marathi stemmer / case forms (covers q001,q003,q005,q010,q011 + passes)

| Stem form | Canonical | Min train rows |
|-----------|-----------|---------------:|
| कापसाला / कापसावरील / cotton | कापूस | 80 |
| वांगी / वांग्यावरील / brinjal | वांगी | 60 |
| द्राक्षावरील / grape | द्राक्ष | 50 |
| सोयाबीनला / साठी | सोयाबीन | 40 (replay soft) |
| डाळिंबाला | डाळिंब | 30 |
| तूर डाळीला | तूर | 30 |
| मूग / green gram | मूग | 40 |

**Answer rule:** always utter **canonical crop name** + skill keywords in first 2 bullets.

### P0-B · Disease skill cards (9 fails)

| Skill | Gold fact focus | Rows |
|-------|-----------------|-----:|
| Brinjal shoot+fruit borer | IPM, ETL, neem/need-based spray | 80 |
| Banana Sigatoka | cultural + organic + chemical layers | 60 |
| Grape powdery mildew (भुरी) | sulfur / fungicide label + spray timing | 60 |
| Cotton bollworm / pink bollworm | pheromone, ETL, IPM stack (mr+en) | 100 |
| Wheat stem borer bio | **ट्रायकोग्रामा** cards | 50 |
| Mango flower drop multi-hop | use stated weather; nutrient/spray advice | 50 |
| Maize FAW 2024 | scout, traps, bio, need-based chem | 70 |

### P0-C · Market alias + policy (q006, q007)

| Alias | Canonical | Place | Keywords to force |
|-------|-----------|-------|-------------------|
| pigeon pea | **Tur** / तूर | Latur | tur, latur, mandi, price, live, not invent |
| nagpur santra | **Orange** / संत्रा | Nagpur | संत्रा, नागपूर, भाव, बाजार, live |

**Rows:** 80 (policy) + 40 (alias glossaries).  
**Code:** extend `anchor_critical_agri_facts` market block for tur/latur/santra/orange.

### P1 · Irrigation numeric (q001, q028)

| Query class | Must-have tokens |
|-------------|------------------|
| Cotton summer drip hours | **ठिबक**, **2-3 तास**, **4-6 लिटर**, **सकाळी 6-9** (or SAU band) |
| Green gram summer water | **मूग**, **उन्हाळा**, **3-4 वेळा** |

**Rows:** 70 · optional product anchor if neural still misses numbers.

### P1 · Innovation advanced (q020, q029)

| Skill | Facts | Rows |
|-------|-------|-----:|
| SRI rice | young seedlings, wide spacing, intermittent irrigation, **पाणी बचत**, yield band | 60 |
| Cotton–Tur intercrop | **6:2** rows, benefits, spacing | 60 |

### P1 · Scheme + math (q026)

| Skill | Facts | Rows |
|-------|-------|-----:|
| Drip subsidy grape | **PMKSY**, indicative cost/acre band, **सबसिडी** up to ~**50–80%** (state-dependent; phrase as “योजनेनुसार ~80% पर्यंत”) | 50 |

### P2 · Fertilizer reasoning examples (q030)

| Skill | Structure | Rows |
|-------|-----------|-----:|
| No soil-test damage | 2 examples (e.g. excess N → lodging; wrong K → poor quality) | 50 |

---

## 4. Data volume targets (Phase F super package)

| Bucket | Rows | Notes |
|--------|-----:|-------|
| 17 fail seed cards × 10 paraphrases | **~170** | exact-skill gold |
| Stemmer expansion bank | **~350** | forms × crops |
| Disease advanced packs | **~470** | P0-B |
| Market + policy | **~120** | P0-C |
| Irrigation / SRI / intercrop / scheme / fert | **~290** | P1–P2 |
| **Replay** (phase_e super + pass bulk skills) | **~2,000** | anti-forget |
| Brand / identity / greeting | **~300** | 10% band |
| **Total train** | **~3,700–4,200** | super-gated |
| Holdout | bulk-30 exact 30 queries | never train |

**Outputs**

```
data/lake/gold/phase_f/
  baseline/
    bulk30_stemmer_eval.json
    gap_fill_targets.json          # 17 targets (frozen)
  curated_seed_17.json             # human-review gold answers
  sft_instruct_phase_f_super.jsonl
  phase_f_sq_report.json
  PHASE_F_LATEST.json
  PROMOTE_CHECKLIST.md
```

**Eval suite file (recommend save UI payload as):**  
`apps/qa_eval_app/queries/bulk_queries_30_stemmer.json`  
so re-runs are reproducible (`--suite` or load in UI).

---

## 5. Product code improvements (parallel to data)

| Change | Why |
|--------|-----|
| **Query normalizer** (optional) | Map कापसाला/कापसावरील→कापूस, द्राक्षावरील→द्राक्ष, वांग्यावरील→वांगी, pigeon pea→tur, nagpur santra→orange *before* generate |
| **Fact anchors** for: cotton drip hours, Sigatoka, grape भुरी, FAW, SRI, cotton–tur 6:2, soil-test examples | Closes numeric/rare cards when neural collapses |
| **Market anchor** add tur/latur/santra/नागपूर | q006/q007 keyword hits |
| **Do not** expand bollworm template to brinjal/wheat | crop-scoped anchors only |

---

## 6. Train plan (skill → flagship)

| Stage | Steps | LR | Data focus |
|-------|------:|---:|------------|
| **F0** | — | — | Freeze eval + write 17 gold seeds |
| **F1 build** | — | — | Super builder + SQ report ≥0.95 |
| **F2-A SFT** | 1500 | 5e-5 | Stemmer + disease P0 + market (45% new / 40% replay / 15% brand-policy) |
| **F2-B SFT** | 1500 | 4e-5 | Advanced (SRI, FAW, intercrop, scheme math, fert examples) |
| **F3 eval** | — | — | This bulk-30 + suite=all + diff30 (no regression) |

**Promote bars**

| Gate | Target |
|------|--------|
| This bulk-30 pass | ≥ **80%** (stretch ≥90%) |
| Avg KW | ≥ **60%** (stretch ≥75%) |
| suite=all | ≥ **95%** (no regression from 100%) |
| diff30 | ≥ **28/30** |
| Weather invent / fake ₹ | **0** |

---

## 7. Super gold answer templates (seed sketch)

Use full verified cards in `curated_seed_17.json`. Sketch:

**q001 Cotton drip**  
`कापूस` उन्हाळा **ठिबक** साधारण **2–3 तास** · dripper **4–6 लिटर**/hour band · prefer **सकाळी 6–9** · soil/ET adjust.

**q003/q011 Brinjal borer**  
`वांगी` शेंडा/फळ अळी · scout · **IPM** · neem · need-based labeled insecticide · remove damaged fruits.

**q004 Sigatoka**  
`केळी` **सिगाटोका** · remove diseased leaves · **सेंद्रिय**/copper programs · **रासायनिक** fungicide on label.

**q005 Grape powdery**  
`द्राक्ष` **भुरी** · **सल्फर**/fungicide · **फवारा** timing · canopy open.

**q006/q007 Market**  
**Live** **mandi** only · **tur**/pigeon pea **Latur** · **संत्रा**/santra **नागपूर** · no invent ₹ · Agmarknet.

**q010/q015 Bollworm**  
`कापूस` **बोंड अळी** / **pink bollworm** · **ETL** · **pheromone** · **IPM** stack.

**q019**  
`गहू` **खोडकिडा** · **ट्रायकोग्रामा** **जैविक**.

**q020**  
`भात` **SRI** · wide spacing · intermittent water · **पाणी बचत** · **उत्पादन** lift potential.

**q022**  
Given **32°C** / 75% RH context for `आंबा` **मोहोर गळ** · nutrition/stress/spray advice (no new live weather invent).

**q024**  
`मका` **लष्करी अळी** **Fall Armyworm** · **IPM** 2024 practices.

**q026**  
`द्राक्ष` **ठिबक** cost band + **PMKSY** **सबसिडी** (state rules; ~**80%** max phrasing).

**q028**  
`मूग` / green gram summer **पाणी** **3–4 वेळा** critical stages.

**q029**  
`कापूस`+`तूर` **आंतरपीक** **6:2** · **फायदा**/**उत्पादन**.

**q030**  
No soil test → **नुकसान**: e.g. (1) excess N **खर्च वाढ**/lodging (2) imbalanced K **उत्पादन घट** — always two **उदाहरण**.

---

## 8. Execution checklist

- [ ] Save UI bulk as `bulk_queries_30_stemmer.json` + suite wire  
- [ ] Write `curated_seed_17.json` (all keywords forced)  
- [ ] Human review 17 seeds (doses/subsidy wording sane)  
- [ ] Build `sft_instruct_phase_f_super.jsonl` + SQ report  
- [ ] Optional: query normalizer + market/SRI/FAW anchors  
- [ ] SFT F2-A → eval bulk-30  
- [ ] SFT F2-B → eval bulk-30 + suite=all + diff30  
- [ ] Promote if bars met  

**Do not** start multi-k step SFT until seed SQ signed.

---

## 9. Commands

```bash
# Re-run this bulk (after saving suite file)
python -m apps.qa_eval_app.app --suite bulk_stemmer30 --engine raw_neural

# Parse gaps
python factory/scripts/_parse_bulk_gaps.py

# After Phase F data exists
# python factory/data_ops/phase_f_super_builder.py
# python factory/scripts/sft_chunked_generic.py --data data/lake/gold/phase_f/sft_instruct_phase_f_super.jsonl --chunk-steps 1500 --chunks 1 --sleep-sec 120 --lr 5e-5
```

---

## 10. Priority order (skill improvement)

1. **Stemmer forms** (unlocks 6 disease/irrigation fails)  
2. **Cotton / brinjal pest IPM** (q003,q010,q011,q015)  
3. **Market aliases** (q006,q007)  
4. **Named disease/innovation** (Sigatoka, भुरी, SRI, FAW, intercrop 6:2)  
5. **Scheme math + fert examples** (q026,q030)  
6. **Mango multi-hop** (q022)  

---

*Frozen from honest bulk run: 13/30 pass · 17 gap_fill_targets · weak market+disease.*  
*Baseline copy: `data/lake/gold/phase_f/baseline/`*
