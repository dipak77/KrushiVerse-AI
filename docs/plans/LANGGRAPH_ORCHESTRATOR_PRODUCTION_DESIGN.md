# LangGraph Multi-Agent Orchestrator: Honest Audit and Next-Level Production Design

| Field | Value |
|---|---|
| **Title** | KrushiVerse-AI LangGraph Orchestrator — Audit + Production Redesign |
| **Author** | KrushiVerse-AI architecture |
| **Date** | 2026-09-08 |
| **Status** | Draft (revised after design review) |
| **Repo** | `C:\Users\haran\source\repos\KrushiVerse-AI` |
| **Branch** | `feature/refactor-KrushiVerse-AI` |
| **Primary package** | `core/agents/langgraph_orchestrator/` |
| **Audience** | Senior engineers who own farmer chat, DECG, and safety |
| **Installed LangGraph** | `langgraph==1.2.11` (plan pin: `>=1.2,<1.3`) |

---

## Overview

**Verdict: this is not 100% production-grade, and it is not a real LangGraph multi-agent flow.** It is a **real compiled `StateGraph` skeleton** that `ainvoke`s twelve Python nodes, then wraps the **same keyword planner and `BaseAgriAgent.execute(query, context) -> dict` specialists** that already live in `products/farmer/agents/planner.py`. Several adjacent engines are genuine (DECG retrieval, CIBRC `AgronomicSafetyFirewall`, Open-Meteo `weather_feed`, vernacular trie, template/local synthesizer). The **orchestration claims** — cyclic multi-hop ReAct, `TreatmentAction` mutation, durable multi-turn HITL, OpenTelemetry, production readiness — are **theatrical**.

The compiled graph is a **mostly linear pipeline** with one conditional detour (`node_constraint_loop`) that concatenates advisory strings and **always** edges to the safety firewall. `hop_count` increments at most once. `TreatmentAction` is a TypedDict that is never written. Default checkpointer is process-local `MemorySaver`. `USE_LANGGRAPH` defaults to **false**.

**This graph is not production chat.** Production chat is Firebase Hosting → Cloud Run `krushi-api-node` (`products/chat` + `core/inference/product_router.py`). `products/farmer` is **parked / never deploy** (`products/farmer/STATUS.md`, `ops/DEPLOY_ALLOWLIST.md`). `scripts/release_chat_prod.ps1` sets `FARMER_PROXY_ENABLED=false`. Flipping `USE_LANGGRAPH` **does not change what farmers see**. This plan is a **library + tests** rollout inside the parked farmer FastAPI. Un-parking farmer and wiring the Node gateway (`session_id`, resume, farm_id, timeouts, `FARMER_PROXY_ENABLED`) is a **later explicit PR**, not implied by the library work.

**Proposed solution (sequenced):**

1. **First:** keep the compiled **linear** graph and fix P0 honesty on it (weather timeout vs Open-Meteo 6.0s, FARM_101/Cotton/Pune/NPK bleed, safety-violation merge). No `Send()`, no `interrupt()`, no `initial_state` reset change.
2. **Then:** implement LangGraph core concepts in code — typed state with reducers, MemorySaver + optional sqlite lifespan, `interrupt()` HITL with a tagged-union runner, `PlannerDecision` (deterministic; not `decompose_query` as a dispatch table), schema-validated tools via `Send()`, a bounded arbiter cycle that mutates **only** `actions[]` emitted by tools, fail-closed safety, structured grounding.
3. Do not wrap `agent.execute()` again. Do not claim Redis/Whisper/TTS/Neo4j/Postgres/OTel/Cloud SQL in this plan. Keep `USE_LANGGRAPH` default-off. Shadow on parked FastAPI is `asyncio.create_task` (never await on the response path).

---

## Background & Motivation

### Why this change is needed

Farmer advisory is cross-constraint: a copper spray is wrong in rain; DAP is wrong on pH 8.4 soil; streptocycline is wrong on mosaic virus; a banned chemical is never a valid answer. A linear keyword router cannot negotiate those constraints, cannot pause for a missing crop, and cannot prove what it did. `ARCHITECTURE.md` Layer 5 already specified the right shape: typed state, tool schemas, authorization, hop budgets, human escalation, no silent invention. The current package was added to close the GROK finding that LangGraph was **ABSENT** (`GROK_REVIEW_IMPROVEMENT_PLAN.md` §1 still says that). Code now exists. The finding must be upgraded from “absent” to **“present, but a theatrical wrapper of the old planner, and not on the production chat path.”**

P0 agronomic bugs on the linear graph (wash-off spray after a 1.2s weather timeout; Cotton/Pune NPK for unknown farms; safety list overwrite) are **live in any flag-on eval** and do not need `Send()` or a checkpointer to fix. That is why this plan lands linear honesty first (Alternative 5) before the LangGraph-core rewrite.

### Current state (what actually runs)

Three commits built the package:

| SHA | Message | Reality |
|---|---|---|
| `44c8a408` | “stateful cyclic LangGraph orchestrator” | Linear `StateGraph` + keyword nodes |
| `51064dfe` | “prod-grace defenses, timeouts, 10-point edge case validation” | 1.2s agent timeout vs 6.0s weather HTTP; tests of isolated helpers |
| `8629e6fe` | “harden … for production readiness” | `TreatmentAction` TypedDict, `RequestOptions`, `MemorySaver` default, docs marked Production-Ready |

**What is real today:**

1. `build_agri_graph()` in `core/agents/langgraph_orchestrator/graph.py` compiles a `StateGraph(AgriState)` with 12 nodes and `ainvoke`.
2. `node_sanitize` calls `QueryPlannerAndGuardrails.sanitize_input` (regex P0 injection).
3. `node_vernacular_entity` calls `VernacularAgriTrie.extract_entities`.
4. `node_decg_retrieval` `await`s `DualEngineContextGateway.route_and_retrieve` with a 2.5s cap.
5. `node_agent_dispatch` actually instantiates the nine farmer agents and `asyncio.gather`s `agent.execute` in threads.
6. `WeatherAgent.execute` → `weather_feed.get_weather` → Open-Meteo `httpx.get(..., timeout=6.0)` for five hardcoded cities (`pune`, `solapur`, `latur`, `nashik`, `akola`).
7. `AgronomicConflictArbiter.evaluate_and_enforce` **does** mutate a nonempty disease dict (`spray_status`, strip antibiotics, PHI block). It never writes `state["actions"]`. Empty `{}` disease is falsy and mutations are discarded (B22).
8. `node_safety_firewall` / `node_output_guard` call `AgronomicSafetyFirewall.validate_text` (CIBRC banned set + dosage caps).
9. `node_synthesizer` calls `response_synthesizer.synthesize`.
10. `node_telemetry_audit` appends a JSONL line to `data/observability/agent_traces.jsonl`.

**What is fake / theatrical today:**

1. **Not cyclic.** `workflow.add_edge("node_constraint_loop", "node_safety_firewall")` (`graph.py:133`). No edge back to arbiter or agents. Debugger/docs mermaid matches this linear detour, while comments and commit messages say “cyclic.”
2. **`TreatmentAction` is dead.** Defined on `AgriState.actions`; `run_agri_graph` seeds `actions: []`; arbiter never appends one. `test_actionable_conflict_arbiter_action_mutation` mutates a local TypedDict and never calls the arbiter.
3. **No HITL interrupt.** `node_clarify` writes `final_answer` and routes to telemetry → `END`. No `interrupt()`, no `Command(resume=...)`.
4. **Checkpointer is process RAM.** `get_agri_graph_app()` → `CheckpointerFactory.create_memory_saver()`. `AsyncSqliteSaver.from_conn_string` is an `@asynccontextmanager`; the factory **returns the un-entered context manager object** (typically does not except). Tests `assert sqlite_saver is not None` pass on a useless `_AsyncGeneratorContextManager`. Sync `SqliteSaver.from_conn_string` is also a context manager; `graph.py` imports it unused.
5. **Intent is the old if-ladder.** `nodes.py:227–242`. Unknown query → `["crop", "weather"]`. `decompose_query` results are stored in `subtasks` and **never used for dispatch**.
6. **Docs lie about reducers.** `LANGGRAPH_AGENTIC_ORCHESTRATION.md` shows `Annotated[..., merge_dicts/merge_lists]`. Those symbols **do not exist** in the package. `state.py` has plain `TypedDict` fields.
7. **Observability is not OTel.** `graph_tracer.py` docstring says “OpenInference / OpenTelemetry compatible format”; the body is `json.dumps` append, including **raw query text**. `requirements.txt` has **no** `opentelemetry-sdk`.
8. **Production chat does not use it.** Farmer FastAPI is parked. `/api/query` never passes `use_langgraph`. `core/inference/product_router.py` is the live Node-backed router and never mentions LangGraph. `USE_LANGGRAPH=true` only affects parked `PlannerAgent` when tests or a local dashboard call it.

### Pain points for farmers and operators

- Live weather in the graph path **systematically times out** (1.2s wrapper vs 6.0s HTTP), so rain-vs-spray arbitration often sees `{"status": "unavailable"}` and **approves a wash-off spray**.
- Unknown farm / empty `farm_profile` (`{}` is falsy) bleeds **FARM_101 Pomegranate / Pune / invented NPK 180-22-280**, then `FertilizerAgent` emits bag counts for the wrong crop (`products/farmer/predictive/fertilizer_planner.py:8–21`).
- Clarification is a one-shot string; the next HTTP request reconstructs nothing durable.
- Safety P0 violations can be **overwritten** by the pre-synthesis firewall (`node_safety_firewall` returns a fresh `safety_violations` list).
- `grounded=True` is `bool(citations and len(citations) > 0 and len(answer) > 0)` (`nodes.py:706`) — citation objects exist, not “the answer used those citations.”
- Eval tests go green while the graph remains a slogan.
- Even a perfect library flag-on does not reach production farmers until an explicit un-park + gateway PR.

### Evidence-backed bug list (verified)

Severity: **P0** = agronomic/safety wrong-answer; **P1** = flow is fake or will fail when the library is used; **P2** = correctness/ops; **P3** = hygiene.

