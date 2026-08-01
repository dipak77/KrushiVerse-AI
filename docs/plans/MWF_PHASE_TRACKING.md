# MWF Phase Tracking Report

**Program:** Model Worker Factory (MWF) v2  
**Canonical decision:** Factory is the only autonomous stage-wise builder; one `kv-agri-18m` family; `core` is shared library; official releases live in the registry; continuous learning via SFT/LoRA + RAG refresh (not a second parallel model stack).

**Last updated:** 2026-08-01  
**Current phase:** Phase 7 Wave A–E COMPLETE (top-class orchestration)  
**Next phase:** Operate continuous weekly/RAG; optional P6 live Cloud Run / cost dry-run; P5-07 worker prune

Use this document as the **source of truth for continue-work**, phase status, and next-plan inputs.

**Decision lock:** [`MWF_DECISION_LOCK.md`](./MWF_DECISION_LOCK.md)

---

## Phase 0 — Decision lock & freeze — COMPLETE

**Goal:** Lock architecture roles, single model family, freeze legacy lines, document only-allowed train path.

### Task checklist

| ID | Task | Status | Evidence / location |
|---|---|---|---|
| P0-01 | Write / expand decision lock (D1–D10 + rules) | ✅ | `docs/plans/MWF_DECISION_LOCK.md` |
| P0-02 | Declare factory as only builder | ✅ | `factory/CANONICAL.md`, `factory/README.md` |
| P0-03 | Declare core as library only | ✅ | `core/LIBRARY.md`, `core/__init__.py` |
| P0-04 | Canonical family `kv-agri-18m` in paths | ✅ | `core/paths.py` (`MODEL_FAMILY`, `FROZEN_LEGACY_*`) |
| P0-05 | Freeze legacy v0.x lines (markers) | ✅ | `core/models/FROZEN_LEGACY.md` + per-dir `FROZEN.md` |
| P0-06 | Freeze legacy VERSION_REGISTRY in core | ✅ | `core/models/VERSION_REGISTRY.json` (`frozen: true`) |
| P0-07 | Document only-allowed train commands | ✅ | decision lock + factory CANONICAL |
| P0-08 | Phase tracking starts at Phase 0 | ✅ | this file |

### Phase 0 exit criteria

| Criterion | Met? |
|---|---|
| Written decision lock with single family + builder/library split | ✅ |
| Legacy lines marked frozen on disk | ✅ |
| `core.paths.MODEL_FAMILY == "kv-agri-18m"` | ✅ |
| No new production training directed at `core/models/v0.x` | ✅ (policy + markers) |
| Clear next phase = Phase 1 | ✅ |

### Phase 0 verification

```powershell
python -c "from core.paths import MODEL_FAMILY, CANONICAL_BUILDER, FROZEN_LEGACY_MODEL_LINES; print(MODEL_FAMILY, CANONICAL_BUILDER, len(FROZEN_LEGACY_MODEL_LINES))"
# expect: kv-agri-18m factory 6

python -c "from pathlib import Path; assert Path('docs/plans/MWF_DECISION_LOCK.md').exists(); assert Path('factory/CANONICAL.md').exists(); assert Path('core/LIBRARY.md').exists(); assert Path('core/models/v0.4-agri-qa/FROZEN.md').exists(); print('phase0 files ok')"
```

---

## Phase 1 — Unblock factory + registry + serve pointer — COMPLETE

**Goal:** Factory imports work; canonical config present; registry points production at factory SFT; apps serve `kv-agri-18m@production`.

### Task checklist

| ID | Task | Status | Evidence / location |
|---|---|---|---|
| P1-01 | `mini` compatibility shim (`mini.*` → `core.*`) | ✅ verified | `mini/__init__.py` |
| P1-02 | Restore `configs/config_v3_18M_pro.json` | ✅ verified | `configs/config_v3_18M_pro.json` (3934 B) |
| P1-03 | Copy v2 config into `configs/` for legacy tools | ✅ verified | `configs/config_v2_12M_fixed.json` |
| P1-04 | Model registry package + JSON | ✅ verified | `factory/registry/` |
| P1-05 | Registry CLI (`status/resolve/promote/register`) | ✅ verified | `python -m factory.registry status` |
| P1-06 | Production = `3.0.0` → factory SFT checkpoint | ✅ verified | `ok: true` → `checkpoint_sft_final.pt` |
| P1-07 | Standalone generator uses registry + `core/tokenizer` | ✅ verified | `standalone_generator.py` |
| P1-08 | App config default `MINI_MODEL_VERSION=production` | ✅ verified | `config.py` + `.env.example` |
| P1-09 | `mini_bridge` serves 18M Pro via registry | ✅ verified | registry routing helpers |
| P1-10 | API health / preload / synthesizer labels | ✅ verified | `local_model=kv-agri-18m@production` |
| P1-11 | Hardened server loads registry production | ✅ verified | `server_hardened.py` |
| P1-12 | `core` package docs: library-only | ✅ | `core/LIBRARY.md` (Phase 0) |
| P1-13 | Phase tracking + Phase 1 smoke script | ✅ | this file + `scripts/smoke_phase1.ps1` |

