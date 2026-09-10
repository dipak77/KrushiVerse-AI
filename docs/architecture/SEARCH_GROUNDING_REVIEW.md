# LangGraph and external search review

Follow-up: [language, frontend and canonical API integration review](../reviews/2026-09-10-language-langgraph-grounding-review.md). It describes subsequent changes, including source excerpts in dedicated metadata/UI rather than appended answer-body links.

Reviewed 2026-09-10 against the local working tree and current official API documentation.

## Verdict

The LangGraph workflow is real: it compiles a `StateGraph`, dispatches specialist
workers with `Send`, merges their state updates, interrupts for clarification,
and runs safety checks before and after synthesis. `/api/query` explicitly enables
it even though the general product configuration defaults `USE_LANGGRAPH` to false.

It is not yet a benchmarked research agent comparable to a leading hosted search
assistant. Its planner is deterministic, the constraint loop revisits agronomic
conflicts rather than doing iterative research, and the production mini-model
path does not actually consume the supplied web context during generation.
Adding a bibliography never establishes that the answer's claims are supported.

This change implements a bounded search acquisition layer and an honest extractive
presentation path. It does not claim to implement semantic claim verification,
full-page crawling, or automatic research-quality assessment.

## Actual request flow after this change

```mermaid
flowchart TD
  A[Authenticated internal API /api/query] --> B[Planner adapter: session and request options]
  B --> C[Runner: identity check and async checkpoint read]
  C --> D[Turn reset and input safety]
  D --> E[Entity extraction and deterministic planner]
  E -->|missing crop or location| F[Clarification interrupt]
  F -->|same session and resume value| E
  E --> G[DECG retrieval]
  E --> H[Specialist tools]
  E --> I[Web search worker]
  E --> J[Image search worker]
  I --> K[Brave then Tavily then limited Wikipedia fallback]
  J --> L[Brave image API]
  G --> M[Join results]
  H --> M
  K --> M
  L --> M
  M --> N[Conflict arbitration and bounded constraint loop]
  N --> O[Safety firewall]
  O --> P[Existing generator plus attributed excerpts and image source links]
  P --> Q[Output guard and response contract]
```

Image search finds external images. Vision analyzes an uploaded image. Their
results and evidence meanings remain separate. No search-result page or image
asset is downloaded by this search service.

## Findings and implemented corrections

| Finding | Previous behavior | Current behavior |
|---|---|---|
| Search relevance | English questions could disappear into generic topic queries or `India` | Original English question is first; at most one topic expansion follows; vernacular requests are preserved |
| Provider coverage | DuckDuckGo Instant Answers and Wikipedia were presented as general web search | Brave indexed web search, Tavily fallback, and explicitly labelled Wikipedia-only capability |
| Explicit search requests | Stable-topic requests for sources could miss the web gate | Search, browse, sources, citations, research, and supported vernacular search signals select web search |
| Image search | No dedicated graph worker | Registered image worker; asset URL, source page, thumbnail, dimensions, unknown license, and metadata scope |
| Async timeout | `to_thread` timeout abandoned a still-running synchronous fetch | Cancellable async HTTP, total search budget, bounded retry, and provider fallback time reservation |
| Query failures | One failure could erase a completed query | Successful query results survive a sibling failure, with partial/error metadata |
| Duplicate evidence | Query results could repeat the same source | Stable source IDs and normalized URL deduplication |
| Source honesty | A title/URL or offline catalog pointer could enter evidence | Require actual retrieved excerpts; reject stubs and malformed/nonpublic literal URLs; legacy RAG conversion filters pointers |
| Cache timestamps | Cached results acquired a new apparent fetch time | Optional bounded cache preserves original fetch time; publication time stays separate; caching disabled by default |
| Citation claims | Footer plus matching numerals could produce `grounded=true` | Search-assisted answers remain unverified; response confidence says references/sources retrieved |
| Search presentation | Generator ignored web context but answer received a sources footer | Actual excerpts appear beside escaped source links; missing search is explicit |
| Checkpoint I/O | Async runner called synchronous checkpoint reads | Async reads and updates, with checkpoint-read failures reported as errors |
| Resume deadline | Resumed tools inherited expired monotonic deadlines | Fresh execution deadline on resume; reject resume without pending work |
| API continuation | `/api/query` did not accept/forward session and resume | Optional `session_id` and `resume` propagate; interrupted responses expose the continuation contract |
| Identity collisions | Replacing colons with underscores collapsed distinct identifiers | Percent encoding preserves distinct tenant, farmer, and session keys |
| Farm continuity | Omitted farm profile replaced saved profile with unknown | Retain saved farm profile when caller does not supply a replacement |
| Weather location | Missing location could silently use Pune | Resolve supported query/farm location or report missing location |
| Market evidence | Local fallback prices labelled `live_api` with a fixed score | Local market references labelled `rag`; missing market data unavailable; fixed confidence removed |
| Vision execution | Image bytes stopped at wrapper and fixed confidence was cited | Forward bytes, crop, query, language; reject no-image analysis; remove fabricated fixed score |
| Image privacy | Bytes in request options were checkpointed | Bytes travel in invocation runtime context, outside checkpoint state |
| Latency | Sum of concurrent node durations was called request latency | Completed runner reports elapsed wall-clock time |