| ID | Sev | Finding | Evidence |
|---|---|---|---|
| B1 | P1 | Constraint loop is not a cycle. `hop_count` increments at most once. `max_hops=3` and `recursion_limit=15` do not replan. | `graph.py:67–75, 124–133`; `nodes.py:516–549`; `test_conflict_loop_is_bounded` only calls `route_after_conflict` + isolated `node_constraint_loop`. |
| B2 | P1 | `TreatmentAction` never enters state. Arbiter mutates nested disease strings on a **nonempty** dict, not `state["actions"]`. | `state.py:25–34`; `arbitration.py:108–226` (no `actions.append`); `run_agri_graph` seeds `actions: []`; `test_langgraph_production_readiness.py:294–309`. |
| B3 | P1 | Multi-turn clarification is not durable HITL. Graph ENDs. Default checkpointer is `MemorySaver`. Global `_compiled_app` dies on process restart. | `graph.py:120, 147–155, 174–177`; no `interrupt` import anywhere under `core/agents`. **Correction:** `initial_state` does **not** seed `pending_clarification: None`; it seeds `clarification_prompt: None` and **omits** `pending_clarification`. A same-process MemorySaver *might* accidentally keep the key. That is not a resume protocol. Tests call nodes in isolation. |
| B4 | P1 | Intent classifier is a keyword if-ladder; unknown → `["crop", "weather"]`. Same class of router as `planner.py:106–148`. | `nodes.py:227–242`. `registry.planner_guard.decompose_query` is called and then ignored for dispatch. |
| B5 | P0 | Agent timeout 1.2s vs Open-Meteo `httpx` timeout 6.0s. Live weather in the graph path false-timeouts; rain-vs-spray becomes a no-op. Thread is not cancelled; the HTTP call can outlive the node. | `nodes.py:411–416`; `products/farmer/live_feeds/weather_feed.py:25–38`. DECG node cap is 2.5s (`nodes.py:329`). Whole-graph timeout is 120s (`graph.py:165`) — three incoherent budgets. **Fix on the linear graph first (PR 1).** |
| B6 | P0 | Demo-farm agronomic hallucination. Missing crop → `"Cotton"` (or FARM_101 `"Pomegranate"` if `farm_profile` is falsy). Missing district → `"Pune"`. Missing soil → pH 7.2 / N 180 / P 22 / K 280. Unknown `farm_id` in planner LangGraph branch still loads FARM_101. Empty `{}` farm_profile is falsy and re-loads the demo farm. | `nodes.py:380–405`; `planner.py:292`; `farm_memory.py:10–27`; `products/farmer/predictive/fertilizer_planner.py:8–21`. **Fix on the linear graph first (PR 1).** |
| B7 | P1 | `enable_web` extracted and ignored in DECG node. `route_and_retrieve` has no `enable_web` parameter. | `nodes.py:317–340`; `gateway.py:57–62`. |
| B8 | P1 | `plan_and_execute(..., use_langgraph=True)` drops `image_filename`, `enable_web`, `use_local_llm`. | `planner.py:44–49` vs `aplan_and_execute_langgraph` (`planner.py:280–310`). `/api/query` `QueryRequest` has no `image_filename` (`main.py:107–112`). Parked surface. |
| B9 | P3 | `Tuple` used in `_safe_run` return annotation, not imported. Harmless under `from __future__ import annotations` unless introspected. | `nodes.py:14–20, 411`. |
| B10 | P0 | `node_safety_firewall` **overwrites** `safety_violations` instead of merging P0 sanitize hits. Pre-gate **replaces**; post-gate copies then appends (`nodes.py:719–726`). | `nodes.py:135–137` writes P0 list; `nodes.py:629–631` returns a new list. **PR 1 fix (no reducers yet):** pre-gate returns `list(state.get("safety_violations") or []) + new_violations` (same pattern as today’s `node_output_guard`). **PR 3+:** delta-only once `add_list` exists. Do **not** return only `new_violations` in PR 1 — that re-deletes P0. |
| B11 | P1 | Grounding is `bool(citations and len(citations) > 0 and len(answer) > 0)` (`nodes.py:706`). Refusals correctly force `grounded=False`; success path does not. `build_chat_response` default is `bool(cites) or bool(active_agents)` (`response_contract.py:212–213`). | See files cited. |
| B12 | P1 | Identity binding is dead as an ACL. `thread_id = t={tenant}::f={farmer}::s={session}`. A different `farmer_id` addresses a **different** checkpoint, so `verify_session_identity` almost never sees a mismatch. `get_state` is **sync** inside the async runner; failures are `logger.debug` swallowed. | `checkpointer.py:29–34, 48–73`; `graph.py:187–200`. Composite thread_id is a cache key, not AuthZ. Farmer `/api/query` has **no** farmer auth. |
| B13 | P1 | `AsyncSqliteSaver.from_conn_string` is an async context manager (`venv/.../langgraph/checkpoint/sqlite/aio.py:131–145`). Factory (`checkpointer.py:84–93`) **calls it and returns the context-manager object**. That call typically **does not except**; it does **not** fall back to MemorySaver. Tests assert `is not None` on `_AsyncGeneratorContextManager`. Compiling a graph with that object is invalid. Default live path uses MemorySaver, so process-RAM claim still holds. | `checkpointer.py:84–93`; `test_langgraph_production_readiness.py:405–412`. |
| B14 | P1 | No `Annotated` reducers. Trace lists are manually copied. Each `ainvoke` passes a nearly-full fresh `initial_state`. **Do not change that reset until the resume protocol exists.** | `state.py`; `graph.py:206–233`. |
| B15 | P1 | No `ToolNode`, `@tool`, Pydantic I/O, or `Send()`. Specialists are `BaseAgriAgent.execute`. | `products/farmer/agents/base.py`; grep of `core/agents` for `interrupt(`, `Command(`, `Send(`, `@tool`, `ToolNode` = **zero hits**. |
| B16 | P1 | Default flag off. Parked farmer FastAPI remains old planner unless tests pass `use_langgraph=True`. Old planner on unknown intent **fires all eight agents** (`planner.py:138–148`). Production chat is Node `product_router`, unaffected. | `config.py:63`; `main.py:217–228`; `products/farmer/STATUS.md`. |
| B17 | P0 | Finance / government / vision / soil-OCR / fertilizer / DECG-live are not live truth in this path. | Finance invents ₹35k/₹22k/₹18k and ₹8000/q (`finance_agent.py:14–21`). Government returns the **entire** scheme list (`government_agent.py:11–16`). Vision without `image_bytes` is a keyword KB lookup. Soil agent OCRs a **preformatted default string** (`soil_agent.py:12–13`). Fertilizer uses hardcoded NPK recipes (`products/farmer/predictive/fertilizer_planner.py:8–14`). **DECG Engine Gamma is theatrical:** `live_adapter.py:132–134` `await asyncio.sleep(0.015)` then serves seeded “IMD Live” / Latur soybean / Akola cotton snapshots with `is_live=True` for 30 minutes. |
| B18 | P2 | Observability is JSONL, not traces/metrics/alerts. Raw `query` is persisted. No per-node span. No OTel SDK in `requirements.txt`. | `graph_tracer.py:23–55`; `ARCHITECTURE.md:140` claims OTel/LangSmith. |
| B19 | P2 | Error fallback swallows `TimeoutError` (and everything else except identity mismatch) into a generic localized string, `execution_status: "ERROR"`, `latency_ms: 0.0`. On 1.2.11 a pause does **not** raise `GraphInterrupt` to `ainvoke`; a naive `except GraphInterrupt` would never fire, and the pause would look like `COMPLETED` unless the runner inspects `__interrupt__` / `get_state`. | `graph.py:243–267`; `langgraph/pregel/_loop.py` suppresses top-level `GraphInterrupt`. |
| B20 | P2 | Debugger mermaid is a hardcoded string, not `app.get_graph().draw_mermaid()`. It **omits** `node_output_guard` (code has 12 nodes; docs table has 11). Docs import `merge_dicts` / `merge_lists` that do not exist. Status banner: “Active / Production-Ready.” | `debugger.py:22–66`; `LANGGRAPH_AGENTIC_ORCHESTRATION.md:4, 69–85, 115–141`. |
| B21 | P0 | `node_agent_dispatch` drops everything except one dict key per agent. Disease `outbreak_risk_analysis` (which **recommends Streptocycline** for pomegranate blight in `pest_outbreak_model.py:46`) is discarded because `_safe_run(..., "diagnosis", "disease")` keeps only `res["diagnosis"]`. | `nodes.py:411–457`; `disease_agent.py:54–60`; `pest_outbreak_model.py:31–47`. |
| B22 | P2 | Arbiter shallow-copy bug: `modified_outputs.get("disease") or {}`. An empty `{}` is falsy, so mutations land on a **new** dict and are thrown away. Nonempty disease dicts **are** mutated in place on the shallow copy. | `arbitration.py:62–67, 108–116`. |
| B23 | P2 | PHI “harvest proximity” is a keyword scan of the **query** (`तोडणी`/`harvest`/`विक्री`), not farm `growth_stage`. Alkaline-pH rule uses `farm_profile.soil_profile.pH` default **7.0**. | `arbitration.py:121–122, 148–149`. **v1 debt:** PHI stays keyword-based; soil/PHI rules must not fire without asserted fields. |
| B24 | P3 | `graph.py` unused imports: `SqliteSaver`, `sqlite3`. `CHECKPOINT_DB_PATH` is created on import even when MemorySaver is used. | `graph.py:12, 19, 45–47`. |
| B25 | P2 | `use_local_llm` *is* forwarded into the synthesizer **if** options survive (`nodes.py:687`). The LangGraph **entry** from `plan_and_execute` drops it (B8). | `generator.py:63–71`; `nodes.py:680–688`. |
| B26 | P1 | Tests assert the claim, not the compiled graph. | `tests/agents/test_langgraph_orchestrator.py`; `test_langgraph_production_readiness.py`. |

### What GROK_REVIEW got wrong vs right

- **Wrong (stale):** “LangGraph … ABSENT.” Package exists as of `44c8a408`.
- **Right:** weather used to be fake; farmer `weather_feed.py` is now Open-Meteo. Finance/government/farm memory are still stubs. `ARCHITECTURE.md` still over-claims Whisper/TTS/Redis/OTel/six hops. Farmer product is parked.
- **New:** DECG `LiveFeedEngine` is still a seeded cache with a 15 ms sleep, labeled “IMD Live.”
- **Partially fixed elsewhere:** `standalone_generator.py:1073–1076` now flips `neural_used=False` on card/template override. The LangGraph synthesizer path has **no** `neural_used` field at all.

---

## Goals & Non-Goals

### Goals

1. Make the **library graph** an honest LangGraph state machine whose compiled edges match a debugger mermaid generated from the compiled graph — first as an honest linear graph, then with interrupt + `Send` + bounded replan.
2. Use LangGraph 1.2.x core concepts **in code**, not in comments: reducers, MemorySaver (sqlite optional local), `interrupt()` HITL, `Send()` map-reduce, bounded cycle, structured tool I/O. Pin `langgraph>=1.2,<1.3`.
3. Fail **closed** on safety (merge P0 + treatment + post-synthesis; refusals never `grounded=True`). **PR 1** merges in the node (`list(state["safety_violations"] or []) + new`). **PR 3+** switches to delta-only once `add_list` exists.
4. Fail **loud** on missing evidence (unknown farm, unknown crop, live API down, city not in allowlist).
5. Give `RequestOptions` causal effect: `enable_web` (DECG web RAG), `enable_live_feeds` (Open-Meteo + opendata), `use_local_llm`, in-memory `image_bytes` (never checkpointed), `deadline_monotonic`.
6. Two-tier latency: **fast path** vs **full advisory path**, with budgets that fit live I/O. Advisory runs DECG ∥ weather when weather is selected.
7. Tests that compile the graph, fake tools, resume interrupts, and fail if Cotton/Pune NPK appears for an unknown farm.
8. Ship **flag-off library + tests** on parked farmer FastAPI. Shadow = `create_task`, never await. Production chat unchanged until an explicit un-park PR.

### Non-goals

- Replacing `core/orchestrator` / `factory` training DAG.
- Whisper STT, TTS, Redis semantic cache, Neo4j, Qdrant-as-a-new-claim, LangSmith SaaS.
- **Postgres / Cloud SQL / `langgraph-checkpoint-postgres`.** Not in this plan.
- **OpenTelemetry SDK** unless a later PR adds `opentelemetry-sdk` to `requirements.txt`. Structured logs + existing factory metrics only.
- Rewriting DECG OKF/BM25, CIBRC policy, vernacular trie, `weather_feed` (no geocode), or `build_chat_response`.
- Wiring DECG Engine Gamma to `weather_feed` (duplicate HTTP). Minimum quarantine only (`fixture`, `is_live=False`).
- Making FinanceAgent invent “better” numbers; it stays `unavailable`.
- Sub-1.2s p95 for live weather + RAG + N specialists.
- Un-parking `products/farmer` or setting `FARMER_PROXY_ENABLED=true`.
- A new AuthZ stack (Firebase verify, signed farmer tokens) in the graph PRs.
- Blob store for images.
- Boiling the ocean into AutoGen / multi-framework.

---

## Key Decisions