### Phase 1 exit criteria

| Criterion | Met? |
|---|---|
| `import mini.models...` works | ✅ |
| `from factory.pretrain_18M_pro import Pretrainer18MPro` works | ✅ |
| Canonical config on disk | ✅ |
| Registry resolves SFT `ok: true` | ✅ |
| Default product model version = production 18M | ✅ |

### Phase 1 smoke (re-run anytime)

```powershell
.\scripts\smoke_phase1.ps1
# or:
python -c "from mini.models.v3_18M_pro import build_18M_pro_model; print('mini shim ok')"
python -c "from factory.pretrain_18M_pro import Pretrainer18MPro; print('pretrain import ok')"
python -m factory.registry status
python -m factory.registry resolve --stage sft
```

---

## Phase 2 — Single lineage + stage-wise autonomy — COMPLETE

**Goal:** Reliable retries, checkpoint manifests, register→gate→promote lineage, overfit guards, official artifact layout.

| ID | Task | Status | Evidence / location |
|---|---|---|---|
| P2-01 | Enforce `max_attempts` + backoff in planner | ✅ verified | `TaskStore.can_schedule` retries FAILED; exhausted blocked |
| P2-02 | Write `manifest.json` on checkpoint save | ✅ verified | `factory/manifest.py`; pretrain + SFT call sites |
| P2-03 | DAG stages: `register` → `gate` → `promote` | ✅ verified | workers + `TASK_DAG.template.v3_18M_pro.json` |
| P2-04 | Fail closed on config/tokenizer hash | ✅ verified | `verify_config_tokenizer` ok |
| P2-05 | Overfit abort in pretrain | ✅ verified | `abort_overfit_early_collapse` in pretrain |
| P2-06 | Artifacts layout `artifacts/models/kv-agri-18m/` | ✅ verified | `promote_to_artifacts` → `3.0.0` |
| P2-07 | Deprecate dual orchestrator CLI | ✅ verified | `core/orchestrator` MWF deprecation |
| P2-08 | Dry-run + execute register/gate smoke | ✅ verified | exit 0; `scripts/smoke_phase2.ps1` |

### Phase 2 exit criteria

| Criterion | Met? |
|---|---|
| FAILED tasks retry until max_attempts | ✅ |
| Exhausted failures not re-scheduled | ✅ |
| Manifest written for SFT checkpoint | ✅ |
| register/gate/promote dry-run exit 0 | ✅ |
| Production registry still 3.0.0 after smoke | ✅ |

### Phase 2 smoke

```powershell
.\scripts\smoke_phase2.ps1
```

---

## Phase 3 — Continuous self-learning loop — COMPLETE

**Goal:** Closed loop feedback → delta dataset → light SFT/LoRA → compare → optional promote; daily RAG refresh without weight train.

| ID | Task | Status | Evidence / location |
|---|---|---|---|
| P3-01 | Feedback capture API + store | ✅ | `POST /api/feedback`, `factory/learning/feedback.py` |
| P3-02 | Dataset delta builder worker | ✅ | `factory/learning/delta.py`, `delta_worker` |
| P3-03 | Continuous LoRA/light SFT worker | ✅ | `continuous_sft_worker` (peft LoRA if available, else light SFT) |
| P3-04 | Compare-to-production gate | ✅ | `factory/learning/compare.py`, `compare_worker` |
| P3-05 | Weekly scheduler entrypoint | ✅ | `factory/scripts/run_continuous_weekly.cmd` |
| P3-06 | Daily RAG reindex (no weights) | ✅ | `rag_refresh_worker`, `run_rag_refresh_daily.cmd` |

### Continuous DAG

