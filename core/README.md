# KrushiVerseAI Mini Factory — **v1.0 shipped · v3 18M Pro active**

| Field | Value |
|---|---|
| Current model | **v3 18M Pro Premium** (18.12M params, GQA, FlashAttn2) |
| Previous model | v1 1M Mini (shipped Sprint 17) |
| v3 config | [`configs/config_v3_18M_pro.json`](../configs/config_v3_18M_pro.json) |
| v1 plan | [`docs/plans/v1_mini_sprint_plan.md`](../docs/plans/v1_mini_sprint_plan.md) |
| v2 15M plan (archived) | [`docs/archive/v2_15M_plan/`](../docs/archive/v2_15M_plan/) |
| Model guide (v1) | [`docs/models/v1_1M_mini/MINI_MODEL_v1_GUIDE.md`](../docs/models/v1_1M_mini/MINI_MODEL_v1_GUIDE.md) |
| v3 chat proofs | [`docs/models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md`](../docs/models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md) |
| Version catalog | [`configs/model_versions.json`](../configs/model_versions.json) |
| Runbook | [`mini/release/RUNBOOK.md`](release/RUNBOOK.md) |
| Versioning guide | [`docs/MODEL_AND_DATA_VERSIONING.md`](../docs/MODEL_AND_DATA_VERSIONING.md) |

## Disk cleanup (local)

```bash
python -m mini.orchestrator cleanup              # dry-run
python -m mini.orchestrator cleanup --execute    # free GB from mini/datasets/versions
```

## Artifact catalog & dataset retention

```bash
python -m factory.data_ops.cli catalog                       # inspect model versions + local artifacts
python -m factory.data_ops.cli dataset-retention --keep 2    # preview retention plan
python -m factory.data_ops.cli dataset-retention --keep 2 --apply  # apply (delete oldest)
```

## v3 tokenizer (8k unigram)

```bash
python -m mini.orchestrator token --execute --version v3-8k-pro --vocab-size 8192 --model-type unigram
```

## Product

```bash
GET  /api/mini/status
POST /api/mini/chat
GET  /api/mini/release
POST /api/mini/release?execute=true
POST /api/query          # USE_MINI_LLM=true → Mini synthesizer
```

## Release gate

```bash
python -m mini.orchestrator release --execute
python -m mini.orchestrator run sprint17 --execute
```

Writes (local): `RELEASE_LATEST.json`, `CHECKLIST_SIGNED.json`, `VERSION_MATRIX.json`, `SCALE_ROADMAP.json`, `RUNBOOK.md`.

## Factory CLI (selected)

```bash
python -m mini.orchestrator list-workers
python -m mini.orchestrator infer --execute --query "pink bollworm cotton IPM"
python -m mini.orchestrator eval --execute --version v0.4
python -m mini.orchestrator quant --execute
python -m mini.orchestrator deploy --execute --force
python -m mini.orchestrator release --execute
```

## Sprint 0–17 complete (v1 1M Mini)

- [x] Lake, QA, KG, tokenizer, ~1M pretrain, SFT, eval, quant, deploy  
- [x] Grounded Mini+RAG inference + platform chat + feature flag  
- [x] **v1.0 RC gate + checklist + load smoke + version matrix + scale decision**  

## v3 18M Pro (current)

- [x] Phase 0–7: Foundation audit, health monitor, data quality, truth crawl, tokenizer v3, pretrain 15k, SFT 3-stage, eval & deploy
- [x] Super data quality 8-gate pipeline
- [x] Neural chat with `<think>`/`<answer>` reasoning

**Local-only:** data lake, model weights, eval/infer/release JSON dumps.

## Scale (post-v1.0)

**Decision:** proceed with same family — **10M → 50M → 100M → 300M → 1B**. See `mini/release/scale_roadmap.py`.