1. **Library graph behind a flag on parked farmer FastAPI; production chat is Node/`product_router` until an explicit un-park PR.** Rationale: `products/farmer/STATUS.md` and `ops/DEPLOY_ALLOWLIST.md` forbid deploying farmer. `FARMER_PROXY_ENABLED=false` in `scripts/release_chat_prod.ps1`. Flipping `USE_LANGGRAPH` does not change farmer-facing prod. Two routers on the **library** path still must not diverge on safety once the flag is used in tests/eval.

2. **Split durable vs ephemeral with real reducers, including `overwrite` on scalars.** Rationale: comments-only partition loses or leaks state. List fields use a reset-capable add reducer (plain `operator.add` cannot clear on turn reset). Durable keys are omitted from `node_turn_reset`. **PR 1 (P0 linear) does not change `initial_state` reset**; that waits for the resume protocol.

3. **MemorySaver default. Sqlite only via held `async with AsyncSqliteSaver.from_conn_string(...)` on FastAPI lifespan for local durable. Postgres is out of this plan.** Rationale: no Cloud SQL / `DATABASE_URL` / postgres extra in repo. Cloud Run disks are ephemeral. Factory today returns an un-entered context manager (B13) — never compile with the raw CM. Do not add `langgraph-checkpoint-postgres`.

4. **`thread_id` is a cache key, not an ACL. `GraphPrincipal` is a dataclass filled by the caller.** Rationale: farmer FastAPI has no farmer auth. Encoding farmer_id in the key makes `verify_session_identity` dead. Real AuthZ is a chat-gateway concern, not a graph PR. FastAPI stub: gateway header if present, else `farm_id` as a *hint* with `known=False` profile.

5. **Clarification uses `interrupt()` inside `node_clarify`, not END, and not a compiled edge to planner.** Runner outcomes are a tagged union: `COMPLETED | INTERRUPTED | ERROR | DEGRADED`. **On langgraph 1.2.11, `ainvoke` does not raise `GraphInterrupt` to the client** — Pregel `__exit__` suppresses a top-level `GraphInterrupt` (`pregel/_loop.py`) and returns channel values. Primary detection: inspect the invoke result and `app.get_state(config)` for `__interrupt__` / task `interrupts` / nonempty `next`. Do **not** write `except GraphInterrupt` around `ainvoke` as the way INTERRUPTED fires (that path never runs on 1.2.11). Nested-graph `except GraphInterrupt` is a safety net only. Never swallow a pause into the generic ERROR fallback (`graph.py:243–267`). HTTP/library `Command(resume=farmer_reply)` is still the **resume** API at the runner; LangGraph **re-executes `node_clarify` from the top**, where `interrupt()` returns the reply. Static compiled edge: `node_clarify → node_planner`. There is no mermaid edge “Command resume → Plan.” Session: if the checkpointer snapshot has a pending interrupt, treat body `query` as resume unless `new_turn=true`. Lands in tests with MemorySaver before any FastAPI AuthZ/sqlite.

6. **Planner policy: unknown → retrieve-only or clarify; never default `["crop","weather"]`; never fire eight agents. Mechanism: a new `PlannerDecision` function, not `decompose_query` as the specialist dispatch table.** `decompose_query` emits `RouteType` `{CANONICAL, VOLATILE, EXPLORATORY, HYBRID}` and tags like `live_feed` / `canonical_sop` — it does **not** emit tool names. Tool selection is a **deterministic** entity/keyword/dosage function that *may call* trie + `decompose_query` for retrieval routing. This is still a keyword/entity router; it is honest about that. Optional schema LLM assist is off by default.

7. **Specialists are tools with Pydantic I/O, invoked via `Send()` from `route_after_planner`.** That single router returns `"node_clarify"` **or** `list[Send]`. Retrieve-only still `Send`s a `DecgInput` packet (never full `AgriState`). Tools run when `selected_tools` is nonempty. Each returns `status: ok | unavailable | refused` and never invents numbers. Weather tool owns the HTTP timeout; graph budget ≥ 6.0s. `agent_outputs: Annotated[dict, merge_agent_outputs]`. `actions: Annotated[list, merge_actions]`. Workers return **deltas only**. Join is a real node. Constraint re-dispatch uses `Command(goto=[Send(...)])` or `route_after_solver` — nodes do not return `Send` as a state dict.

8. **Constraint cycle is real and fail-closed. Two counters: `replan_count` max 2; LangGraph `recursion_limit=25`.** Advisory path: ≤3 specialist tools. **There is no “6 total hops” budget.** Tests assert `replan_count` and the compiled back-edge. Arbiter **only** mutates `actions[]` that tools emitted as `PROPOSED`. No prose parse in v1. Exhausted replan budget → `DEGRADED`, not silent `APPROVED`. **`actions` uses `merge_actions` (upsert by `action_id`), not `add_list`.** `add_list` would append a second PROPOSED+POSTPONED pair. Arbiter returns **only the changed rows**. Status: POSTPONED/SUPPRESSED/APPROVED win over PROPOSED; later high-status wins among terminals; **never regress to PROPOSED** after `dict.update`.

9. **Two hard safety gates, merge never overwrite.** **PR 1 (plain TypedDict, last-write-wins):** pre-gate and post-gate **copy-then-append in the node**: `safety_violations = list(state.get("safety_violations") or []) + new_violations`. Returning only `new_violations` before reducers exist **deletes P0** (B10 again). **PR 3+ (`add_list`):** nodes return **only new** violations (delta); the reducer concatenates. Refusals: `grounded=False`, `execution_status=REFUSAL`. No soil-pH or PHI rule without asserted fields (`known=True` SHC pH; `growth_stage` or explicit harvest). **PHI query-keyword scan (`तोडणी`/`harvest`) is accepted v1 debt** and must be labeled as such in traces; it must not fire on `known=False` profiles as if a date were known.

10. **No demo-farm bleed. Location = allowlisted weather city or interrupt/`unavailable`. No geocode in this plan.** Unknown farm → `{farm_id, known: False}` (truthy). Dosage/PHI/spray requires explicit crop (query, profile, or interrupt). Never silently Pune/Cotton. Soil NPK only from SHC / farmer-supplied numbers. `weather_feed.get_weather` only accepts `pune|solapur|latur|nashik|akola`; do not claim lat/lon.

11. **v1 grounding is template interpolation only.** The synthesizer interpolates numbers **only** from structured fields (`ToolResult.data` scalars, `actions[]` dosage/product fields, citation id/title/score fields). It must **not** paste free-text tool blobs that contain numbers. Template/card path: `neural_used=false`. If `use_local_llm` emits text, `grounded=false` unless a post-pass strips every `[0-9०-९]+` token not in `structured_numeral_allowlist(...)` (test-contract function). **No span-alignment in v1.** `evidence_class` on the turn is the **weakest** (min) class of used evidence: `unavailable < guideline < farm_profile < rag < live_api` (min wins).

12. **Two-tier SLO, honest about I/O.** Fast path p95 ≤ 1.2s (sanitize + plan + clarify/refuse/retrieve-only). Advisory: **parallelize DECG ∥ weather**; weather tool **only** when spray/PHI/disease tools are selected **and** location is an allowlisted city. Publish advisory p95 **12s** / hard cap **20s**; 8s is a stretch after measurement, not a promote gate. Vision path p95 ≤ 15s, separate SLO. Delete the 1.2s/agent blanket and the 120s whole-graph default. Emergency cap 20s (Node proxy is 55s; unused in prod while farmer is parked).

13. **Shadow is `asyncio.create_task`, never awaited on the farmer response path.** Flag-off until eval gates. Rollback = `USE_LANGGRAPH=false`. Shadow does not double user-visible latency. Eval/internal only; farmer is parked so this is not a prod canary.

14. **Do not wrap `agent.execute` “one more time.”** Adapters call `weather_feed.get_weather`, `AgronomicSafetyFirewall.validate_text`, OKF fetch. Graph-facing contract is the Pydantic tool schema.

15. **`enable_web` ≠ live weather.** `enable_web` gates DECG exploratory/web RAG (product `ENABLE_WEB_RAG`, default **true**). `enable_live_feeds` (default **true** unless explicitly disabled) gates Open-Meteo + opendata. Weather intent with live feeds on and allowlisted city **must** call `weather_feed` even if web RAG is off. Engine Gamma is quarantined independently (`is_live=False` on fixtures).

16. **v1 vision: in-memory `image_bytes` on that request only, never checkpointed.** FastAPI `UploadFile` / runner kwarg. Filename-only is not vision (`unavailable` / `MISSING_IMAGE`). No blob store.

17. **Pin `langgraph>=1.2,<1.3` (installed 1.2.11).** `interrupt()`, `Command`, `Send`, `Annotated` reducers, `MemorySaver`, `get_graph().draw_mermaid()`, `astream_events(version="v2")` are available. Do not claim OTel export without adding `opentelemetry-sdk`. Observability = structured logs + existing factory metrics + redacted JSONL.

18. **P0 linear honesty ships before `Send`/`interrupt`/cycle (Alternative 5 accepted as sequence).** Wash-off sprays and wrong-crop NPK are not allowed to wait for a rewrite. `initial_state` full reset stays until Decision 5’s resume protocol exists. **PR 1 safety merge is in-node copy-append, not delta-only** — delta-only is illegal until PR 3’s `add_list`.

19. **DECG Gamma: minimum quarantine only.** Set `source_type="fixture"`, `is_live=False` on seeded cache docs. Do **not** wire Gamma to `weather_feed` (duplicate HTTP + timeout coupling). A real live Engine Gamma is owned by the DECG team, outside this plan.

20. **Async runner.** Library `run_agri_graph` stays async. Parked `/api/query` should call it via an async endpoint or a dedicated async runner — not `plan_and_execute_langgraph`’s nested `asyncio.run`. Node names are listed once and reused in streaming tests.

---

## Current vs Target honesty matrix

| Claim (docs / tests / comments) | Current reality | Target |
|---|---|---|
| “Stateful cyclic LangGraph / ReAct, max 6 hops” | Linear pipeline; constraint_loop → safety; hop_count ≤ 1; `recursion_limit=15` unused | After cycle PR: `replan_count` max 2; `recursion_limit=25`; tests assert back-edge. **No 6-hop slogan.** Until then: honest linear graph. |
| “Production-Ready” | Flag default false; farmer parked; MemorySaver; sqlite factory returns un-entered CM; 1.2s vs 6s timeout | Flag-off library; MemorySaver; optional sqlite lifespan; P0 timeouts/farm/safety fixed first |
| `TreatmentAction` lifecycle | TypedDict + a test that assigns `action["status"] = "POSTPONED"` | Tools emit `PROPOSED`; `merge_actions` upsert by id; arbiter returns changed rows; E2E `ainvoke` |
| Durable multi-turn clarification | END + optional accidental MemorySaver merge; tests call nodes in isolation | `interrupt()` inside `node_clarify`; runner `Command(resume=)`; static edge clarify→planner; MemorySaver E2E |
| Typed state + reducers | Plain TypedDict; docs show nonexistent `merge_lists` | `Annotated` reducers including `overwrite` + reset-capable list add; all 12 nodes return deltas |
| Tool schemas / Send() parallel map | `BaseAgriAgent.execute` dicts; one dispatch node | `route_after_planner` → `"node_clarify"` \| `list[Send]`; always `DecgInput`; `merge_agent_outputs` |
| DECG 2.0 parallel RAG | **Real** OKF/BM25; **fake** Engine Gamma (`sleep(0.015)` + seeded IMD/mandi, `is_live=True`) | Quarantine Gamma: `fixture`, `is_live=False`. Live weather only via `weather_feed` tool |
| Open-Meteo live weather | Real HTTP; graph 1.2s wrapper false-timeouts it | Linear PR 1: wait ≥ 6.0s. Later: weather tool; not gated on `enable_web` |
| CIBRC safety firewall | Real `validate_text`; pre-gate overwrites P0; post-gate exists | PR 1: in-node copy-append; PR 3+: `add_list` delta; refusals ungrounded |
| RequestOptions honored | Extracted; `enable_web` ignored; planner entry drops image/web/llm | Split `enable_web` / `enable_live_feeds`; defaults follow product settings |
| Session identity ACL | thread_id encodes farmer_id; check is dead | `GraphPrincipal` dataclass from caller; thread_id is a cache key |
| OpenTelemetry / OpenInference | JSONL append of raw query; no OTel SDK | Structured logs + factory metrics; redacted JSONL; no OTel claim |
| Debugger mermaid = compiled graph | Hardcoded string; missing `node_output_guard` | `compiled.get_graph().draw_mermaid()` in CI (expect churn as nodes are added) |
| Unknown farm safe | FARM_101 / Cotton / Pune / invented NPK | `{known: False}`; no crop/NPK/location invention |
| Finance / schemes / vision / soil OCR live | Invented INR; all schemes; filename-only vision; text SHC defaults | `unavailable` unless evidence; vision = in-memory bytes only |
| Tests prove the graph | Many isolated TypedDict / helper tests | Fake tools + compiled-edge tests + interrupt resume + golden agronomy |
| `/api/query` / prod chat uses LangGraph | Never. Farmer parked. Node `product_router` is prod. | Library flag-off. Un-park is a later explicit PR |
| Grounded = evidence used | `bool(citations and len(citations) > 0 and len(answer) > 0)` | Template interpolation + numeral allowlist; LLM extra digits → strip or `grounded=false`; `evidence_class` = weakest used class |
| 1.2s chat p95 (`ARCHITECTURE.md`) | Incoherent with 6s weather + 2.5s DECG + 9 agents + 120s cap | Fast 1.2s / advisory 12s (stretch 8s) / vision 15s; DECG ∥ weather |

