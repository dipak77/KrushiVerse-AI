# Language, LangGraph and search integration review

Reviewed on 10 September 2026 against the local checkout beginning at `de2a2ed4`, including the recent frontend, inference, response formatting and citation reranking changes. This review includes tested corrections. It does not certify the deployed services or model accuracy.

The code contains a real compiled LangGraph, specialist dispatch, retrieval, interrupts and checkpoints. Several product boundaries bypassed or misrepresented that execution. The Marathi-only symptom has multiple software causes; changing a prompt alone would not fix it.

## Confirmed findings and corrections

| Priority | Previous behavior | Correction |
|---|---|---|
| P1 | `mini_bridge._run_production_18m` accepted the language but dropped it when calling `apply_product_route`. Generator calls fell back to Marathi. | Language now travels through bridge, product router, weather integration and generator. Tests capture actual model-call arguments. |
| P1 | The refiner could rewrite English/Hindi into Marathi cards. English templates preferred Marathi fields; Hindi footers and advisory labels contained Marathi. | English/Hindi bypass the Marathi formatter and select language-specific tool fields. Obvious wrong-language neural output is rejected using a heuristic. This is not a fluency guarantee. |
| P1 | Left truncation could delete the language instruction. Search context was appended to the query as only its first 300 characters. | Evidence is a separate generator argument. Token budgeting preserves instructions and the current question before allocating remaining space to evidence. The approximately 900-token input budget remains a research limitation. |
| P1 | Gateway language detection could override explicit user selection. Frontend romanized detection matched substrings such as `hai` in `chain`. New settings defaulted to Marathi. | Explicit selection wins; romanized detection uses words. New clients default to Auto. Existing saved Marathi preferences remain unchanged. |
| P1 | Browser session IDs and clarification replies did not reach the graph. The full farmer endpoint discarded continuation fields and could use the legacy planner. | Browser sends `session_id`, and `resume` after an interrupted response. Both canonical `/api/query` handlers now explicitly invoke LangGraph. Gateway and saved sessions retain outcomes, including degraded results. |
| P1 | Gateway requests hardcoded web search and local generation on. Static cards or ordinary inference could consume explicit research requests. | Disabled controls are forwarded. Research, citation, freshness, image and resume requests select the graph path; missing graph execution produces explicit unavailability. |
| P1 | A static variety/drought fallback could present specific research findings without supporting evidence. | The graph fallback requests evidence and exposes retrieved excerpts through the references panel instead of manufacturing findings. Legacy standalone templates elsewhere need separate evaluation. |
| P1 | Citation reranking discarded IDs/excerpts/fetch times. Gateway normalization invented ICAR URLs/publishers from missing data or a premium label. UI labeled every citation verified. | Provenance survives normalization. No manufactured source URLs/publishers. UI says “Sources & references.” Citations alone no longer establish default grounding or a fabricated 95% score. |
| P1 | Image-search page URLs were treated as image assets and assigned diagnostic stages. | Separate search gallery: `image_url` is the image, `url` is the source page. No diagnosis, stage or reuse license is inferred. Unsafe protocols are rejected. |
| P2 | Empty reasoning was filled with a fabricated ICAR-checking narrative. Model flags were missing or stale across turns. | No invented reasoning text. UI exposes execution metadata and search status. Neural flags follow actual generation metadata; template synthesis resets stale metadata. |
| P2 | English weather/error paths contained Marathi; missing weather could display Pune or imply live data. | Localized response paths, explicit missing-location/data states, no default Pune display or invented zero rainfall. Place names/source excerpts can retain their original spelling. |
| P2 | Graph wrappers allowed 120 seconds while gateway requests time out at 55 seconds. | Wrapper default is 45 seconds. This bounds waiting; it does not forcibly stop synchronous model computation. |

## Current flow

```mermaid
flowchart TD
  A[Browser: language, controls, session, optional resume] --> B[Authenticated Node gateway]
  B --> C{Route}
  C -->|greeting, ordinary weather, eligible local card| D[Fast path]
  C -->|research, sources, freshness, image search, resume| E[Farmer /api/query]
  C -->|other advisory| E
  E --> F[Compiled LangGraph]
  F --> G[Normalize and plan]
  G -->|missing required context| H[Checkpoint and interrupt]
  H -->|same session plus resume| F
  G --> I[Local retrieval and specialist tools]
  G --> J[Bounded web or image search when enabled]
  I --> K[Join, arbitration, safety, synthesis, output guard]
  J --> K
  K --> L[Response contract: answer, provenance, outcome, execution metadata]
  D --> M[Frontend renderer]
  L --> M
```

Fast paths remain intentional. A response alone does not prove graph execution, neural generation or external retrieval. Inspect `trace`, `outcome`, `web_search`, `grounding` and source records. Uploaded-image analysis is a separate vision path with heuristic fallbacks; it is not image search or a confirmed crop diagnosis.