```powershell
python -m factory.planner init --template continuous --overwrite
python -m factory.planner run --dry-run
# GPU weekly:
factory\scripts\run_continuous_weekly.cmd
# Daily RAG only:
factory\scripts\run_rag_refresh_daily.cmd
```

Template: `factory/TASK_DAG.template.continuous.json`

```text
feedback_harvest → build_sft_delta → continuous_sft_light → compare_to_prod
       → register_continuous_candidate → gate → promote (auto_promote=false)
rag_refresh_daily (parallel, no deps on train)
```

### Phase 3 smoke

```powershell
.\scripts\smoke_phase3.ps1
```

### Cadence

| Cadence | Job | Weights? |
|---|---|---|
| Daily | RAG refresh | No |
| Weekly | Feedback → delta → light SFT/LoRA → compare → register/gate | Yes (light) |
| Manual | Promote 3.1.0 when gate passes | Registry only |
| Major | Full pretrain via `v3_18m_pro` template | Yes (heavy) |

---

## Phase 4 — Product alignment — COMPLETE

**Goal:** Safer public API surface, no unsafe chemical rewrites, honest vision labels, clear worker/docs layout.

| ID | Task | Status | Evidence |
|---|---|---|---|
| P4-01 | Lock CORS + production secret refuse on hardened server | ✅ | `config.CORS_ORIGINS`, `server_hardened` ENV=production check |
| P4-02 | Remove chemical hardcode rewrite in synthesizer | ✅ | `generator.py` — no streptocycline override |
| P4-03 | Worker tree consolidation plan | ✅ | `docs/plans/MWF_WORKER_CONSOLIDATION.md` |
| P4-04 | Honest vision labeling (keyword heuristic) | ✅ | `disease_classifier.py` MODE/disclaimer |
| P4-05 | Docs match apps/core/factory layout | ✅ | `docs/plans/MWF_LAYOUT.md` |

### Phase 4 smoke

```powershell
.\scripts\smoke_phase4.ps1
```

### Production security checklist

1. Set `ENV=production`  
2. Set real `INTERNAL_KEY` + `ADMIN_SECRET` (required for hardened server)  
3. Set `CORS_ORIGINS` to real domains (never `*`)  
4. Public edge = Node gateway → hardened Python infer  
5. `PUBLIC_VIA_GATEWAY_ONLY=true` when ready to document/enforce

---

## Phase 5 — Cleanup, hygiene & operate — COMPLETE

**Goal:** Repo hygiene after MWF 0–4, ignore runtime smoke artifacts, phase-wise commits, ready to operate continuous learning.

| ID | Task | Status | Notes |
|---|---|---|---|
| P5-01 | Gitignore factory smoke dirs + large tokenizer corpora | ✅ | `.gitignore` |
| P5-02 | Remove local `factory/_p*_smoke` temp trees | ✅ | deleted |
| P5-03 | Phase-wise git commits for MWF 0–4 + P5 start | ✅ | `aa04ef03`…`00d9d006` (6 commits) |
| P5-04 | Add `scripts/smoke_all.ps1` one-shot | ✅ | runs p1–p4 |
| P5-05 | Prune `from mini` in factory/apps production code | ✅ | all use `core.*`; tests may still use shim |
| P5-06 | Document operate runbook short form | ✅ | this section |
| P5-07 | Optional: delete unused app worker duplicates | ⬜ | only after audit |

---

## Phase 6 — Deploy readiness & CI — STARTED

**Plan:** `docs/plans/MWF_PHASE6_DEPLOY_PLAN.md`  
**Checklist:** `docs/plans/MWF_DEPLOY_CHECKLIST.md`

| ID | Task | Status | Notes |
|---|---|---|---|
| P6-01 | Production code `core.*` only (no mini) | ✅ | factory + apps |
| P6-02 | GitHub Actions MWF smoke | ✅ | `.github/workflows/mwf-smoke.yml` |
| P6-03 | Deploy checklist (secrets, gateway, registry) | ✅ | `MWF_DEPLOY_CHECKLIST.md` |
| P6-04 | Dockerfile PYTHONPATH/ENV for MWF | ✅ | `deploy/docker/Dockerfile` |
| P6-05 | Live `gcloud run deploy` | ⬜ | needs GCP project access |
| P6-06 | Neural CV (optional) | ⬜ | future product |
| P6-07 | Lightweight Firebase artifact builder | ✅ | `scripts/build_firebase_light.ps1` |
| P6-08 | `.dockerignore` + tightened `.gcloudignore` | ✅ | exclude data/checkpoints/UI |
| P6-09 | Cloud cost optimizer (revisions/images/buckets) | ✅ | `scripts/cloud_cost_optimizer.ps1` + doc |