Existing unfinished web-grounding changes were present when this review began;
the implementation builds on those changes rather than discarding them.

## Configuration and API usage

Set secrets in the server environment or deployment secret manager before startup:

```dotenv
BRAVE_SEARCH_API_KEY=your-server-side-key
TAVILY_API_KEY=your-optional-fallback-key
ENABLE_WEB_RAG=true
```

Brave enables web and image search. Tavily enables web fallback. Neither key is
required to start the application. Without keys, only limited Wikipedia lookup
is attempted and image search reports `IMAGE_SEARCH_NOT_CONFIGURED`.
The service singleton reads credentials at startup; restart after changing them.
`enable_web=false` disables both graph search workers.

Example request bodies for the existing internally authenticated `/api/query`:

```json
{"query":"Find recent research sources on cotton drought tolerance","language":"en","farm_id":"your-farm-id","session_id":"research-1","enable_web":true,"use_local_llm":false}
```

```json
{"query":"Show cotton leaf pictures","language":"en","farm_id":"your-farm-id","session_id":"images-1","enable_web":true,"use_local_llm":false}
```

For an interrupted request, reuse the same authenticated identity, farm and session:

```json
{"query":"Cotton","resume":"Cotton","farm_id":"your-farm-id","session_id":"same-session-id","language":"en"}
```

Responses include `web_search`, `images`, `grounding`, `outcome`, `session_id`,
`interrupt`, and `error_code` in addition to the existing answer contract.
Each image's `source_page_url` identifies its attribution page; `image_url`
identifies the asset. `license=null` means reuse rights have not been established.
The answer includes source-page links; a frontend image gallery is not added here.

## What remains before a strong production research system

1. **Claim verification and evidence-aware generation (highest priority).** Add
   structured output containing claims and supporting source IDs. Reject unknown
   IDs; verify support against retrieved passages, flag contradictions, and measure
   citation completeness. Current web responses deliberately report
   `claim_verification=not_performed`. Do not flip that flag based on citation count.
   The current generator ignores `rag_context`; the mini production path receives
   the query, not the complete evidence brief. Integrate a capable evidence-aware
   generation backend or train/evaluate the local model for this contract.

2. **Retrieve full supporting passages where needed.** Search excerpts are index
   summaries. Add a separate audited fetch/extraction service for HTML and PDFs:
   bounded size, redirect validation, public DNS/IP enforcement at each hop,
   content-type checks, immutable content hashes, publication-date provenance, and
   document/passages IDs. The URL checks here validate display references; they
   do not authorize arbitrary server-side fetches or prevent DNS rebinding.

3. **Research planning and ranking.** Split multi-part questions, preserve locality,
   route primary-source searches, rank by relevance/authority/freshness separately,
   merge duplicate/syndicated content, and retry only for an explicit missing claim.
   Current expansion is at most two queries and four displayed results. Freshness
   filters do not prove source publication dates; Wikipedia fallback is not a
   substitute for current prices or current policy. The agronomic replan loop is
   not a research loop.

