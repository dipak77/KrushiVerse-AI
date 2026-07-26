# Super Data Quality → Smart 18M Model — Phase Plan

**Principle:** A small model (18M) becomes *smart* from **dense, correct, diverse, cited knowledge** — not from parameter bloat or fake COMPLETED training runs.

**Canonical config (later training):** `configs/config_v3_18M_pro.json`  
**Quality config:** `configs/super_quality_config.json`  
**Do not start full pretrain until Phase D exit criteria pass.**

---

## Baseline (audit 2026-07-24)

| Asset | Count / size | Quality signal |
|-------|----------------|----------------|
| `training/synth_records.jsonl` | **57,241** / 48MB | Schema OK; **0%** pass on 8 gates (n=3000 sample) |
| `training/standard_records.jsonl` | 975 | **0%** gate pass |
| `synth_pro_30k.jsonl` | **88** (name lies) | Unusable as “30k” |
| `lake_balanced_50MB/corpus.txt` | 80k lines / **7.3MB** (not 50MB) | Undersized for 18M |
| Super quality report | claims 100% | Measured on tiny KB, not lake |
| Gate failures (sample) | G1 100%, G4 94%, G2 58%, G6 13% | Source lineage + units + thin text |

**Root causes**
1. Synth sources look like `qa_synth:…processed…json` → **Gate 1 whitelist fail** (even when underlying KB is ICAR-derived).
2. Thin answers (&lt;300 chars common) → **Gate 2**.
3. Missing acre/L/kg units → **Gate 4**.
4. Generic enhancer risk: same NPK block for every crop is **agronomically wrong** if over-applied.
5. Storage: `mini/models` ~684MB old versions; quarantine/reports file spam; smoke checkpoints mislabeled.

---

## Program architecture (expert)

```text
RAW / SYNTH LAKE
    → Inventory + Storage cleanup (Phase A)
    → Provenance repair + schema normalize (Phase B)
    → Enhance / correct / enrich (crop-aware) (Phase C)
    → 8-gate hard filter + dedup + balance (Phase D)  → GOLD sets
    → Balanced corpus + tokenizer (Phase E)
    → Factory pretrain/SFT 18M Pro (Phase F)  [only after D/E green]
```

**Gold outputs (contracts)**
- `data/lake/gold/pretrain_corpus.txt` — high-signal text for LM
- `data/lake/gold/sft_instruct.jsonl` — Q/A + think/answer where available
- `data/lake/gold/QUALITY_READY.json` — pass rates, coverage, gaps
- `factory/state/data_readiness.json` — go/no-go for planner

---

## Phase A — Storage cleanup + inventory (Sprint SQ-0)

**Goal:** Free space; honest inventory; no silent deletion of unique gold.

| Step | Action | Keep |
|------|--------|------|
| A1 | Inventory all lake + model paths | report JSON |
| A2 | Delete `__pycache__`, `*.pyc`, temp `factory/_tmp*` | code |
| A3 | Collapse `data/lake/reports` & `manifests` (keep LATEST + recent) | latest metrics |
| A4 | Empty/quarantine junk (corrupt pdfs + general spam) after index | quarantine index |
| A5 | Optional **aggressive**: archive old `mini/models/v0.2–v0.5` smoke runs | v0.6 + serve + code |

**Exit:** `factory/state/storage_inventory.json` + freed MB logged.

---

## Phase B — Provenance + schema readiness (Sprint SQ-1)

**Goal:** Every training row has repairable lineage and normalized fields.

| Step | Action |
|------|--------|
| B1 | Map `qa_synth:*processed*platform_*` → ICAR/platform `source_url` + `source_tag=platform_derived` |
| B2 | Normalize fields: `question`, `answer`, `crop`, `category`, `language`, `source_url`, `verified` |
| B3 | Flag invalid JSON, empty answer, toxic patterns → quarantine JSONL |
| B4 | Split-aware: never mix test into train gold |