The internal planner still has a `USE_LANGGRAPH` setting for other callers. Both full and slim canonical `/api/query` handlers now explicitly select the graph. This changes the full endpoint's previous default and must be included in rollout testing. Its compatibility `knowledge_layer` identifies actual DECG retrieval rather than claiming the legacy retrieval engine ran.

## Remaining production requirements

1. **Persistent, distributed conversations.** `get_agri_graph_app()` defaults to process-local `MemorySaver`. Restarting or routing the next request to another instance can lose a pending interrupt. A SQLite helper exists but is not injected into the default endpoint lifecycle. Add lifecycle-managed durable storage, migrations, tenant ownership enforcement and serialization/idempotency for concurrent turns in one session. Test interrupt → terminate instance → resume elsewhere. Browser session wiring alone does not solve this.
2. **Claim verification.** Search evidence consists of index excerpts, not independently validated full pages. Web-assisted output remains `claim_verification=not_performed` and `grounded=false`. Local numeral matching is also only a heuristic. Add bounded page extraction with redirect/DNS/size controls, passage IDs and publication dates; associate important claims with supporting passages and reject unsupported claims. Domain reputation or a matching number is not entailment.
3. **Multilingual model evaluation.** An 18M model and a small input budget cannot be assumed equivalent to leading research assistants. Test the deployed checkpoint on expert-reviewed English/Hindi/Marathi questions, cross-language requests, conflicts, missing evidence and unsafe agronomic questions. Measure language adherence, supported-claim rate, citation precision, fallback rate, latency and cost. Select a stronger multilingual synthesis model based on those measurements. Keep deterministic tools for numerical decisions.
4. **Live providers and configuration.** Verify `FARMER_API_URL`, `FARMER_PROXY_ENABLED`, internal authentication and network access. `BRAVE_SEARCH_API_KEY` enables the current general web/image provider. `TAVILY_API_KEY` enables text fallback. Without these keys, text search is limited to Wikipedia; image search requires Brave in this implementation. Fixture tests do not prove provider access, quotas, freshness or relevance in deployment.
5. **Cancellation and load.** Propagate deadlines through queues, bound active generations and verify disconnect/429/timeout behavior under load. Timing out an await does not stop an already running synchronous model operation. Measure actual p50/p95 latency and per-request cost.
6. **Remaining content coverage.** Audit standalone/static cards and heuristic vision confidence separately. The current title-keyword citation filters can exclude useful cross-language or multidisciplinary papers; replace them with evaluated passage relevance while preserving claims' citation IDs. Complete translations of domain records. Missing English/Hindi data now produces an honest limitation rather than a Marathi dump.
7. **Service boundary.** Keep the full farmer service behind the intended authenticated gateway/network boundary. Unlike the slim handler, the full query handler itself does not check the same internal key. Verify deployment isolation before public exposure.

## Rollout checks

For existing browsers, open Settings → Language and select **Auto**, **English**, **Hindi** or **Marathi**. Stored Marathi still explicitly requests Marathi, even when a question is English. It is impossible to distinguish the old default from a deliberate preference, so this change does not silently overwrite it.

For each language, verify browser request → generator argument → returned language → answer/modules/safety text. Repeat with query language different from response language. Source titles and excerpts remain source material and may use their original language.

Exercise clarification/resume, two sessions with different farms, restart and cross-instance routing. Test both controls disabled independently, provider failure, no results, image-only search, malformed URLs and missing graph execution. Review actual source passages before grading factual correctness.

## Validation

Regression tests cover graph execution with external/model IO stubbed, model-call language/evidence arguments, prompt truncation, English clarification/resume, localized templates, source provenance, request controls, image contracts and canonical API boundaries. Frontend component tests verify image `src` versus source `href`, unsafe links, Auto defaults and language detection. TypeScript and the production Vite build pass.

Final validation covered 164 unique Python tests: the final combined sweep passed 163, and one test's overly specific English wording assertion was corrected; that clarification/resume test then passed on its focused rerun. All 134 gateway tests and all 3 frontend component tests passed. TypeScript reported no errors.

The build refreshes tracked Firebase Hosting assets; nothing was deployed. Existing Vite warnings remain for the Firebase initialization script and a main bundle above 500 kB. Tests do not establish deployed-model fluency, live-provider success, persistent cross-instance continuation or end-to-end production availability.

## Primary documentation consulted

- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts): checkpoint identity and `Command(resume=...)` underpin continuation.
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence): persistence depends on the configured checkpoint backend.
- [Tavily search API](https://docs.tavily.com/documentation/api-reference/endpoint/search): indexed results, extracted content and image descriptions are distinct outputs. The present Tavily adapter supplies text fallback, not image search.

These sources support engineering design, not the application's crop advice. No “100% accurate” or “flagship production ready” claim follows from a passing local suite.