4. **Production persistence and session coordination.** The default compiled graph
   still uses process-local MemorySaver. Deploy a lifecycle-managed persistent
   checkpointer, usually Postgres for multiple workers, with migrations, retention,
   tenant authorization, and a per-session concurrency policy. SQLite close/reopen
   resume is tested here but the server is not switched to SQLite automatically.
   Forward authenticated identity from the gateway rather than trusting arbitrary
   farm/session IDs. IDs containing colons/percent signs need a checkpoint migration
   because the collision fix intentionally changes their encoding.

5. **Finish non-search concurrency hardening.** Some legacy tools still use
   `asyncio.to_thread`; timing out their await cannot stop synchronous work. The
   synthesizer singleton still has shared `last_meta`, and an explicit neural run
   can block a worker after cancellation. Use per-request metadata and isolated
   cancellable inference workers. The sync planner's bridge from a running event
   loop also needs review before using it inside async handlers; prefer its async
   entry point. Rules based on substring matching can misclassify queries.

6. **Image quality and client experience.** Add image cards with source attribution,
   explicit license metadata where provided, loading/error states, and measured
   relevance. Image URLs are references; there is no reverse-image search or
   diagnosis from search matches. The JSON query API remains filename-only for
   uploads; an authorized upload/asset-reference contract is still needed to reach
   the byte-based vision entry point from that endpoint.

7. **Evaluation and operations.** Add multilingual golden queries and adversarial
   evidence sets: missing sources, stale prices, contradictory advisories, irrelevant
   images, injection attempts, provider 429/5xx, cancellation and no-network cases.
   Measure retrieval recall, claim support, citation precision/completeness,
   abstention accuracy, p50/p95 latency, and cost per answer. Add provider concurrency
   limits, cost quotas, backoff/circuit breakers and opt-in result caching consistent
   with the selected provider plan. No quality or latency benchmark is claimed here.

`parallel_search_agent.py` is also a legacy prompt builder, despite its “Google”
and “smart thinker” wording. Its provider now shares the upgraded sync facade,
but constructing a prompt is not evidence that a model performs research.

## Verification and limits

The initial agent suite had 52 passes and one weather grounding failure. The new
tests exercise real compiled LangGraph execution and SQLite persistence; external
providers are simulated with `httpx.MockTransport` for deterministic contracts.
The final broader run passed **101 tests** with five warnings in 29.22 seconds,
covering agent, RAG, response contract, vision and inference API behavior. The
new regressions also check that uploaded image bytes reach a graph worker without
appearing in the checkpoint snapshot, and that unverified references do not display
supported confidence.

The repository venv launcher points at a removed Python 3.12 installation. Tests
were run using the bundled Python 3.12.14 runtime with the existing venv packages
on `PYTHONPATH`; no dependency reinstall was needed. Installed LangGraph was 1.2.11.

Neither Brave nor Tavily credentials were present in this process. A live keyless
Wikipedia smoke request returned no results due to a network failure. Consequently
paid-provider live integration, live result quality, production deployment and load
behavior remain unverified. No fabricated success result replaces those checks.

## Research and official references

The design distinguishes retrieval from verified attribution, following the
evaluation problem discussed in [ALCE: Enabling Large Language Models to Generate
Text with Citations](https://aclanthology.org/2023.emnlp-main.398/). Citation quality
needs an evaluation of support and completeness, not just the presence of links.

Provider request/response contracts follow [Brave web search documentation](https://api-dashboard.search.brave.com/app/documentation/web-search/get-started),
[Brave image search documentation](https://api-dashboard.search.brave.com/app/documentation/image-search/get-started),
and [Tavily Search API](https://docs.tavily.com/documentation/api-reference/endpoint/search).

Checkpoint, resume and ephemeral context design references:
[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence),
[interrupt/resume](https://docs.langchain.com/oss/python/langgraph/interrupts), and
[runtime context](https://reference.langchain.com/python/langgraph/runtime/Runtime).