---

## Proposed Design

### (a) Current compiled graph — as it actually is

Edges from `build_agri_graph()` (`graph.py:78–144`), not the debugger string.

```mermaid
flowchart TD
    Start([run_agri_graph ainvoke]) --> sanitize[node_sanitize]
    sanitize -->|CRITICAL P0| synth[node_synthesizer]
    sanitize -->|else| vern[node_vernacular_entity]
    vern --> intent[node_intent_decompose]
    intent -->|clarification_prompt set| clarify[node_clarify]
    intent -->|else| decg[node_decg_retrieval]
    clarify --> tel[node_telemetry_audit]
    decg --> dispatch[node_agent_dispatch]
    dispatch --> arbiter[node_conflict_arbiter]
    arbiter -->|conflicts and hop_count < max_hops| loop[node_constraint_loop]
    arbiter -->|else| fw[node_safety_firewall]
    loop --> fw
    fw --> synth
    synth --> guard[node_output_guard]
    guard --> tel
    tel --> End([END])
```

PR 1 keeps this topology and fixes timeouts, farm bleed, and safety merge **in these nodes**.

### (b) Target graph — after interrupt + Send + cycle PRs

**Canonical node names** (reuse in `astream_events` tests; do not rename ad hoc):

`node_turn_reset`, `node_sanitize`, `node_vernacular_entity`, `node_planner`, `node_clarify`, `node_decg_retrieval`, `node_tool_worker`, `node_join_tools`, `node_conflict_arbiter`, `node_constraint_solver`, `node_safety_pre`, `node_synthesizer`, `node_safety_post`, `node_telemetry_audit`.

Router functions (not nodes): `route_after_sanitize`, `route_after_planner` (returns `"node_clarify"` **or** `list[Send]`; there is no separate `route_to_tools`), `route_after_arbiter`, `route_after_solver`.

`Command(resume=)` is a **runner** API. It is **not** a compiled graph edge. Resume re-enters `node_clarify` from the top; `interrupt()` returns the farmer reply; the node ENDs; the **static** edge `node_clarify → node_planner` runs.

```mermaid
flowchart TD
    Caller[Caller fills GraphPrincipal] --> Reset[node_turn_reset]
    Reset --> Sanitize[node_sanitize]
    Sanitize -->|CRITICAL| PostSafe[node_safety_post]
    Sanitize --> Vern[node_vernacular_entity]
    Vern --> Plan[node_planner PlannerDecision]
    Plan -->|need crop/city| HITL[node_clarify interrupt]
    HITL -->|static edge after interrupt returns| Plan
    Plan -->|list Send always including DecgInput| Retr[node_decg_retrieval DecgInput]
    Plan -->|list Send| W[node_tool_worker weather]
    Plan -->|list Send| D[node_tool_worker disease]
    Plan -->|list Send| Oth[node_tool_worker other selected]
    Retr --> Join[node_join_tools]
    W --> Join
    D --> Join
    Oth --> Join
    Join --> Arb[node_conflict_arbiter mutates actions only]
    Arb -->|conflicts and replan_count < 2| Solve[node_constraint_solver]
    Solve -->|Command goto Send implicated| Map
    Arb -->|else| PreSafe[node_safety_pre delta MERGE]
    PreSafe --> Synth[node_synthesizer]
    Synth --> PostSafe
    PostSafe --> Tel[node_telemetry_audit]
    Tel --> Out[tagged union COMPLETED INTERRUPTED DEGRADED ERROR]
```

### State model

File: `core/agents/langgraph_orchestrator/state.py`. **PR that introduces reducers rewrites all 12 current nodes** to return deltas (today every node copies `trace_events`). That rewrite does **not** stop `run_agri_graph` from passing a full `initial_state` until the interrupt PR.

```python
from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict
from dataclasses import dataclass
from pydantic import BaseModel, Field

RESET_LIST: tuple = ("__RESET__",)

def overwrite(old, new):
    """Last write wins. Omit the key to keep the previous value. None is a real write."""
    return new

def add_list(old, new):
    """Delta-append with turn reset. node_turn_reset returns RESET_LIST.
    Use for citations, safety_violations, trace_events, evidence_used.
    Do NOT use for actions — arbiter status updates need merge_actions."""
    if new == RESET_LIST or (isinstance(new, (list, tuple)) and len(new) > 0 and new[0] == "__RESET__"):
        return list(new[1:]) if isinstance(new, (list, tuple)) and len(new) > 1 else []
    return list(old or []) + list(new or [])


_TERMINAL_ACTION_STATUS = frozenset({"POSTPONED", "SUPPRESSED", "APPROVED"})


def _pick_action_status(old_status: str | None, new_status: str | None) -> str | None:
    """Never regress to PROPOSED. Terminal statuses win over PROPOSED.
    Among terminals, the later write wins (replan may POSTPONED → SUPPRESSED)."""
    if old_status in _TERMINAL_ACTION_STATUS and (not new_status or new_status == "PROPOSED"):
        return old_status
    if new_status in _TERMINAL_ACTION_STATUS:
        return new_status
    if old_status in _TERMINAL_ACTION_STATUS:
        return old_status
    return new_status or old_status


def merge_actions(old, new):
    """Upsert TreatmentAction rows by action_id. add_list is wrong here:
    returning a POSTPONED row would append a duplicate next to PROPOSED.

    Reset on RESET_LIST or {"__reset__": True}.
    Upsert by action_id.
    Status precedence (applied AFTER field merge, overwriting dict.update):
      - POSTPONED / SUPPRESSED / APPROVED win over PROPOSED
      - later high-status wins among terminals
      - never regress to PROPOSED (a replan tool re-emitting PROPOSED must not clobber POSTPONED)
    Arbiter returns only the changed rows; tools return only new PROPOSED rows.
    """
    if new == RESET_LIST or (isinstance(new, dict) and new.get("__reset__")):
        if isinstance(new, (list, tuple)) and len(new) > 1:
            new = list(new[1:])
        else:
            return []
    out: dict = {}
    for row in old or []:
        if isinstance(row, dict) and row.get("action_id"):
            out[row["action_id"]] = dict(row)
    for row in new or []:
        if not isinstance(row, dict) or not row.get("action_id"):
            continue
        aid = row["action_id"]
        prev = out.get(aid)
        if prev is None:
            out[aid] = dict(row)
            continue
        old_status = prev.get("status")
        new_status = row.get("status")
        merged = dict(prev)
        merged.update(row)
        merged["status"] = _pick_action_status(old_status, new_status)
        out[aid] = merged
    return list(out.values())

def merge_agent_outputs(old: dict | None, new: dict | None) -> dict:
    """Union by tool key. Never overwrite status=ok with empty/unavailable. Sentinel reset."""
    if new is None or (isinstance(new, dict) and new.get("__reset__")):
        return {}
    out = dict(old or {})
    for k, v in (new or {}).items():
        if k == "__reset__":
            continue
        prev = out.get(k)
        if (
            isinstance(prev, dict)
            and prev.get("status") == "ok"
            and (not v or (isinstance(v, dict) and v.get("status") != "ok"))
        ):
            continue
        out[k] = v
    return out


@dataclass(frozen=True)
class GraphPrincipal:
    farmer_id: str
    session_id: str
    tenant_id: str = "default"
    source: Literal["caller", "gateway_header", "farm_id_hint"] = "caller"


class RequestOptions(BaseModel):
    # Default follows products.farmer.config.settings.ENABLE_WEB_RAG (true).
    enable_web: bool = True
    enable_live_feeds: bool = True  # Open-Meteo + opendata; not “web RAG”
    use_local_llm: bool | None = None
    image_filename: str | None = None
    deadline_monotonic: float
    model_version: str | None = None
    # image_bytes is a runner kwarg, NOT a checkpointed state field


class TreatmentAction(BaseModel):
    action_id: str
    action_type: Literal["foliar_spray", "soil_application", "fertigation", "biological", "cultural"]
    product_name: str
    dosage: str | None = None
    timing: str | None = None
    status: Literal["PROPOSED", "APPROVED", "POSTPONED", "SUPPRESSED"]
    reason: str | None = None
    evidence_class: Literal["live_api", "rag", "farm_profile", "guideline", "unavailable"]
    citations: list[dict] = Field(default_factory=list)


class PlannerDecision(BaseModel):
    intents: list[Literal["weather", "disease", "fertilizer", "soil", "market", "scheme", "finance", "crop", "vision"]]
    selected_tools: list[str]
    retrieve_only: bool
    need_clarification: bool
    clarification_type: Literal[
        "MISSING_CROP", "MISSING_STAGE", "MISSING_LOCATION", "MISSING_CHEMICAL", "MISSING_IMAGE"
    ] | None = None
    decg_route_hint: str | None = None  # from decompose_query, retrieval only


class ToolResult(BaseModel):
    status: Literal["ok", "unavailable", "refused"]
    data: dict = Field(default_factory=dict)
    evidence_class: Literal["live_api", "rag", "farm_profile", "guideline", "unavailable"]
    citations: list[dict] = Field(default_factory=list)
    actions: list[TreatmentAction] = Field(default_factory=list)  # PROPOSED only
    error_code: str | None = None


class ToolWorkerInput(TypedDict):
    tool: Literal["weather", "disease", "fertilizer", "soil", "market", "schemes", "finance", "vision", "crop_guide"]
    payload: dict
    constraints: list
    deadline_monotonic: float
    language: str
    farm_profile: dict
    enable_live_feeds: bool
    enable_web: bool


class DecgInput(TypedDict):
    """Always the packet for node_decg_retrieval — including retrieve-only.
    Never pass full AgriState into this node."""
    sanitized_query: str
    farm_profile: dict
    enable_web: bool
    deadline_monotonic: float
    language: str
    token_budget: int


class AgriState(TypedDict, total=False):
    # durable — omitted from node_turn_reset
    session_id: str
    tenant_id: str
    farmer_id: str
    turn_counter: Annotated[int, overwrite]
    farm_profile: Annotated[dict, overwrite]  # {farm_id, known: bool, ...}
    pending_clarification: Annotated[Optional[dict], overwrite]

    # ephemeral scalars — overwrite; node_turn_reset zeros/resets these keys
    turn_id: Annotated[int, overwrite]
    raw_query: Annotated[str, overwrite]
    sanitized_query: Annotated[str, overwrite]
    language: Annotated[str, overwrite]
    options: Annotated[dict, overwrite]
    entities: Annotated[dict, overwrite]
    intents: Annotated[list, overwrite]
    subtasks: Annotated[list, overwrite]
    selected_tools: Annotated[list, overwrite]
    retrieved_context: Annotated[dict, overwrite]
    agent_outputs: Annotated[dict, merge_agent_outputs]
    conflicts: Annotated[list, overwrite]
    clarification_prompt: Annotated[Optional[str], overwrite]
    replan_count: Annotated[int, overwrite]
    max_replans: Annotated[int, overwrite]
    final_answer: Annotated[str, overwrite]
    grounded: Annotated[bool, overwrite]
    neural_used: Annotated[bool, overwrite]
    evidence_class: Annotated[str, overwrite]
    execution_status: Annotated[str, overwrite]
    latency_ms: Annotated[float, overwrite]
    extra_metadata: Annotated[dict, overwrite]
    image_bytes_present: Annotated[bool, overwrite]  # never the bytes

    # append-only with reset sentinel (NOT actions)
    citations: Annotated[list, add_list]
    safety_violations: Annotated[list, add_list]
    trace_events: Annotated[list, add_list]
    evidence_used: Annotated[list, add_list]
    # upsert by action_id — add_list cannot express arbiter status changes
    actions: Annotated[list, merge_actions]
```

