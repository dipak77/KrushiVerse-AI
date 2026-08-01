# Phase 7 — Top-class autonomous Worker Factory orchestration

**Status:** Wave A COMPLETE · Wave B–E pending  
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

### Wave B — Worker quality bar · 4–6 days

| ID | Task | Deliverable |
|---|---|---|
| **P7-B01** | Worker interface v2 | Typed `WorkerResult` (ok, message, artifacts, metrics, error_code) |
| **P7-B02** | Harden critical path workers | data, quality, tokenizer, training, continuous_sft, eval, register, gate, promote |
| **P7-B03** | Stub policy | Non-ready workers return `BLOCKED` with reason (never fake COMPLETED) |
| **P7-B04** | Idempotency | Re-running completed stage with same inputs is no-op |
| **P7-B05** | Timeout + heartbeat TTL | Planner marks FAILED if heartbeat stale > N min |

**Exit:** Full `v3_18m_pro` dry-run + continuous dry-run report only real stage outcomes.

### Wave C — Self-learning closed loop (measurable) · 4–6 days

| ID | Task | Deliverable |
|---|---|---|
| **P7-C01** | Feedback → delta quality gates | Min rows, dedup, safety filter on corrections |
| **P7-C02** | Continuous train profile | Fixed small-step profile for 4GB GPU; LoRA optional, full light SFT default-reliable |
| **P7-C03** | Eval gate before register | Gold subset + bulk sample must not regress vs production |
| **P7-C04** | Policy promote | `auto_promote_if: { gold_pass >= X, compare_ok: true }` |
| **P7-C05** | RAG refresh schedule | Daily job independent of weights; metrics file |
| **P7-C06** | Farmer path uses new production | After promote, `/api/health` + mini_bridge resolve new version |

**Exit:** One weekly loop produces `3.1.0` candidate, gate report, optional promote.

### Wave D — Product core (what farmers feel) · 3–5 days

| ID | Task | Deliverable |
|---|---|---|
| **P7-D01** | Single chat entry** | One recommended path: gateway → hardened or farmer API → registry model |
| **P7-D02** | Grounded answer contract | Citations + safety footer always; no invented doses |
| **P7-D03** | Intent → agents → RAG fusion cleanup | Planner agent outputs clean notes into synthesizer |
| **P7-D04** | Farm memory write-back | Useful feedback auto-tagged by farm_id |
| **P7-D05** | Latency budget | p95 target documented; cache where safe (not live prices) |

**Exit:** Chat quality is stable, safe, and version-tagged in every response meta.

### Wave E — Observability & ops UX · 2–3 days

| ID | Task | Deliverable |
|---|---|---|
| **P7-E01** | `factory status` JSON + human table | Run %, stage, loss, ETA, errors |
| **P7-E02** | Dashboard read-only | Streamlit or existing monitor reads run store |
| **P7-E03** | Alert hooks | Optional webhook on FAILED / gate fail |
| **P7-E04** | Smoke: `scripts/smoke_orchestration.ps1` | Dry full continuous + lineage |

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
