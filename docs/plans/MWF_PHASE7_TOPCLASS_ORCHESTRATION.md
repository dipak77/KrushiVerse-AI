# Phase 7 — Top-class autonomous Worker Factory orchestration

**Status:** Wave A–E COMPLETE  
**Priority:** Core product quality — not cloud deploy  
**Depends on:** Phases 0–6 foundation (builder lock, registry, continuous learning, cleanup)

---

## 1. Where you are now (honest status)

### Done (solid foundation)

| Area | What you have |
|---|---|
| **Decision lock** | Factory-only builder, one family `kv-agri-18m`, core = library |
| **Registry** | `factory/registry` production → factory SFT |
| **Stage DAG** | `TASK_DAG.template.v3_18M_pro.json` (data→…→deploy→register/gate/promote) |
| **Continuous DAG** | `TASK_DAG.template.continuous.json` (feedback→delta→SFT→compare) |
| **Planner** | GPU mutex, CPU slots, retries + backoff, orphan recovery |
| **Learning loop** | Feedback API, delta builder, continuous SFT, compare, RAG refresh |
| **Safety product** | CORS lock, no chemical hardcode, honest vision labels |
| **Deploy hygiene** | Light Firebase artifact, cost optimizer scripts, CI smoke |

### Not yet top-class (real gaps)

| Gap | Why it hurts autonomy |
|---|---|
| **Planner is poll-loop subprocess, not a durable job engine** | No queue, no event bus, weak multi-host story |
| **Workers are uneven** | Some real (train/register); many still thin adapters / stubs |
| **Single TASK_DAG.json file as state** | Contention, no history, hard multi-run isolation |
| **Continuous SFT ≠ proven quality loop** | LoRA path fragile; light SFT can regress without strong gates |
| **No unified “run” object** | No run_id lineage: data hash → train → eval → promote |
| **Promote is manual-only** | Good for safety; missing **policy engine** (auto if gates pass) |
| **Product RAG and factory lake are loosely coupled** | Self-learning does not always improve farmer answers measurably |
| **Observability is files/heartbeats** | No structured metrics/dashboard of run health as first-class |
| **core.workers vs factory.workers still dual** | Mental load; not one contract |

**Verdict:** Architecture direction is correct. Next work is **orchestration quality**, not more parallel model families or more cloud features.

---

## 2. Target: top-class pipeline (north star)

```text
                    ┌─────────────────────────────┐
                    │  Control API / CLI           │
                    │  factory run | status | stop │
                    └──────────────┬──────────────┘
                                   │
          ┌────────────────────────┼────────────────────────┐
          ▼                        ▼                        ▼
   Run Store                  Scheduler                  Resource Mgr
   (runs/, events)            (DAG ready queue)          (GPU/CPU locks)
          │                        │                        │
          └────────────────────────┼────────────────────────┘
                                   ▼
                         Worker Runtime
              data | quality | token | train | sft
              eval | safety | register | gate | promote
              feedback | delta | continuous_sft | rag
                                   │
                                   ▼
                         Artifact + Registry
              artifacts/models/kv-agri-18m/<ver>/
              MODEL_REGISTRY.json (candidate→canary→production)
```

### Design principles

1. **One orchestrator** (`factory`) — never re-open `core.orchestrator` for training.  
2. **One model family** — version bumps only (`3.0 → 3.1 → 3.2`).  
3. **Every run is immutable** — `run_id`, config hash, data hash, checkpoint hashes.  
4. **Gates before promote** — no silent production overwrite.  
5. **Knowledge plane ≠ weight plane** — daily RAG; weekly light SFT; rare full pretrain.  
6. **Fail closed** — missing config/tokenizer/checkpoint aborts the stage.  
7. **Observable** — one `factory status --run <id>` shows full pipeline truth.

---

## 3. Phase 7 workstreams (ordered)

### Wave A — Run engine (orchestration core) · COMPLETE

| ID | Task | Status | Deliverable |
|---|---|---|---|
| **P7-A01** | Introduce `Run` model | ✅ | `factory/run_store.py` → `runs/<id>/run.json` + events.jsonl |
| **P7-A02** | Isolate DAG state per run | ✅ | Template copied into run dir; global DAG not required |
| **P7-A03** | Planner becomes run-aware | ✅ | `--new-run`, `--run-id`, shared `--gpu-dir` |
| **P7-A04** | Stage result contract | ✅ | `stages/<task_id>.json` via base worker |
| **P7-A05** | Unified CLI | ✅ | `python -m factory run\|status\|logs\|cancel\|list-runs\|registry` |

**Exit:** Two dry-runs without clobbering — verified (`scripts/smoke_phase7.ps1`).

```powershell
python -m factory run --template continuous --dry-run
python -m factory status --latest
python -m factory run --template continuous --dry-run --execute --auto
python -m factory logs --tail 20
.\scripts\smoke_phase7.ps1
```

### Wave B — Worker quality bar · COMPLETE

| ID | Task | Status | Deliverable |
|---|---|---|---|
| **P7-B01** | Worker interface v2 | ✅ | `factory/workers/contracts.py` `WorkerResultV2` |
| **P7-B02** | Harden critical path workers | ✅ | Catalog marks READY vs PARTIAL; adapters honest fail/block |
| **P7-B03** | Stub policy | ✅ | STUB → `BLOCKED` (never fake COMPLETED on execute) |
| **P7-B04** | Idempotency | ✅ | Re-run COMPLETED → SKIPPED no-op unless `force` |
| **P7-B05** | Timeout + heartbeat TTL | ✅ | Planner stale heartbeat FAIL (Wave A) + Wave B apply |