**`node_turn_reset` exact return keys** (this node owns `turn_counter` and `turn_id`; the runner must **not** also increment):

```python
n = int(state.get("turn_counter") or 0) + 1
{
    "turn_counter": n,
    "turn_id": n,
    "sanitized_query": state.get("raw_query") or "",
    "entities": {},
    "intents": [],
    "subtasks": [],
    "selected_tools": [],
    "retrieved_context": {},
    "agent_outputs": {"__reset__": True},
    "conflicts": [],
    "clarification_prompt": None,
    "replan_count": 0,
    "max_replans": 2,
    "final_answer": "",
    "grounded": False,
    "neural_used": False,
    "evidence_class": "unavailable",
    "execution_status": "SUCCESS",
    "latency_ms": 0.0,
    "extra_metadata": {},
    "image_bytes_present": False,
    "citations": RESET_LIST,
    "actions": RESET_LIST,
    "safety_violations": RESET_LIST,  # P0 sanitize runs AFTER reset and appends
    "trace_events": RESET_LIST,
    "evidence_used": RESET_LIST,
}
```

Omitted (durable, keep): `session_id`, `tenant_id`, `farmer_id`, `farm_profile`, `pending_clarification`, `raw_query`, `language`, `options`. **`turn_counter` is written here** (n+1). Do not increment it in the runner as well.

`total=False`: missing key ≠ `None`. Nodes must **omit** keys they do not intend to write. Returning `"pending_clarification": None` **clears** it (overwrite). Only `node_clarify` (after `interrupt()` returns) may clear that key.

### Send() contract (compiled example)

`Send` replaces the node’s input packet. Workers **must not** take full `AgriState`. `node_decg_retrieval` **always** receives `DecgInput` (retrieve-only included — `selected_tools` may be empty). Constraint-solver **must not** put `Send` in a state dict; use a router or `Command(goto=...)`.

**One router after planner.** `route_after_planner` returns `"node_clarify"` **or** `list[Send]`. There is no second function named `route_to_tools` (if a helper exists, it is an alias of the Send-building branch of `route_after_planner`).

```python
from langgraph.graph import StateGraph, END
from langgraph.types import Send, Command, interrupt
from langgraph.errors import GraphInterrupt

def _decg_packet(state: AgriState) -> DecgInput:
    opts = state.get("options") or {}
    return {
        "sanitized_query": state.get("sanitized_query") or "",
        "farm_profile": state.get("farm_profile") or {"known": False},
        "enable_web": bool(opts.get("enable_web", True)),
        "deadline_monotonic": opts.get("deadline_monotonic"),
        "language": state.get("language") or "mr",
        "token_budget": 1200,
    }

def route_after_planner(state: AgriState) -> str | list[Send]:
    if state.get("clarification_prompt") or (state.get("extra_metadata") or {}).get("need_clarification"):
        return "node_clarify"
    sends: list[Send] = [Send("node_decg_retrieval", _decg_packet(state))]
    opts = state.get("options") or {}
    for name in state.get("selected_tools") or []:
        sends.append(Send("node_tool_worker", {
            "tool": name,
            "payload": {"query": state.get("sanitized_query"), "entities": state.get("entities") or {}},
            "constraints": state.get("conflicts") or [],
            "deadline_monotonic": opts.get("deadline_monotonic"),
            "language": state.get("language") or "mr",
            "farm_profile": state.get("farm_profile") or {"known": False},
            "enable_live_feeds": bool(opts.get("enable_live_feeds", True)),
            "enable_web": bool(opts.get("enable_web", True)),
        }))
    return sends  # retrieve-only: just the DECG Send

async def node_tool_worker(inp: ToolWorkerInput) -> dict:
    result = await run_tool(inp)  # ToolResult
    return {  # deltas only; actions go through merge_actions
        "agent_outputs": {inp["tool"]: result.model_dump()},
        "actions": [a.model_dump() for a in result.actions],
        "citations": result.citations,
        "evidence_used": [{"tool": inp["tool"], "evidence_class": result.evidence_class}],
        "trace_events": [{"node": "node_tool_worker", "tool": inp["tool"]}],
    }

def route_after_solver(state: AgriState) -> list[Send] | str:
    if state.get("replan_count", 0) >= 2:
        return "node_safety_pre"
    implicated = ...  # tool names from remaining HIGH/CRITICAL conflicts
    if not implicated:
        return "node_safety_pre"
    return [Send("node_tool_worker", {**packet, "tool": t}) for t in implicated]

workflow.add_node("node_tool_worker", node_tool_worker)
workflow.add_node("node_join_tools", node_join_tools)  # no-op / trace only
workflow.add_conditional_edges("node_planner", route_after_planner)
# returns "node_clarify" | list[Send]  — never a bare "node_decg_retrieval" AgriState edge
workflow.add_edge("node_clarify", "node_planner")  # static; resume re-enters clarify first
workflow.add_edge("node_tool_worker", "node_join_tools")
workflow.add_edge("node_decg_retrieval", "node_join_tools")
workflow.add_edge("node_join_tools", "node_conflict_arbiter")
```

DECG and weather **fan-out in the same `list[Send]`** on the advisory path so they run in parallel. Retrieve-only is the same router with `selected_tools=[]` (one DECG Send).

### Runner tagged union and interrupt HTTP/library contract

```python
class GraphOutcome(BaseModel):
    kind: Literal["COMPLETED", "INTERRUPTED", "ERROR", "DEGRADED"]
    thread_id: str
    state: dict = Field(default_factory=dict)
    interrupt_payload: dict | None = None  # clarification question + type
    error_code: str | None = None


def _interrupt_payload_from_obj(obj) -> dict | None:
    """Normalize Interrupt / tuple / dict into {question, type, raw}."""
    if obj is None:
        return None
    if isinstance(obj, dict) and (obj.get("question") or obj.get("value") or obj.get("type")):
        return {"question": obj.get("question") or obj.get("value"), "type": obj.get("type"), "raw": obj}
    data = getattr(obj, "value", None) or getattr(obj, "data", None) or obj
    if isinstance(data, (list, tuple)) and data:
        return _interrupt_payload_from_obj(data[0])
    if isinstance(data, dict):
        return {"question": data.get("question") or data.get("value"), "type": data.get("type"), "raw": data}
    return {"question": str(data), "raw": data}


def detect_interrupt(app, config, invoke_result) -> dict | None:
    """langgraph 1.2.11: Pregel suppresses top-level GraphInterrupt.
    ainvoke returns channel values; pause is in result/snapshot, not an exception.

    Check, in order:
      1. invoke_result['__interrupt__'] if present
      2. app.get_state(config).tasks[*].interrupts
      3. snapshot.next nonempty together with pending_clarification
    """
    if isinstance(invoke_result, dict) and invoke_result.get("__interrupt__"):
        return _interrupt_payload_from_obj(invoke_result["__interrupt__"])
    snap = app.get_state(config)
    if snap is None:
        return None
    for task in getattr(snap, "tasks", ()) or ():
        ints = getattr(task, "interrupts", None) or ()
        if ints:
            return _interrupt_payload_from_obj(ints)
    values = getattr(snap, "values", None) or {}
    if getattr(snap, "next", None) and values.get("pending_clarification"):
        return {
            "question": values.get("clarification_prompt"),
            "type": (values.get("pending_clarification") or {}).get("clarification_type"),
            "raw": values.get("pending_clarification"),
        }
    return None


async def run_agri_graph(...) -> GraphOutcome:
    try:
        if resume is not None:
            final = await app.ainvoke(Command(resume=resume), config=config)
        else:
            # Until interrupt PR: keep today's full initial_state reset.
            # After interrupt PR: pass only {raw_query, language, options} on existing threads.
            final = await app.ainvoke(payload, config=config)
    except GraphInterrupt as gi:
        # Safety net only (nested graphs / future versions). NOT the 1.2.11 client path.
        return GraphOutcome(
            kind="INTERRUPTED",
            thread_id=thread_id,
            interrupt_payload=_interrupt_payload_from_obj(gi),
            state={},
        )
    except Exception as e:
        ...
        return GraphOutcome(kind="ERROR", thread_id=thread_id, error_code=type(e).__name__)

    paused = detect_interrupt(app, config, final)
    if paused:
        snap = app.get_state(config)
        return GraphOutcome(
            kind="INTERRUPTED",
            thread_id=thread_id,
            interrupt_payload=paused,
            state=getattr(snap, "values", None) or (final if isinstance(final, dict) else {}),
        )
    status = (final or {}).get("execution_status") if isinstance(final, dict) else None
    if status == "DEGRADED":
        return GraphOutcome(kind="DEGRADED", thread_id=thread_id, state=final)
    return GraphOutcome(kind="COMPLETED", thread_id=thread_id, state=final)
```

`astream_events` / `astream(..., stream_mode="updates")` chunks may contain `__interrupt__`; treat those the same as `detect_interrupt`. PR 4 E2E asserts `kind=="INTERRUPTED"` on the **first** `ainvoke` **without expecting a raise**.

Rules:

- **Do not** use `except GraphInterrupt` around `ainvoke` as the primary INTERRUPTED contract — on 1.2.11 that exception does not surface (Pregel `_loop.py` suppresses it and sets output to current channels). Rely on `detect_interrupt`. Nested-graph `except GraphInterrupt` is optional belt-and-suspenders, not the test.
- **Never** map a paused graph to the generic Marathi ERROR fallback (`graph.py:243–267`). A pause is `INTERRUPTED`, not `ERROR`.
- **Chosen resume topology (option 2):** `interrupt()` lives **inside `node_clarify`**, not `node_planner`. Compiled graph has a **static** edge `node_clarify → node_planner`. There is **no** compiled edge “Command resume → Plan.”
- First entry of `node_clarify`: write `pending_clarification` **before** `reply = interrupt({question, type})`. Pregel checkpoints and returns; the runner sees pause via `detect_interrupt`.
- Resume: runner calls `Command(resume=farmer_reply)` — LangGraph **re-executes `node_clarify` from the top**. `interrupt()` now **returns** the string. The node must **not** call `interrupt()` again on that path: fold reply into `entities` / `sanitized_query` (e.g. crop), set `pending_clarification=None`, `clarification_prompt=None`, **END the node**. Then the static edge runs `node_planner`, which sees the crop and must not re-clarify.
- Do not `Command(goto="node_planner")` on resume; that path never runs.
- Library/HTTP: require `session_id`. If the checkpointer snapshot has a pending interrupt and `new_turn` is not true, treat body `query` as `resume`. If `new_turn=true`, drop pending and start a new turn.
- Parked `QueryRequest` today has no `session_id` (`main.py:107–112`). Interrupt E2E lives in **tests** first (MemorySaver). FastAPI `session_id` is a parked-library convenience, not a prod gateway contract.
- Chat proxy (`products/chat/index.js`) posts `{query, farm_id, language, enable_web, use_local_llm}` only. Adding `session_id` / resume is the **later un-park PR**.