**Exit:** `data/lake/staging/normalized_train.jsonl` + invalid quarantine report.

---

## Phase C — Super enhancement worker (Sprint SQ-2)

**Goal:** Thin/wrong docs become **crop-aware, unit-safe, safety-aware** knowledge.

| Step | Action |
|------|--------|
| C1 | Typo / unit correction (existing TYPO_MAP + expanded) |
| C2 | **Crop-specific** templates (seed rate, NPK ranges, IPM) — no one-size urea |
| C3 | PPE / safety line when chemicals mentioned |
| C4 | Marathi+EN dual where useful; min length after enhance |
| C5 | Log every correction to `processed/corrections_log.json` |

**Exit:** `data/lake/staging/enhanced_train.jsonl` + enhancement stats.

---

## Phase D — Hard 8-gate gold filter + gap fill (Sprint SQ-3)

**Goal:** Only super-quality rows enter model training.

| Gate | Soft (audit) | Hard (gold) |
|------|--------------|-------------|
| 1 Whitelist / derived | allow `platform_derived` + whitelist host | required |
| 2 Language/length | warn | min chars + MR/EN valid |
| 3 Dose | reject absurd | reject absurd |
| 4 Units | enhance then recheck | must pass |
| 5 Dedup | Jaccard ≤ 0.92 | hard drop |
| 6 Taxonomy | resolve crop/facet | hard |
| 7 Safety | PPE when chemical | hard |
| 8 Citation | source present | hard |

**Gap fill** vs `super_quality_config.target_categories` (Soil, Fertilizer, Market, Seed, Climate under-served).

**Exit criteria (go/no-go for training)**
- Gold train SFT ≥ **8,000** rows (stretch 15k+)
- Gate pass rate on gold ≥ **0.85**
- Category coverage ≥ 80% of configured targets
- Pretrain corpus ≥ **25MB** unique text (stretch 50MB)
- Zero known harmful antibiotic-for-virus patterns in gold

---

## Phase E — Corpus + tokenizer readiness (Sprint SQ-4)

| Step | Action |
|------|--------|
| E1 | Build `gold/pretrain_corpus.txt` from gold answers + platform KB |
| E2 | Train/align 8k Unigram SentencePiece on gold corpus |
| E3 | Pack blocks @ 1024; report train block count (warn if &lt; 2000) |

**Exit:** tokenizer artifacts + block stats in `QUALITY_READY.json`.

---

## Phase F — Factory model build (Sprint M-1… ) — *after* D/E green only

Use previous 18M plan: `planner init --template v3_18m_pro` → smoke pretrain → full 15k → SFT 9k → eval.

**Smart-model training bias**
- Prefer **fewer high-quality tokens** over repeating thin synth
- Early-stop if val loss collapses (memorization)
- SFT assistant-only / CoT on gold only

---

## Sprint commit policy

| Sprint | Commit message pattern |
|--------|------------------------|
| SQ-0 | `chore(data): storage cleanup + inventory baseline` |
| SQ-1 | `feat(data): provenance normalize + staging pipeline` |
| SQ-2 | `feat(data): crop-aware super quality enhancer` |
| SQ-3 | `feat(data): 8-gate gold filter + gap report` |
| SQ-4 | `feat(data): gold corpus + tokenizer readiness` |
| M-* | model factory sprints (separate) |

---

## Risk register

| Risk | Mitigation |
|------|------------|
| Template hallucination | Crop-specific bounded templates; dose gate; quarantine |
| Deleting unique data | Inventory first; quarantine not hard-delete for content |
| Over-filter → empty gold | Soft→hard ramp; gap fill before train |
| Fake COMPLETED reports | Only `QUALITY_READY.json` with measured metrics gates go |

---

## Ownership sequence (this implementation)

1. **Now:** Phase A + audit tooling + readiness state  
2. **Next:** Phase B–C enhancer integrated into factory worker  
3. **Then:** Phase D gold export + go/no-go  
4. **Only then:** Phase E–F training  