### Operate runbook (short)

```powershell
# Health
.\scripts\smoke_all.ps1

# Registry
python -m factory.registry status

# Weekly continuous (GPU)
factory\scripts\run_continuous_weekly.cmd

# Daily RAG
factory\scripts\run_rag_refresh_daily.cmd
```

### Phase 5 exit criteria

| Criterion | Met? |
|---|---|
| Smoke dirs not tracked | ✅ |
| Large corpora gitignored | ✅ |
| MWF code committed in phase-wise commits | ✅ target |
| One-shot smoke script | ✅ |

---

## How to continue next session

1. Read **this file** first.  
2. Phase 7 Waves A–E are **complete** — run `.\scripts\smoke_phase7.ps1` / `.\scripts\smoke_orchestration.ps1`.  
3. Operate: weekly continuous (`factory\scripts\run_continuous_weekly.cmd`) + daily RAG.  
4. Optional next: live Cloud Run (P6-05), cost optimizer dry-run, P5-07 worker prune, neural CV.  
5. Ops UX: `python -m factory status --latest` · `streamlit run factory/dashboard.py` · set `MWF_ALERT_WEBHOOK_URL` for alerts.  
6. Do **not** train new production models under `core/models/v0.x`.  
7. Do **not** start a second model family.  

### Key paths (quick map)

```text
docs/plans/MWF_DECISION_LOCK.md   # Phase 0 rules
docs/plans/MWF_PHASE_TRACKING.md  # this report
factory/CANONICAL.md              # only builder
core/LIBRARY.md                   # library only
core/models/FROZEN_LEGACY.md      # frozen v0.x
factory/registry/MODEL_REGISTRY.json
configs/config_v3_18M_pro.json
```

### Version lineage (target)

```text
kv-agri-18m
└── 3.0.0  status=production   (seed from factory checkpoints)
    ├── stage/base  factory/checkpoints/v3_18M_pro/...
    └── stage/sft   factory/checkpoints/v3_18M_pro_sft/...
```

Next version after continuous learning: `3.1.0` candidate — not a new parallel family.

---

## Change log

| Date | Phase | Summary |
|---|---|---|
| 2026-08-01 | **0** | **Restart from Phase 0:** decision lock D1–D10, factory CANONICAL, core LIBRARY, freeze v0.x markers + VERSION_REGISTRY, paths constants, tracking reset |
| 2026-08-01 | **1** | **Re-verified complete:** mini shim, configs, registry production→SFT, app/serve wiring, `.env.example`, `scripts/smoke_phase1.ps1` |
| 2026-08-01 | **2** | **Re-verified complete:** max_attempts/backoff, manifests, register/gate/promote, artifacts, overfit abort, `scripts/smoke_phase2.ps1` |
| 2026-08-01 | **3** | **Continuous learning:** feedback API/store, delta, continuous SFT/LoRA worker, compare gate, RAG refresh, continuous DAG + weekly/daily scripts, `scripts/smoke_phase3.ps1` |
| 2026-08-01 | **4** | **Product alignment:** CORS lock, production secret refuse, remove chemical hardcode, honest vision labels, layout/worker docs, `scripts/smoke_phase4.ps1` |
| 2026-08-01 | **5** | **Cleanup & operate:** gitignore smoke/corpus, remove temp smoke dirs, phase-wise commits, `scripts/smoke_all.ps1`, mini→core in factory/apps |
| 2026-08-01 | **6** | **Deploy readiness:** CI smoke, deploy checklist, Docker MWF env, light Firebase + cost optimizer scripts |
| 2026-08-01 | **7A** | **Wave A complete:** run isolation, stage contracts, `python -m factory` CLI, smoke_phase7 |
| 2026-08-01 | **7B** | **Wave B complete:** WorkerResultV2, BLOCKED stubs, idempotent skip, workers catalog |
| 2026-08-01 | **7C** | **Wave C complete:** delta quality gates, nonregression, promote policy, health model_variant |
| 2026-08-01 | **7D** | **Wave D complete:** unified chat contract, safety footer, farm chat memory, latency meta |
| 2026-08-01 | **7E** | **Wave E complete:** status table/JSON, run-store dashboard, alert webhooks, orchestration smoke |