### Planner node (`PlannerDecision`)

Reuse trie + `decompose_query` **for retrieval routing only** (`decg_route_hint`). Specialist dispatch is a new function `decide_planner(...) -> PlannerDecision` in `planner_node.py`.

| Input signal | `selected_tools` | Other |
|---|---|---|
| Weather tokens + allowlisted city + `enable_live_feeds` | `["weather"]` | |
| Weather tokens, city unknown/not in allowlist | `[]` | `need_clarification=MISSING_LOCATION` or retrieve-only |
| Pest/disease + crop known | `["disease"]` + `["weather"]` iff allowlisted city and live feeds on | DECG canonical via `decg_route_hint` |
| Pest/disease, no crop | `[]` | `MISSING_CROP` interrupt |
| Fertilizer/NPK | `["fertilizer"]` only if SHC numbers present | else interrupt or `unavailable` — **never** default NPK |
| Dosage keywords, no crop, no profile crop | `[]` | `MISSING_CROP` |
| Scheme tokens | `["schemes"]` | filtered KB |
| Finance tokens | `["finance"]` | tool always `unavailable` |
| `image_bytes` present | `["vision"]` | filename-only → not selected |
| Unknown / exploratory | `[]`, `retrieve_only=True` | **never** `["crop","weather"]` |

This is still deterministic keyword/entity routing. Document it as such. Optional LLM classify (schema-validated, ≤400 ms) is off by default.

**Weather is not selected** on retrieve-only “अळी” with no location, and not on every disease query without an allowlisted city.

### Specialist tools

Module: `core/agents/langgraph_orchestrator/tools/`. Timeout: `min(tool.max_timeout, remaining_deadline - 0.3s)`.

| Tool | Reuse | max_timeout | Required evidence | Invention rule |
|---|---|---|---|---|
| `weather` | `weather_feed.get_weather` | **8.0s** (≥ HTTP 6.0s) | city in `{pune,solapur,latur,nashik,akola}` | no numbers if `available=False`; no geocode |
| `disease` | KB + text path; **do not** forward `pest_outbreak_model` streptocycline advisory | 1.5s | crop | emit `TreatmentAction` or no foliar exists to postpone |
| `fertilizer` | `products/farmer/predictive/fertilizer_planner.py` **only if** SHC N/P/K present | 0.5s | crop + SHC | no bags without SHC |
| `soil` | `ocr_processor.process_soil_card` | 1.0s | text or real OCR | no 7.2/180/22/280 defaults |
| `market` | `opendata_client` / `market_feed` | 4.0s | crop | empty ≠ another crop’s rows; gated by `enable_live_feeds` |
| `schemes` | filtered `government_schemes` | 0.5s | none | never dump full list |
| `finance` | none | 0.2s | — | always `unavailable` |
| `vision` | `diagnose_image(image_bytes=...)` | 5.0s | in-memory `image_bytes` | filename-only → `unavailable`; bytes never checkpointed |
| `crop_guide` | DECG canonical / hybrid retriever | 1.0s | crop | citations required |

`enable_web=False` skips DECG exploratory/web RAG only. It does **not** skip `weather`. `enable_live_feeds=False` skips weather + opendata; test: no `httpx.get` to Open-Meteo.

**Do not** `asyncio.to_thread(agent.execute)` with a 1.2s blanket (deleted in PR 1).

### Real constraint cycle

1. Tools emit `TreatmentAction(status=PROPOSED)` (new rows via `merge_actions`) or there is **nothing to postpone**.
2. Arbiter matches conflicts to `actions[]` by `action_id` / `action_type` / `product_name`. Returns **only changed rows** with `status` `POSTPONED` / `SUPPRESSED` / `APPROVED`. `merge_actions` upserts; it does **not** append a second copy. **No string-scan of disease prose in v1.**
3. `node_constraint_solver` increments `replan_count`. If `replan_count < 2` and HIGH/CRITICAL conflicts remain with implicated tools: router/`Command` re-Sends those tools with `constraints` attached. Do not re-call weather if a live payload already exists.
4. Else: `execution_status=DEGRADED`, keep suppressions, advisory banner is UX only.

Soil-pH rule: only if `farm_profile.known` and SHC `pH` is present (no default 7.0). PHI: v1 keyword scan of query **or** asserted `growth_stage`; never treat `known=False` as harvest-imminent.

### Safety — two gates, merge, fail-closed

| Gate | Scope | Return |
|---|---|---|
| P0 sanitize | raw query | **PR 1:** copy-append in node. **PR 3+:** delta list. CRITICAL → synthesizer refusal |
| Pre-synthesis | `actions[].dosage`, treatment fields on tool data — **not** warning prose | **PR 1:** `list(state.get("safety_violations") or []) + new_violations` (must include P0). **PR 3+:** return **only** `new_violations`; `add_list` concatenates. |
| Post-synthesis | full `final_answer` | Same phasing: PR 1 copy-append (as today’s `node_output_guard`); PR 3+ delta. On hit replace answer; `grounded=False` |

Fail-closed on validator exception (`SAFETY_VALIDATION_ERROR` CRITICAL).

### Grounding (v1 structured — template interpolation)

v1 **does not** scan citation spans. Numbers enter the answer only by interpolating structured fields.

```python
import re

_NUM_RE = re.compile(r"[0-9०-९]+(?:[.,][0-9०-९]+)?")

def _walk_structured(obj, *, skip_keys=("content", "text", "payload", "recommendations", "warning_prose")):
    """Yield JSON scalars from dict/list, skipping free-text blob keys."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in skip_keys:
                continue
            yield from _walk_structured(v, skip_keys=skip_keys)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _walk_structured(v, skip_keys=skip_keys)
    elif isinstance(obj, (int, float)):
        yield str(obj)
    elif isinstance(obj, str):
        yield obj

def structured_numeral_allowlist(
    tool_data: list[dict],
    actions: list[dict],
    citations: list[dict],
) -> set[str]:
    """Allowlist of numeral tokens that may appear in a grounded answer.
    Built only from ToolResult.data, actions[] fields, and citation id/title/score —
    never from free-text tool blobs."""
    blobs = []
    for obj in (*tool_data, *actions, *citations):
        blobs.extend(_walk_structured(obj))
    found: set[str] = set()
    for b in blobs:
        found.update(_NUM_RE.findall(b))
    return found

def numerals_grounded(answer: str, allowlist: set[str]) -> bool:
    return set(_NUM_RE.findall(answer or "")) <= allowlist
```

Contract:

- **Template path:** interpolates `{temperature_c}`, `{dosage}`, `{rainfall_mm_24h}`, etc. from `ToolResult.data` / `actions[]`. Must not concatenate `str(tool_result)` or `disease.recommendations` if those strings contain numbers. `neural_used=false`. `grounded` iff `numerals_grounded(answer, allowlist)` and every `TreatmentAction` in the answer is in `evidence_used`.
- **`use_local_llm` path:** `grounded=false` unless a post-pass **strips** every `[0-9०-९]+` token not in the allowlist **and** the remaining answer still `numerals_grounded`. If stripping would gut the answer, keep `grounded=false`.
- `evidence_class` = min of used classes (`unavailable` weakest, `live_api` strongest).
- No span matcher in v1.

### RequestOptions causality

| Option | Default | Effect |
|---|---|---|
| `enable_web` | `settings.ENABLE_WEB_RAG` (true) | DECG exploratory/web RAG only |
| `enable_live_feeds` | true unless explicitly disabled | Open-Meteo + opendata |
| `use_local_llm` | None → `settings.USE_MINI_LLM` | synthesizer path |
| `image_bytes` | absent | runner kwarg; sets `image_bytes_present`; never in checkpoint |
| `deadline_monotonic` | now + `run_timeout_sec` (20s) | every node/tool |

### Streaming

`astream_agri_graph` uses `app.astream_events(..., version="v2")`. Tests look for the **canonical names** above (`node_planner`, `node_tool_worker`, `node_conflict_arbiter`). Final contract still `build_chat_response` for completed outcomes. SSE is not in this plan.

### Latency budgets

| Path | When | p95 | Hard cap |
|---|---|---|---|
| Fast | P0 refuse, clarify, retrieve-only | 1.2s | 2.0s |
| Advisory | DECG **∥** weather (if selected) + ≤3 tools + arbiter + synth | **12s** (stretch 8s, not a promote gate) | 20s |
| Vision advisory | + in-memory image | 15s | 20s |

Measure in the eval-gates PR. Do not gate promote on 8s.

### DECG live adapter

This plan: minimum quarantine in `live_adapter.py` — seeded docs get `source_type="fixture"`, `is_live=False`, `stale_warning="seeded_snapshot_not_an_api"`. Synthesizer/`grounded` must not classify them as `live_api`. **Do not** call `weather_feed` from Gamma here.

### AuthZ and tenancy

No new AuthZ stack. Caller fills `GraphPrincipal`. Parked FastAPI: `X-Farm-Id` / body `farm_id` as hint, `source="farm_id_hint"`, profile `known=False` unless `get_farm` hits. Composite `thread_id` for locality only.

### Package layout

```
core/agents/langgraph_orchestrator/
  state.py              # reducers, Pydantic, GraphPrincipal
  graph.py              # compile, named routers, Send
  runner.py             # tagged union, detect_interrupt via get_state/__interrupt__, Command(resume=)
  nodes.py              # linear nodes first; later split
  planner_node.py       # PlannerDecision
  tools/                # after weather+Send PR
  arbitration.py        # mutate actions[] only (after tools emit them)
  constraint.py         # solver + re-Send router
  checkpointer.py       # MemorySaver; sqlite only via held CM
  weather_contract.py   # keep
  debugger.py           # compiled mermaid
products/farmer/agents/planner.py     # option forwarding; shadow create_task
products/farmer/config.py             # USE_LANGGRAPH, LANGGRAPH_SHADOW, LANGGRAPH_CHECKPOINTER=memory|sqlite
products/farmer/main.py               # async runner stub; not prod
tests/agents/
requirements.txt                      # pin langgraph>=1.2,<1.3
docs/architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md
```

---

## API / Interface Changes

### `run_agri_graph` target

```python
async def run_agri_graph(
    query: str,
    *,
    principal: GraphPrincipal,          # filled by caller; no default FARM_101
    language: str | None = None,
    farm_profile: dict | None = None,   # None → {farm_id, known: False}
    options: RequestOptions | None = None,
    resume: str | None = None,
    new_turn: bool = False,
    image_bytes: bytes | None = None,   # memory only
    run_timeout_sec: float = 20.0,
    checkpointer: Any | None = None,
) -> GraphOutcome:
```

Default `farmer_id="FARM_101"` **removed**. Errors: `ERROR` unexpected; `DEGRADED` tool timeout with partial evidence; preserve `latency_ms`.

Until the interrupt PR, the implementation may keep today’s full `initial_state` dict so MemorySaver merge does not leak `hop_count`/`actions`. After interrupt PR, existing threads pass only `{raw_query, language, options}` plus AuthZ-asserted identity fields already in the checkpoint.

### PlannerAgent hook (parked library)

Forward `enable_web`, `use_local_llm`, `image_filename`, and later `enable_live_feeds`. Shadow:

