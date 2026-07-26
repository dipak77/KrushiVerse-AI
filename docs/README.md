# 📚 KrushiVerse-AI — Documentation Index

> **Project:** AI Krushi Mitra — Autonomous AI Agriculture Platform
> **Current Model:** v3 18M Pro Premium (MiniLMPro, 18.12M params, GQA)
> **Platform Version:** v10.2 (Agentic GraphRAG + Multi-Agent + Vision + Live Feeds)

---

## 📐 Architecture & System Design

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](../ARCHITECTURE.md) | Full 9-layer production architecture blueprint (root-level) |
| [PROJECT_GRAPH_INDEX.md](reference/PROJECT_GRAPH_INDEX.md) | Structural codebase map with file roles & data flow |
| [PROJECT_GRAPH_INDEX.json](../PROJECT_GRAPH_INDEX.json) | Machine-readable graph index (root-level) |

---

## 🤖 Model Documentation (by version)

### v3 18M Pro (Current — `configs/config_v3_18M_pro.json`)

| Document | Description |
|----------|-------------|
| [DATA_QUALITY_PLAN_v3.md](models/v3_18M_pro/DATA_QUALITY_PLAN_v3.md) | Super Data Quality pipeline: 8-gate validation, gold corpus, enhancer |
| [CHAT_PROOF_RESULTS_v3.md](models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md) | 10 chat verification proofs from SFT gold checkpoint |
| [GEMINI_PROMPT_CHUNK_v3.md](models/v3_18M_pro/GEMINI_PROMPT_CHUNK_v3.md) | Data chunk preparation prompt for v3 18M Pro training |
| [PHASE_PLAN_v3_18M_PRO.md](../PHASE_WISE_SPRINT_PLAN_V3_18M_PRO.md) | Phase-wise sprint plan (Phases 0–7) for v3 factory build |

### v1 1M Mini (Legacy — shipped Sprint 17)

| Document | Description |
|----------|-------------|
| [MINI_MODEL_v1_GUIDE.md](models/v1_1M_mini/MINI_MODEL_v1_GUIDE.md) | Complete model guide: architecture, training, inference, strengths/weaknesses |
| [v1_mini_sprint_plan.md](plans/v1_mini_sprint_plan.md) | 18-sprint implementation plan (6 epics, data lake → deploy) |

---

## 📋 Plans & Sprint Notes

| Document | Description |
|----------|-------------|
| [v1_mini_sprint_plan.md](plans/v1_mini_sprint_plan.md) | v1 Mini LLM: 18-sprint factory implementation plan |
| [sprint-notes/S00–S20](sprint-notes/) | Individual sprint completion notes |

---

## 📦 Archive (Historical Plans)

| Document | Description |
|----------|-------------|
| [archive/v2_15M_plan/](archive/v2_15M_plan/) | v2 15M model planning docs (superseded by v3 18M Pro) |
| — [IMPLEMENTATION_PLAN.md](archive/v2_15M_plan/IMPLEMENTATION_PLAN.md) | v2 15M implementation plan |
| — [KrushiVerseAI_15M_Prod_Plan.md](archive/v2_15M_plan/KrushiVerseAI_15M_Prod_Plan.md) | v2 15M production plan |
| — [KrushiVerseAI_v3_Autonomous_Factory_Plan.md](archive/v2_15M_plan/KrushiVerseAI_v3_Autonomous_Factory_Plan.md) | v3 autonomous factory design |
| — [KrushiVerseAI_v3_Phase2_Plan.md](archive/v2_15M_plan/KrushiVerseAI_v3_Phase2_Autonomous_Factory_Plan.md) | v3 Phase 2 factory plan |
| — [SPRINT_BOARD.md](archive/v2_15M_plan/SPRINT_BOARD.md) | v2 sprint board |
| — [config_v2_15M.json](archive/v2_15M_plan/config_v2_15M.json) | v2 15M config (archived) |

---

## 🏭 Factory & Mini Package READMEs

| Document | Description |
|----------|-------------|
| [factory/README.md](../factory/README.md) | Autonomous training factory orchestration guide |
| [mini/README.md](../mini/README.md) | Mini factory package: CLI, release gate, sprint status |

---

## 🔄 Versioning & Governance

| Document | Description |
|----------|-------------|
| [MODEL_AND_DATA_VERSIONING.md](MODEL_AND_DATA_VERSIONING.md) | Model & dataset versioning policy, catalog CLI, retention guide |
| [configs/model_versions.json](../configs/model_versions.json) | Committed source-of-truth catalog for model configs & artifact roots |

---

## 📁 Config Files (Canonical Location: `configs/`)

| Config | Model | Status |
|--------|-------|--------|
| `configs/config_v3_18M_pro.json` | v3 18M Pro Premium (GQA, FlashAttn2) | **Active** |
| `configs/config_v2_12M_fixed.json` | v2 12M Base (10L, 10H, legacy) | Legacy |
| `configs/super_quality_config.json` | Data quality gate thresholds | Active |
| `configs/model_versions.json` | Model version catalog | Active |