```powershell
python -m factory workers
.\scripts\smoke_phase7.ps1
```

### Wave C — Self-learning closed loop (measurable) · COMPLETE

| ID | Task | Status | Deliverable |
|---|---|---|---|
| **P7-C01** | Feedback → delta quality gates | ✅ | `quality_gate_row`, rejected metrics, min_rows enforce |
| **P7-C02** | Continuous train profile | ✅ | continuous DAG: light SFT default (`prefer_lora: false`) |
| **P7-C03** | Non-regression before promote | ✅ | `nonregression.py` + compare worker |
| **P7-C04** | Policy promote | ✅ | `policy.evaluate_promote_policy` + promote worker |
| **P7-C05** | RAG refresh schedule | ✅ | already in continuous DAG |
| **P7-C06** | Farmer path shows production variant | ✅ | `/api/health` `model_variant` from registry |

```powershell
python -c "from factory.learning.policy import evaluate_promote_policy; print(evaluate_promote_policy('3.0.0', force=True))"
.\scripts\smoke_phase7.ps1
```

### Wave D — Product core (what farmers feel) · COMPLETE

| ID | Task | Status | Deliverable |
|---|---|---|---|
| **P7-D01** | Canonical chat entry | ✅ | `/api/query` + `/api/chat`; mini chat wrapped in same contract |
| **P7-D02** | Grounded answer contract | ✅ | `response_contract.py` — safety footer + citations + model_variant |
| **P7-D03** | Planner → contract fusion | ✅ | planner returns full contract payload |
| **P7-D04** | Farm memory write-back | ✅ | `log_chat_turn` / `recent_chat_turns` |
| **P7-D05** | Latency meta | ✅ | `latency_ms` + `latency_budget_ms.target_p95=2500` |

```powershell
# Contract shape on every chat response:
# ok, answer, model_variant, citations, safety, latency_ms, chat_path
```

### Wave E — Observability & ops UX · COMPLETE

| ID | Task | Status | Deliverable |
|---|---|---|---|
| **P7-E01** | `factory status` JSON + human table | ✅ | `factory/observability.py` + CLI `--format table\|json` |
| **P7-E02** | Dashboard read-only | ✅ | `factory/dashboard.py` reads run store |
| **P7-E03** | Alert hooks | ✅ | `factory/alerts.py` webhook on FAILED / gate fail |
| **P7-E04** | Smoke orchestration | ✅ | `scripts/smoke_orchestration.ps1` + phase7 Wave E block |

```powershell
python -m factory status --latest
python -m factory status --latest --format json
python -m factory lineage
python -m factory alert-test
streamlit run factory/dashboard.py
.\scripts\smoke_orchestration.ps1
.\scripts\smoke_phase7.ps1
```

**Alerts env:** `MWF_ALERT_WEBHOOK_URL`, `MWF_ALERTS_ENABLED=1`, `MWF_ALERT_DRY_RUN=1` (smoke)

---

## 4. What is NOT next (park)

| Item | Why park |
|---|---|
| Bigger model (50M/100M) | Data + orchestration first |
| Second model family | Breaks single-line learning |
| Live Cloud Run / cost dry-run | You deferred; tooling ready when needed |
| Neural CV | Product honesty already; separate track |
| Full LangGraph rewrite of farmer agents | Only after factory run engine is solid |

---

## 5. Suggested calendar (3 weeks)

| Week | Focus | Outcome |
|---|---|---|
| **W1** | Wave A + B start | Run-isolated planner + result contracts |
| **W2** | Wave B finish + C | Real continuous loop with eval gate |
| **W3** | Wave D + E | Clean farmer path + status UX |

---

## 6. Success metrics (top-class bar)

| Metric | Target |
|---|---|
| Unattended continuous dry-run | 100% stages finish with honest status |
| Weekly continuous GPU run | Completes or fails with clear error_code |
| Production promote | Only after compare + gold non-regression |
| Registry always points to real weights | `resolve --stage sft` → ok |
| Farmer response `model_variant` | Always `kv-agri-18m@x.y.z` |
| Zero dual “latest” stories | One production pointer only |

---

## 7. Immediate start order (when you say “start phase 7”)

1. **P7-A01–A03** — Run store + run-scoped DAG + planner flag  
2. **P7-A04–A05** — Stage results + unified CLI  
3. **P7-B01–B03** — WorkerResult v2 + BLOCKED stubs  
4. **P7-C03–C04** — Eval/compare gate policy before any auto-promote  
5. **P7-E01** — `factory status`  

Do **not** start with more model architecture changes.

---

## 8. One-command vision (end state)

```powershell
# Full model rebuild (rare)
python -m factory run --template v3_18m_pro --execute

# Weekly self-learning (common)
python -m factory run --template continuous --execute --auto-promote-if-pass

# Always
python -m factory status
python -m factory.registry status
```

---

## Related docs

| Doc | Role |
|---|---|
| `MWF_DECISION_LOCK.md` | Non-negotiable architecture rules |
| `MWF_PHASE_TRACKING.md` | Phase checklist history |
| `MWF_PHASE6_DEPLOY_PLAN.md` | Cloud (secondary) |
| `MWF_CLOUD_COST_OPTIMIZER.md` | Bill hygiene (when you dry-run later) |
| `factory/CANONICAL.md` | Builder entrypoints |