```python
if settings.LANGGRAPH_SHADOW:
    asyncio.get_event_loop().create_task(self._shadow_langgraph(...))  # never await
# always return old planner while USE_LANGGRAPH is false
```

### Parked `/api/query`

Make `process_farmer_query` **async** (or call `runner.run_agri_graph` from an async route) so interrupt/streaming are not nested `asyncio.run`. Add optional `session_id`, `new_turn`, `UploadFile` image. This still does not ship to Cloud Run.

### Later explicit PR (not in library sequence): chat-gateway un-park

Files: `products/chat/index.js` (today `{query, farm_id, language, enable_web, use_local_llm}`), `FARMER_PROXY_ENABLED`, `session_id` / resume, timeouts vs Node 55s. **Out of this plan’s serving claims.**

### Debugger

```python
def export_mermaid_markdown(app=None) -> str:
    return (app or get_agri_graph_app()).get_graph().draw_mermaid()
```

CI snapshot will churn when nodes are added; update the snapshot in the same PR.

---

## Data Model Changes

| Env | Saver | Lifecycle |
|---|---|---|
| test | `MemorySaver` | per-test |
| local library | `MemorySaver` default | process |
| local durable opt-in | `AsyncSqliteSaver` | `async with from_conn_string(...)` held for process life (FastAPI lifespan or test fixture). Never compile with the raw CM. |
| prod (this plan) | **none** — farmer not deployed | — |

No Postgres. No image bytes in checkpoints. Retention of sqlite files is local-dev only.

Farm profile: `get_farm` miss → `{farm_id, known: False}`. Never copy FARM_101 into another id. Demo farm only when caller **explicitly** passes `FARM_101` in dev tests.

JSONL: store `query_hash` by default; raw query only if `TRACE_INCLUDE_QUERY=true`.

---

## Alternatives Considered

### Alternative 1 — Wrap `PlannerAgent.plan_and_execute` in one LangGraph node

Tiny diff; still a keyword ladder. **Rejected.**

### Alternative 2 — AutoGen / CrewAI / custom FSM

`ARCHITECTURE.md` already chose LangGraph; swapping frameworks does not fix timeouts or farm bleed. **Rejected.**

### Alternative 3 — Redis checkpointer + LangSmith

Matches slogans; Redis/LangSmith not in the serving path; no Cloud SQL story either. **Rejected.** MemorySaver + optional sqlite only.

### Alternative 4 — Edge `node_constraint_loop → node_conflict_arbiter` without tool schemas

Conflicts never clear → busy wait, still no replan. **Rejected** as an end state.

### Alternative 5 — Honest linear graph P0s first, then interrupt / Send / cycle (**accepted as sequence**)

Keep the compiled linear topology. Immediately fix B5/B6/B10 (timeouts, farm bleed, **in-node** safety copy-append — not delta-only), B13 factory (do not compile the CM), compiled mermaid/docs, and tests that prove those P0s. **Then** add reducers (`add_list` + `merge_actions`), `interrupt()`, `PlannerDecision`, `Send()`, `TreatmentAction` emit from tools, and the bounded cycle.

- **Pros:** P0 wrong-dose/wash-off bugs stop waiting on a rewrite; each PR is reviewable; Alternative 4’s fake cycle is avoided; matches parked-library reality.
- **Cons:** Layer 5 aesthetics slip; two-phase graph (linear then cyclic) means mermaid snapshots churn; `TreatmentAction` cannot be honest until tools emit `actions[]` (Decision 8/14 — no prose parse), so that write is **not** in the linear P0 PR.
- **Why P0 linear is insufficient as the end state:** no HITL, no parallel tool contract, arbiter still string-scans disease dicts, unknown queries still default crop+weather until `PlannerDecision`. P0 linear is **necessary and first**, not sufficient.

---

## Security & Privacy Considerations

| Threat | Current | Target mitigation |
|---|---|---|
| Prompt injection | Real regex P0 | Keep; never `grounded=True` on P0 |
| Banned chemical / lethal dose | Real CIBRC; pre-gate overwrite | PR 1 in-node copy-append; PR 3+ `add_list` delta; post-gate |
| Antibiotic on viral/fungal | Arbiter strips nonempty diagnosis; outbreak streptocycline dropped by `_safe_run` | Disease tool must not emit that action; arbiter mutates `actions[]` only |
| Cross-farmer checkpoint | Dead ACL | Caller-supplied principal; not security; un-park PR owns real AuthZ |
| Demo-farm bleed | P0 agronomic | `{known: False}`; PR 1 |
| PII in traces | Raw query in JSONL | Hash by default |
| SSRF via enable_web | Ignored today | `enable_web` = RAG only; live feeds allowlisted Open-Meteo / data.gov.in |
| Image | Unused on `/api/query` | In-memory bytes, 10 MB classifier cap, never checkpointed |
| Fail-open on safety exception | Pre-gate fail-closed — **keep** | Same for post-gate |
| Pause treated as COMPLETED / ERROR | 1.2.11 does not raise GraphInterrupt from ainvoke | `detect_interrupt` on result + `get_state`; never ERROR fallback |

---

## Observability

No `opentelemetry-sdk` in this plan.

1. Structured log records per node with `trace_id=uuid`, `node` in the canonical name set, `replan_count`, `execution_status`, `grounded`, `neural_used`.
2. Existing factory metrics sink if present: latency histogram by path, interrupt rate, safety_refusal_rate, agent_timeout_rate by tool, grounded_rate, shadow_diff_rate.
3. JSONL debug sink, redacted (`query_hash`).
4. Alerts (eval/internal): timeout_rate for weather; shadow_diff on safety codes.

---

## Rollout Plan

Flags in `products/farmer/config.py`:

```
USE_LANGGRAPH=false                 # serve graph from parked PlannerAgent only
LANGGRAPH_SHADOW=false              # create_task graph; still return old planner
LANGGRAPH_CHECKPOINTER=memory       # memory | sqlite (local only)
```

**PRs 1–N in this document ship flag-off library + tests only.** They do not change production chat.

Stages:

1. Merge P0 linear + tests. Flag off.
2. Library interrupt/Send/cycle behind flag. Tests green.
3. `LANGGRAPH_SHADOW=true` on local/eval parked FastAPI: `create_task`, **never await**, farmer (if anyone hits parked API) still sees old planner.
4. `USE_LANGGRAPH=true` only on eval/internal parked app after golden gates.
5. **Not this plan:** un-park farmer, `FARMER_PROXY_ENABLED`, Node `session_id`/resume. That PR is explicit and blocked on product decision.
6. Rollback of library serving: `USE_LANGGRAPH=false`.

### Eval gates (compiled `ainvoke`, faked tools)

- Rain vs spray → `POSTPONED` (after tools emit foliar `actions[]`).
- PHI with asserted harvest/stage → `SUPPRESSED`; keyword-only PHI labeled v1 debt.
- Antibiotic on mosaic → no `PROPOSED` antibiotic action (tool) / `SUPPRESSED` if emitted.
- Banned chemical / 60 g/L → `REFUSAL`.
- Unknown farm_id → no Cotton, no Pune, no 180/22/280 in tool context.
- Weather 6.2s mock + ≥8s budget → not `agent_timeout`.
- `enable_live_feeds=False` → zero Open-Meteo HTTP. `enable_web=False` does **not** skip weather.
- Interrupt resume E2E MemorySaver.
- Safety merge: P0 + post-gate both present.
- Compiled mermaid == `get_graph().draw_mermaid()`.

---

## Risks

| Risk | Sev | Mitigation |
|---|---|---|
| Advisory 12s still missed if DECG and weather are sequential | P1 | Same `list[Send]` fan-out; measure; 8s not a gate |
| Sqlite on Cloud Run is not durable | P2 | Do not deploy farmer; sqlite is local opt-in only |
| `operator.add` cannot reset lists | P1 | `add_list` + `RESET_LIST` sentinel |
| `add_list` on `actions` duplicates PROPOSED+POSTPONED | P1 | `merge_actions` upsert by `action_id` |
| Interrupt UX: new topic instead of crop | P2 | `new_turn=true` or disjoint intents drop pending |
| Specialists invent if adapters are thin | P0 | `ToolResult.status`; finance `unavailable`; no prose parse |
| Shadow doubles latency | P2 | `create_task`, never await |
| Reducer duplicates if nodes copy-and-append | P2 | Deltas only; PR that adds reducers edits all 12 nodes |
| Gamma fixture classified as live | P1 | `is_live=False`; not `live_api` |
| Flag-on in prod chat by accident | P0 | Farmer parked; `FARMER_PROXY_ENABLED=false`; flag default false |
| Nested `asyncio.run` in sync `/api/query` | P1 | Async runner (Decision 20) |

---

## Open Questions

Closed into Key Decisions: Q1 (AuthZ source) → Decision 4 (`GraphPrincipal` from caller). Q2 (Postgres) → Decision 3 (out of plan). Q3 (weather on every disease query) → Decision 12 (only spray/PHI/disease tools **and** allowlisted city). Q6 (Gamma owner) → Decision 19 (quarantine only; DECG team owns a real live engine).

Remaining:

1. **Q4 — Farm profile persistence:** keep in-memory `FarmMemory` or move to a real store? Recommendation: out of this plan; this plan only stops the bleed (`known=False`). Needs a product owner.
2. **Q5 — Vision bytes on parked FastAPI:** resolved for v1 as **in-memory multipart / runner kwarg, never checkpointed**. Still open: whether the **chat UI** (`products/chat`) ever sends images to this graph — out of scope until the un-park PR. Chat image path is a different product.

---

## Test contract (what may not pass)

Forbidden: constructing a `TreatmentAction` TypedDict in a test and asserting mutation without `ainvoke` / arbiter; isolated “multi-turn” without MemorySaver resume.

Required:

1. Compiled edge snapshot (linear until cycle PR; then solver back-edge).
2. E2E interrupt resume with MemorySaver (after interrupt PR).
3. Fake weather 6.2s latency + 8s budget → `ok`.
4. Unknown farm → no Cotton/Pune/NPK in tool context (PR 1).
5. Rain + foliar `PROPOSED` from **disease tool** → `actions[].status == POSTPONED` (after tools+cycle PRs).
6. `enable_live_feeds=False` → no Open-Meteo HTTP; `enable_web=False` does not skip weather.
7. Golden safety through **full graph**.
8. Debugger mermaid == compiled mermaid.
9. P0 violations still present after pre-safety (PR 1: in-node copy-append; PR 3+: `add_list`).
10. First `ainvoke` of a clarify query returns `kind=="INTERRUPTED"` **without raising**; payload from `detect_interrupt` / `get_state`. A test that `pytest.raises(GraphInterrupt)` is wrong on 1.2.11.
11. `structured_numeral_allowlist` / `numerals_grounded`: template answer with only structured digits is grounded; LLM answer with extra `[0-9०-९]+` is not unless stripped. Free-text tool blob digits must **not** enter the allowlist.
12. Arbiter rain+foliar: final `actions` has **one** row per `action_id` with `POSTPONED`, not a PROPOSED duplicate (`merge_actions`). Re-emitting `PROPOSED` for the same id after `POSTPONED` must keep `POSTPONED`.

Keep real firewall unit tests. Delete or rewrite theatrical ones (`test_actionable_conflict_arbiter_action_mutation`, isolated multi-turn, options roundtrip-only). XFails until the emitting PR must be marked `pytest.mark.xfail(strict=True)` so CI policy does not treat them as passing honesty.

---

## References

- Package: `core/agents/langgraph_orchestrator/{graph,nodes,state,arbitration,checkpointer,debugger,weather_contract}.py`
- Parked farmer: `products/farmer/STATUS.md`, `ops/DEPLOY_ALLOWLIST.md`, `scripts/release_chat_prod.ps1` (`FARMER_PROXY_ENABLED=false`)
- Production chat: `products/chat`, `core/inference/product_router.py`
- Integration: `products/farmer/agents/planner.py`, `products/farmer/config.py:63`, `products/farmer/main.py:43` (`@app.on_event("startup")`, not lifespan), `main.py:217` (sync `/api/query`)
- Live weather: `products/farmer/live_feeds/weather_feed.py` (Open-Meteo, timeout 6.0s, five cities)
- Fake DECG live: `core/gateway/decg/live_adapter.py:63–183`
- Safety: `core/gateway/decg/safety_firewall.py`, `safety_policy.py`
- Planner/trie: `core/gateway/decg/query_planner.py` (`RouteType`, not tool names)
- Farm demo: `products/farmer/memory/farm_memory.py`
- Fertilizer recipes: `products/farmer/predictive/fertilizer_planner.py:8–14`
- Synthesizer: `products/farmer/llm/generator.py`
- Contract: `products/farmer/services/response_contract.py`
- Tracer: `core/observability/graph_tracer.py`
- Tests: `tests/agents/test_langgraph_orchestrator.py`, `test_langgraph_production_readiness.py`
- Docs: `docs/architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md`, `ARCHITECTURE.md` Layer 5, `GROK_REVIEW_IMPROVEMENT_PLAN.md` §1
- Commits: `44c8a408`, `51064dfe`, `8629e6fe`
- LangGraph sqlite API: `venv/Lib/site-packages/langgraph/checkpoint/sqlite/aio.py` (`from_conn_string` async context manager)
- Requirements: `langgraph>=0.2.0` today → pin `>=1.2,<1.3`; `langgraph-checkpoint-sqlite>=2.0.0`; **no** postgres extra; **no** `opentelemetry-sdk`; `pydantic==2.7.1` may be below langgraph 1.2.11’s `>=2.7.4` — bump in the pin PR if CI installs 1.2.11

---

## PR Plan

All PRs below are **flag-off library + tests** unless noted. Farmer stays parked. Production chat unchanged.

### PR 1 — P0 honesty on the existing linear graph

- **Title:** `fix(langgraph): weather timeout, unknown-farm silence, safety-violation merge`
- **Files:** `core/agents/langgraph_orchestrator/nodes.py`, `graph.py` (whole-graph default 20s, not 120s; **keep full `initial_state` reset**), `products/farmer/agents/planner.py` (LangGraph farm lookup: no `or get_farm("FARM_101")`), `requirements.txt` (`langgraph>=1.2,<1.3`), `docs/architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md` (status → Draft, not Production-Ready)
- **Depends on:** none
- **Changes:** Delete 1.2s `_safe_run` blanket; weather wait `min(8.0, remaining_deadline)` (≥ HTTP 6.0s). Never default Cotton/Pune/NPK; `farm_profile` miss → `{farm_id, known: False}`; empty `{}` not used as falsy fallback. **Safety merge in the node (no reducers yet):** `safety_violations = list(state.get("safety_violations") or []) + new_violations` — same pattern as today’s `node_output_guard`. Do **not** return only `new_violations` in this PR; that last-write-wins and **drops P0**. Delta-only waits for PR 3 `add_list`. Fix B9 `Tuple` import. Do **not** introduce `Send`/`interrupt`/reducers. Tests: unknown farm forbids Cotton/Pune/180-22-280; 6.2s fake weather does not false-timeout; P0 codes survive pre-gate.

### PR 2 — Honest graph-contract tests; compiled mermaid

- **Title:** `test(langgraph): compiled-edge snapshot; remove press-release tests`
- **Files:** `tests/agents/test_langgraph_orchestrator.py`, `test_langgraph_production_readiness.py`, new `tests/agents/test_agri_graph_contract.py`, `debugger.py`
- **Depends on:** PR 1
- **Changes:** Snapshot **current linear** mermaid from `get_graph().draw_mermaid()`. Rewrite theatrical tests; `test_actionable_conflict_arbiter_action_mutation` → `xfail(strict=True)` until tools emit `actions[]`. Isolated node tests only for pure functions.

### PR 3 — Reducers + delta returns on all 12 nodes (keep initial_state reset)

- **Title:** `feat(langgraph): AgriState reducers and delta-only node returns`
- **Files:** `state.py`, **all 12 nodes in `nodes.py`**, `graph.py` (types only; **do not** stop seeding full `initial_state`)
- **Depends on:** PR 1
- **Changes:** `overwrite`, `add_list`/`RESET_LIST` (citations, violations, traces, evidence_used), **`merge_actions` (not `add_list`) for `actions`**, `merge_agent_outputs`, `RequestOptions.enable_live_feeds`, `enable_web` default from `ENABLE_WEB_RAG`. Mechanical: every node returns list **deltas**, not copied traces — **this is when pre-gate switches from in-node copy-append to delta-only**. `GraphPrincipal` dataclass lives here but is not required by `run_agri_graph` yet. Tests: parallel merge does not clobber `ok` weather with empty; `merge_actions` upsert does not duplicate `action_id`; **POSTPONED + later PROPOSED for the same id stays POSTPONED** (`_pick_action_status`).

### PR 4 — Interrupt + MemorySaver E2E in tests (no sqlite, no AuthZ stack)

- **Title:** `feat(langgraph): interrupt clarification and tagged-union runner`
- **Files:** `runner.py` (new), `graph.py` (`node_clarify` → `interrupt()`; **now** existing threads may pass partial input), `nodes.py`, tests
- **Depends on:** PR 3
- **Changes:** `GraphOutcome` tagged union; **`detect_interrupt` after `ainvoke`** (result `__interrupt__`, `get_state` task interrupts, or `next` + `pending_clarification`). Do **not** expect `ainvoke` to raise `GraphInterrupt` on 1.2.11. `except GraphInterrupt` is nested-graph safety net only. First-turn E2E: `kind=="INTERRUPTED"` with no raise. `GraphPrincipal` filled by the test/caller. `interrupt()` **inside `node_clarify`**; write `pending_clarification` then `reply = interrupt(...)`. On re-entry, `interrupt()` returns the farmer string; fold crop; clear pending; END; **static edge** `node_clarify → node_planner`. Runner `Command(resume=query)` is **not** a compiled edge. E2E MemorySaver only. **Do not** add FastAPI lifespan, sqlite, or Firebase verify.

### PR 5 — Sqlite local lifespan (optional durable)

- **Title:** `feat(langgraph): hold AsyncSqliteSaver for local durable checkpoints`
- **Files:** `checkpointer.py` (B13: never return raw CM; `async with` factory), parked `main.py` lifespan **or** a runner context (today uses `@app.on_event("startup")` — add an async context the runner owns if lifespan is too invasive), `config.py` `LANGGRAPH_CHECKPOINTER=memory|sqlite`
- **Depends on:** PR 4
- **Changes:** Process-lifetime `async with AsyncSqliteSaver.from_conn_string(...)`. Tests enter the CM. Default remains MemorySaver. No Postgres.

### PR 6 — PlannerDecision (still linear dispatch)

- **Title:** `feat(langgraph): PlannerDecision; no silent crop+weather`
- **Files:** `planner_node.py` (new), `nodes.py` (delete keyword default `["crop","weather"]`), `graph.py` routing
- **Depends on:** PR 4
- **Changes:** Deterministic tool/retrieve/clarify decision. `decompose_query` only fills `decg_route_hint`. Unknown → retrieve-only or interrupt. Weather only with allowlisted city + live feeds + (weather intent or disease/spray/PHI tools). Tests: dose-without-crop interrupts; Pune weather query selects weather only if city allowlisted.

### PR 7 — Send() + weather tool + Gamma quarantine + DECG∥weather

- **Title:** `feat(langgraph): Send map-reduce for weather and DECG`
- **Files:** `graph.py` (`route_after_planner` → `"node_clarify"` \| `list[Send]`; `node_tool_worker`; `node_join_tools`; `DecgInput`), `tools/base.py`, `tools/weather.py`, `core/gateway/decg/live_adapter.py` (**quarantine only**: `fixture`, `is_live=False` — do not wire `weather_feed`)
- **Depends on:** PR 6
- **Changes:** Always `Send` `DecgInput` (retrieve-only included). No dual AgriState vs packet entry for DECG. No separate `route_to_tools` name. Weather budget ≥ 6s. `enable_live_feeds=False` skips HTTP; `enable_web=False` does not. Parallel DECG + weather via the same `list[Send]`. Mermaid snapshot updates.

### PR 8 — Remaining tools + TreatmentAction emit + in-memory vision

- **Title:** `feat(langgraph): structured specialist tools and PROPOSED actions`
- **Files:** `tools/{disease,fertilizer,soil,market,schemes,finance,vision,crop_guide}.py`, `nodes.py` dispatch removal
- **Depends on:** PR 7
- **Changes:** Disease tool emits foliar `TreatmentAction` or none. Finance `unavailable`. Government filtered. Vision requires in-memory `image_bytes`. Soil/fertilizer require SHC. Strip streptocycline outbreak prose. Arbiter still no-op on `actions[]` until PR 9 if we keep mutation there — prefer arbiter starts mutating in PR 9.

### PR 9 — Bounded arbiter cycle, actions[] only, replan_count

- **Title:** `feat(langgraph): replan_count cycle with TreatmentAction enforcement`
- **Files:** `arbitration.py`, `constraint.py`, `graph.py` (`route_after_arbiter`, `route_after_solver`), tests
- **Depends on:** PR 8
- **Changes:** Arbiter mutates **only** tool-emitted `actions[]` and returns **changed rows**; `merge_actions` upserts by `action_id` (`_pick_action_status`: terminal wins over PROPOSED; later high-status wins; **never regress to PROPOSED**). `replan_count` max 2. `recursion_limit=25`. Exhausted → `DEGRADED`. No prose parse. No pH/PHI rules without asserted fields; PHI keyword = v1 debt in `extra_metadata`. Compiled mermaid shows cycle. XFails from PR 2 flip to pass.

### PR 10 — Grounding, async parked hook, named streaming, shadow create_task, eval gates

- **Title:** `feat(langgraph): structured grounding, async runner, shadow task, eval gates`
- **Files:** `nodes.py` synthesizer, `generator.py` (`last_meta` → `neural_used`), `response_contract.py` (honor graph `grounded`), `planner.py` (forward options; `create_task` shadow), `main.py` (async route), `graph_tracer.py` (redacted JSONL + structured logs; **no OTel SDK**), `tests/agents/test_agri_graph_golden.py`, `ARCHITECTURE.md` Layer 5 footnote, `GROK_REVIEW_IMPROVEMENT_PLAN.md` LangGraph row
- **Depends on:** PR 9
- **Changes:** Template-interpolation grounding + `structured_numeral_allowlist` / `numerals_grounded` in tests (Decision 11). LLM extra `[0-9०-९]+` stripped or `grounded=false`. `astream_events(v2)` asserts canonical node names. Shadow never awaits. Eval gates as listed. `USE_LANGGRAPH` still default false. **Does not** un-park farmer or touch Node gateway.

### PR 11 (later, explicit, not implied by PR 10) — Chat-gateway un-park

- **Title:** `feat(chat): optional farmer-graph proxy with session resume` (product decision required)
- **Files:** `products/chat/index.js`, deploy env `FARMER_PROXY_ENABLED`, gateway `session_id` / `new_turn` / timeouts
- **Depends on:** PR 10 + product decision to un-park
- **Changes:** Contract: `session_id`, resume vs new turn, `farm_id` hint, `enable_web` vs `enable_live_feeds`, 20s graph cap vs 55s Node abort. **Out of this plan’s serving claims.**

**Not a PR in this plan:** Whisper, TTS, Redis, Neo4j, Postgres, OTel SDK, factory DAG, Gamma→weather_feed, FinanceAgent numbers, blob store.
