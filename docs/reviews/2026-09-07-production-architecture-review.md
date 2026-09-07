# KrushiVerse-AI: architecture, chat, acquisition, and learning review

Review date: 7 September 2026. Scope: the current local checkout, deployment configuration, selected executable tests, and isolated defect reproductions. This is a code review, not a certification of the running cloud deployment. Cloud IAM, live traffic, current model accuracy, actual provider credentials, mobile rendering, and disaster recovery were not exercised. Production code was not changed.

## 1. Assessment

The project has useful building blocks: a product/factory/serving separation, a multilingual React client, authenticated Node routes, owner-scoped session paths, transactional daily quota reservations, grounded-answer schemas, conservative heuristic-vision messaging, a checkpoint loader that rejects incompatible tensors, and a factory DAG with retry and promotion controls.

It is not yet ready for unattended production learning or a claim of frontier model quality. The highest risks are correctness and evidence: chat state can be lost or mixed across account transitions; acquisition can report templates as live; pretraining and SFT can use different token vocabularies; negative feedback can reinforce bad answers; and release gates can accept structural checks as sufficient quality evidence.

My recommendation is to build an excellent, narrowly evaluated agricultural assistant first. Preserve the small model as an experiment or a future specialist. Benchmark a stronger instruction model behind the same evidence and safety contract before choosing the production generator. The repository contains no evidence sufficient to claim that the 18M model matches frontier general reasoning or multilingual agricultural competence. More agents and more synthetic rows do not establish that quality.

| Area | What exists | Readiness judgment |
|---|---|---|
| Public chat | React/Vite, Firebase Auth, Node API, curated cards, weather, optional inference | Repairable pilot foundation; state and contract fixes required |
| Evidence and retrieval | Several independent retrieval implementations, citations and safety structures | Fragmented; the richer architecture is not the canonical public request flow |
| Acquisition | Registered sources, raw manifests, static institutional content, one API-backed provider, staging | Partial ingestion tooling; not a reliable live discovery system |
| Model training | Real pretraining and assistant-label SFT, checkpoints, resume logic | Tokenizer, isolation, dataset splits, and evaluation need correction |
| Autonomous learning | Local feedback JSONL, delta building, continuous SFT, compare/gate/promote workers | Unsafe to enable automatic promotion as currently implemented |
| Operations | CI, containers, release scripts, health routes, some logs | Local checks help; capacity, recovery, deployment lineage, and live SLOs remain unproven |

## 2. The architecture that actually answers a farmer

The Hosting configuration rewrites chat API calls to `krushi-api-node`. The documented public product is `products/chat`; `products/farmer` is a parked/future surface. The README's older `app/` architecture should not be used as a map of the live request path.

```mermaid
flowchart TD
    U[React chat: products/chat/web] --> H[Firebase Hosting]
    H --> N[Node API: products/chat/index.js]
    U --> A[Firebase Auth]
    N --> F[Firestore sessions and quota]
    N --> C[Identity, schemes, market guidance and skill cards]
    N --> W[Open-Meteo weather]
    N --> V[Photo features and heuristic advisory]
    N -. optional farmer proxy .-> P[products/farmer FastAPI]
    N --> I[Optional slow path: serve/infer/app.py]
    I --> M[Standalone 18M generator]
    G[core/gateway/decg] -. separate retrieval implementation .-> P
    D[factory DAG and training] --> R[Local registry and artifacts]
    R -. release/upload configuration .-> I
```

The dashed DECG connection describes an available integration boundary, not proof that every farmer route uses it. The Node slow path sends a query/history payload to the slim inference service; it does not send a retrieved evidence bundle. `AgriChatService` generates first and retrieves afterward. DECG's dense search and reranker are lexical heuristics in the implementation reviewed. There are other richer retrieval implementations in the farmer product, but their existence alone does not make public chat an end-to-end grounded RAG system.

Keep one repository and the existing ownership lanes. Split responsibilities inside those lanes, not into a large set of microservices. Enforce allowed imports and deployment contents in CI. Retire duplicate routes and competing registries before doing folder renames.

## 3. Confirmed findings, ranked for implementation

P1 means fix before broad rollout or before enabling the affected training/release path. P2 means a material reliability or quality gap. Conditional and parked-path defects are explicitly identified; this review does not claim every defect is currently exposed in cloud production.

### F01 — P1: pretraining cannot find the canonical tokenizer

**Evidence:** `core/models/corpus.py:311` searches `mini/tokenizer/...` and an artifact fallback; `factory/sft_18M_pro.py:38` uses `core/tokenizer/v3-8k-gold/tok_8k_unigram.model`. In this checkout `_resolve_sp_model()` returns `None` while the canonical tokenizer exists. Pretraining therefore builds a word vocabulary; SFT uses SentencePiece. Matching vocabulary size does not make token IDs equivalent.

**Impact:** a later SFT stage can interpret pretrained embedding rows as different tokens. Existing historical weights cannot be declared corrupt from this alone; their actual training tokenizer lineage must be audited.

**Fix:** one resolver and immutable tokenizer digest shared by pretrain, SFT, eval, and inference. Require matching tokenizer and architecture hashes in checkpoint metadata. Disable automatic word-tokenizer fallback in production jobs. Audit existing weights before resuming them.

**Acceptance:** a fresh environment resolves the same tokenizer in all four stages; missing or mismatched artifacts fail before any optimizer step. A Marathi/Hindi/English token round trip and token-ID consistency test passes.

### F02 — P1: successful cloud session loading does not update state

**Evidence:** `products/chat/web/src/App.tsx:212` fetches cloud sessions, computes `merged`, `final`, and `next`, then calls `setCur`; that success branch never calls `setSessions(next)`. The error/offline branch does.

**Impact:** a new device can fail to display cloud history; switching users can retain the previously displayed session map after the user identity has changed. The `cancelled` flag only tracks effect teardown, not successive authentication events.

**Fix:** clear/switch account state immediately, use an authentication epoch and UID check after every await, and atomically apply session map plus current-session ID.

**Acceptance:** clean-browser login restores history; A-to-B account switching under delayed/reordered fetches never displays A's history for B.

### F03 — P1: crop context is omitted from answer cache keys

**Evidence:** `products/chat/index.js:869` supplies `crop_id`, `crop_stage`, and `target_pest` to `chatCacheKey`; the allowlist in `products/chat/lib/p1_chat.js:77` omits these fields. A direct probe produces identical keys for different crops/stages/pests with the same text and other context.

**Impact:** an authenticated caller using structured crop context can receive the previous answer after changing that context. The current UI mainly relies on text, which limits the trigger; API clients can supply the fields today.

**Fix:** key by a typed canonical context, UID/privacy scope, locale, geography, source freshness class, and knowledge/model/policy versions. Do not truncate distinct accepted queries into the same cache identity. The current helper truncates queries at 2,000 characters while Node accepts longer requests.

**Acceptance:** changing any answer-affecting context changes the key; expired live evidence cannot be replayed through the answer cache.

### F04 — P1: low-rated answers become positive SFT targets

**Evidence:** `factory/learning/delta.py:118` copies the original answer for rating <=2 when no correction exists. The normal SFT loader trains that answer with positive likelihood. The isolated probe confirms a rating-1 answer is emitted as `feedback_low_rating`.

**Impact:** training can reinforce the exact behavior the farmer rejected. Corrections are also accepted without authenticated reviewer status; mentioning safety words is not expert verification.

**Fix:** low ratings create investigation tasks and rejected examples. Only evidence-backed, reviewed answers become SFT targets. Preference training requires an actual validated chosen/rejected pair; never infer the preferred answer from a thumbs-down alone.

**Acceptance:** negative-only feedback produces no positive SFT target; unreviewed corrections remain quarantined; reviewer identity, source evidence, consent and lineage survive export.

### F05 — P1: feedback is consumed even when it was not admitted

**Evidence:** `factory/learning/delta.py:164` deduplicates/caps rows after collecting all `used_ids`; line 173 marks those IDs used before checking `min_rows`. A probe with two inputs, `max_rows=1`, `min_rows=5` writes one row, returns `ok=false`, and marks both inputs used. `factory/learning/feedback.py:101` rewrites a shared JSONL file without an atomic transaction covering concurrent appends.

**Impact:** rejected runs and truncated batches silently lose training opportunities; concurrent harvest and marking can lose feedback records.

**Fix:** append-only feedback records plus a transactional admission table keyed by feedback ID and dataset version. Mark only admitted rows after successful dataset commit; track admitted, trained, evaluated, and released separately.

**Acceptance:** crash/retry/cap/dedup tests preserve unconsumed events and do not admit an event twice unintentionally.

### F06 — P1: optional LoRA training uses random tokens

**Evidence:** `factory/workers/continuous_sft_worker.py:195` returns `torch.randint(0, 100, (64,))`; loaded feedback text is never tokenized for this dataset. It can report success if PEFT/model APIs happen to be compatible. It caps training at 50 steps but reports the requested step count.

**Exposure:** the continuous template currently sets `prefer_lora=false`; the worker's default is true. This is a latent defect, not evidence that deployed weights were trained by this branch.

**Fix:** remove the placeholder from executable training. Use the canonical tokenizer, actual rows, assistant masks, supported adapter targets, and an explicitly tested adapter/base export contract. Record optimizer steps actually completed.

**Acceptance:** two distinct examples yield different text-derived token sequences; a small supervised overfit test works; save/reload/merge preserves outputs; incompatible PEFT integration fails explicitly.

### F07 — P1: release decisions are not bound to evaluated candidates

**Evidence:** `factory/TASK_DAG.template.continuous.json` uses `run_neural=false` and `require_eval=false`. `factory/learning/nonregression.py:113` compares gold answers with themselves and marks structural probes passed. `factory/learning/compare.py:136` can skip neural-load errors while retaining a promotable result. `factory/learning/policy.py:82` can read a global latest comparison without verifying candidate hash, candidate version, age, dataset or run ID. A probe passes policy for version 9.9.9 using a comparison for 1.0.0 dated 2020. `GateWorker` with `require_eval=true` checks file existence, not its metrics or lineage.

**Exposure:** `auto_promote=false` in the checked-in continuous template is a valuable protection. Do not turn it on until this is fixed. The policy's configurable `min_compare_probe_pass_rate` and `min_sft_bytes` are not actually applied by that policy function.

**Fix:** distinguish `structural_pass` from `quality_pass`. A release report must include candidate/base full hashes, tokenizer/config/data/eval hashes, evaluator version, run ID, measured slices, and expiry. Missing execution, skipped neural evaluation, stale reports, or lineage mismatch means hold. Compare production and candidate on the same frozen cases.

**Acceptance:** structural-only, wrong-candidate, failed, stale, and missing reports cannot promote. A bad candidate must fail even if unrelated reports are green.

### F08 — P1: candidate training overwrites a shared SFT checkpoint

**Evidence:** `ContinuousSftWorker` constructs the normal `SFTTrainer18MPro` at line 77. That trainer writes `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`; only afterward does the continuous worker copy it to its candidate folder. The checked-in production registry references that shared SFT path. Workers also consume shared `DELTA_LATEST.json` and comparison files despite run-local DAG state.

**Impact:** a candidate job can mutate the local production source before promotion, and overlapping runs can consume each other's artifacts. This does not by itself update the already downloaded Cloud Run model.

**Fix:** require explicit immutable base reference, dataset manifest, and run output directory on every worker. Production references immutable versioned objects. Promotion changes only a pointer after checks; trainers never write a production path.

**Acceptance:** concurrent candidate runs write disjoint artifacts; production bytes/hash stay constant; killing one run cannot change another run's selected delta or report.

### F09 — P1: discovery claims live IMD data while returning fixed text

**Evidence:** `core/lake/providers/imd_agromet.py:41` unconditionally builds a forecast-like advisory about the next 48 hours. No request is made. `ICARProvider` returns in-code entries. `autonomous_discovery.py:335` treats any nonempty provider response as `live_fetched=true`, then reports `verified_providers`.

**Impact:** acquisition metrics cannot distinguish retrieval from templates; current timestamps can make unverified material appear newly sourced. The staging writer still marks documents synthetic, which prevents treating this as proof that these templates currently reach farmer answers.

**Fix:** each record needs an explicit acquisition mode (`live_api`, `published_document`, `curated_static`, `synthetic`), publication/effective/fetch times, source object/hash, exact URL and review status. A template must never invent a dated forecast or gain authority from a provider class name.

**Acceptance:** disable network and live counts remain zero; provider failure returns unavailable or dated cached evidence; static guidance remains clearly labeled.

### F10 — P1: acquisition drops updated and multiple-source records

**Evidence:** `autonomous_discovery.py:457` identifies files only as crop + pest/topic; line 474 writes only if absent. Subsequent content is hashed/marked seen although the file is unchanged. All mandi records for a crop share `mandi_price`. Source URL is not preserved in the generated document; all generated entries are marked synthetic. A two-bulletin probe retains only the first text.

**Impact:** refreshed advisories can be discarded, multiple markets collide, and fetched evidence loses its identity. There is no automatic path here from source record to a faithful verified document version.

**Fix:** immutable raw objects and versioned document IDs derived from provider/source identity, with a separate entity/topic index. Use source record IDs plus market/commodity/variety/date for prices. Commit record, provenance, and dedup state together; supersede earlier versions without deleting history.

**Acceptance:** two markets remain two records; a revised bulletin produces a new version; exact retry is idempotent; lineage reaches original source bytes.

### F11 — P1: frontend/backend inference contract mismatch

**Evidence:** Node at `products/chat/index.js:1091` sends false unless `req.body.force_neural === true`. Slim inference defines `force_neural: Literal[True]` at `serve/infer/app.py:104`; false fails validation. The browser defaults the setting to true, so the common UI default masks the mismatch; alternate clients and a disabled setting can reach it.

**Fix:** define one service contract. Since the slim service is neural-only, Node should send true after routing to it, or remove that flag from its request entirely. Model selection belongs to the trusted router. Also carry requested response language explicitly through the inference boundary.

**Acceptance:** a Node-to-ASGI contract test covers omitted/true/false client options, normal agricultural slow paths, forced inference and error mapping.

### F12 — P1, parked service: rejected chemical answer is restored

**Evidence:** `products/farmer/services/agri_chat_service.py:84` builds a safer response after detecting an ungrounded chemical. At line 101 `answer_text` is reassigned from `neural['answer']`, restoring the rejected text. Retrieval occurs after generation, so it cannot ground the original generation.

**Fix:** retrieve before generation, then validate the final answer object and return that same object. Apply a typed claim/evidence policy, including quantities and units, rather than chemical-name presence alone.

**Acceptance:** a mocked ungrounded chemical answer never appears in `answer`, `neural_answer`, serialized modules, or a cached response. Cover the parked service before enabling its public proxy.

### F13 — P2: session persistence loses errors, images, timestamps and titles

**Evidence:** two GET `/api/sessions` handlers exist at `products/chat/index.js:1359` and 1561. The first responds, making the richer second handler unreachable. `sanitizeSessionMessages` maps `error` to `user` and removes retry/image/timestamp fields. Browser saves send no title. The direct Node probe confirms an error becomes a user message with only its content and ID. Array-only cloud reads also receive an artificial `Date.now()` in the client.

**Fix:** one versioned session schema, stable message IDs, timestamps, revision and title; error turns remain errors. Store media separately with owner-bound references. Migrate legacy shapes explicitly.

**Acceptance:** save/load round trips preserve supported fields; device B sees renamed titles and media references; an error is never shown as the farmer's own words.

### F14 — P1/P2: async sends and saves can outlive logout or deletion

**Evidence:** `sendSeqRef` only increments when sending; logout, delete and clear-all do not invalidate it. A late answer uses the captured session or `updatedSess` fallback and can recreate a deleted session. The cloud save queue in `web/src/lib/api.ts:184` debounces start times but does not serialize requests or cancel saves on deletion. It captures authentication headers before the timer. The auth callback's cancellation flag does not distinguish users.

**Fix:** UID/session/epoch-bound request state, AbortController cancellation, per-session serialized writes with revisions, and server-side deletion tombstones. Ignore any stale success/error/finally transition. Logout must clear active state and pending work for that account.

**Acceptance:** delayed response after delete cannot resurrect history; delayed A login response after B login cannot replace B's state; two reordered saves retain the latest revision.

### F15 — P2: photo retry drops the image; auth errors can look successful

**Evidence:** `MessageList` supports `onSend(q, image)`, but `App.tsx:836` forwards only `q`. `api.ts:169` substitutes local vision output for all image-request failures except HTTP 400, including 401/403/429. Cloud persistence also strips the image/retry fields.

**Fix:** forward the image/media reference and preserve retry context. Authentication, quota, validation, and network errors need distinct states. If offline guidance is provided, the failed upload must remain visible and guidance must explicitly state that no server diagnosis completed.

**Acceptance:** retry resends the same photo once; expired credentials lead to reauthentication; rate limits cannot be displayed as completed server analysis.

### F16 — P2: validation data and training examples overlap by construction

**Evidence:** `core/models/corpus.py:346` packs the entire token stream before random block splitting, allowing fragments of the same source document to appear in both partitions. Delta building and `compare.py`/`nonregression.py` use the same `sft_instruct_gapmix.jsonl`; the continuous template samples 50 gold rows into training and evaluates the first few from that same file. BOS/EOS separators do not enforce cross-document attention isolation.

**Fix:** assign document/source-family/near-duplicate-group splits before chunking and tokenization; keep a protected temporal and farm-level holdout. Training replay is a different dataset from release evaluation. Record contamination checks in each manifest.

**Acceptance:** no source or duplicate family overlaps the holdout; eval queries/answers and translated variants cannot enter SFT; all evals are tagged with snapshot hashes.

### F17 — P2: SFT memory adaptation changes a variable, not the batch

**Evidence:** `factory/sft_18M_pro.py:293` creates the DataLoader once; VRAM pressure subsequently halves `batch_size` but does not rebuild the loader or split its actual tensors. Throughput logging then uses the reduced variable. This is not an effective OOM mitigation.

**Fix:** implement real microbatch splitting and accumulation, bounded OOM retries, correct step accounting and finite-loss checks. Select a validation-best checkpoint rather than assuming the last step is best. Persist optimizer/scaler/RNG/sampler state where reproducible resume is required.

**Acceptance:** injected OOM reduces actual allocation, preserves intended effective batch, and reports measured work accurately.

### F18 — P2: progress and model confidence are overstated

**Evidence:** `ThinkingBar.tsx` cycles every 1.8 seconds through retrieval, diagnostics and dosage calculations independent of backend events. Node vision logs hard-code 22 ms. Vision can use a fixed confidence 0.585 and a per-crop severity template when measured features are absent. DECG methods named dense search and cross-encoder reranking use lexical overlap.

**Fix:** generic waiting state until actual stage events exist. Separate image usability, detected lesion coverage, diagnosis confidence, and evidence status. Return unknown for unmeasured severity. Label retrieval backend capabilities honestly and use elapsed timings.

**Acceptance:** a weather or failed request never displays an invented dosage calculation; unavailable CV never emits measured-looking severity; telemetry distinguishes measured, estimated and unavailable values.

## 4. Target architecture and boundaries

```mermaid
flowchart LR
    UI[React chat and farm context] --> API[Authenticated Node API]
    API --> CHAT[Chat orchestrator]
    CHAT --> E[Evidence retrieval service]
    CHAT --> T[Approved live tools and calculators]
    E --> IDX[Versioned lexical and vector index]
    E --> KG[Evidence-backed relationships]
    CHAT --> GEN[Generator adapter]
    GEN --> CHECK[Final claim and safety validation]
    CHECK --> OUT[Typed answer and citations]
    OUT --> UI
    API --> DB[Firestore conversations and feedback]
    DB --> Q[Consent-filtered learning queue]
    SRC[Registered sources] --> RAW[Immutable raw object storage]
    RAW --> VALID[Parse, deduplicate, validate, review]
    VALID --> IDX
    VALID --> DATA[Immutable training snapshot]
    Q --> REVIEW[Failure triage and expert correction]
    REVIEW --> DATA
    DATA --> TRAIN[Isolated candidate training]
    TRAIN --> EVAL[Frozen evaluation and shadow comparison]
    EVAL --> REG[Release manifest and canary pointer]
    REG --> GEN
```

Start with React + Node, one Python evidence/inference boundary if needed, Firestore for existing transactional product state, object storage for data/models/media, and one retrieval store. Keep relational graph facts in the chosen store initially. Add a separate graph database only when measured multi-hop retrieval benefits justify its operating cost. Do not deploy Qdrant, Neo4j, OpenSearch and PostgreSQL together just to match the aspirational diagram.

Inside Node, separate authentication/quota, sessions, chat routing, media, provider clients, response contracts and telemetry. Replace numbered `p0/p1/p2` ownership with domain names gradually. Inside the factory, retain one orchestrator and one model registry. `core/models/safe_retrain.py` has useful review/replay concepts, but it is a separate path from the canonical continuous worker and does not automatically protect it.

Define three core contracts:

* **Turn:** user/session/turn IDs, parent revision, idempotency key, locale, crop/stage/district context, media references, requested capabilities, timeout budget and consent scope.
* **Evidence:** source ID, immutable document version/hash, publisher, exact URL, page/section/span, source language, publication/effective/retrieval dates, geographic scope, license/reuse status, review status and expiry.
* **Answer:** status (`answered`, `needs_context`, `insufficient_evidence`, `temporarily_unavailable`), short recommendation, actions, claim-to-evidence links, limitations, source timestamps, follow-up question, trace ID and version bundle.

Server authorization is mandatory at every tool boundary. Retrieved text is untrusted data and cannot grant permissions or select arbitrary network destinations. Regex prompt filters are useful signals but do not provide an isolation boundary. OWASP's prompt-injection guidance supports layered controls; use allowlisted tools, schema validation and least privilege around the model. [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

## 5. Chat experience and frontend design

The existing component split, multilingual copy, image compression, list virtualization and accessibility helpers are worth keeping. Visual refinement should support field use, especially inexpensive Android phones, bright daylight, interrupted connectivity and mixed Marathi/Hindi/English input. These are code-informed recommendations; a rendered mobile usability review is still needed.

1. Make each answer start with one useful action and one clearly stated uncertainty. Put detailed evidence and longer explanations behind expansion controls. Avoid a wall of decorative modules, repeated headings and technical product labels.
2. Maintain editable crop, stage and district chips outside the raw transcript. Ask the single most consequential missing question before specific advice. Distinguish farmer-confirmed context from inferred context; expire old seasonal context.
3. Replace timer-driven reasoning animation with real states: uploading, retrieving sources, checking weather, answer ready, or unavailable. SSE can deliver actual progress and a validated final answer. Do not stream unvalidated hazardous recommendations and retract them afterward.
4. Use an explicit turn state machine: draft → uploading → sending → answering → delivered/failed/cancelled. Add stop/cancel; retries reuse an idempotency key. Do not silently truncate long questions before validating them.
5. Store transcripts and media references in IndexedDB for resilient local history; use object storage for images. A bounded outbox with acknowledgements/revisions is preferable to repeated whole-session localStorage serialization. Keep drafts per account/session and actually persist them before saying they are saved.
6. Photo flow: capture whole plant, affected part and underside; reject unreadable media; separate crop identification from disease differential and uncertainty. Feature extraction is not disease diagnosis. Provide text-only guidance when coverage is unknown.
7. Voice: show/edit the transcript before submission, preserve quantities and units, provide a text fallback when a Marathi voice is unavailable, and evaluate errors on local accents and noisy farm audio. Audio consent must be separate from training consent.
8. Add useful feedback on each response: wrong crop, outdated data, unclear language, incorrect advice, and optional expert correction. Show a clear distinction between local history, cloud history and use for model improvement.
9. Verify 360 px layouts, keyboard navigation, focus restoration, touch targets, screen readers, zoom and reduced-motion preferences. Evaluate a light/high-contrast mode outdoors. Remove implementation phrases such as “Blob safe” from product controls.

## 6. Discovery and acquisition: production design

Acquisition should optimize useful, verified coverage rather than row count. Define a coverage matrix over crop × stage × problem × district/agroclimatic zone × season × language × evidence age. Rank gaps using frequency, farmer impact, unresolved rate, freshness and confidence in the gap signal. Distinguish missing data from failed retrieval or wrong routing; more crawling will not repair those latter defects.

| Source class | Acquisition approach | Required validation and freshness |
|---|---|---|
| ICAR/SAU/KVK publications | Registered institution feeds/sitemaps/publication pages; controlled PDF/HTML fetch; reviewer triage | Exact publication/version/page; reuse permission; crop/region applicability; superseded guidance tracking |
| IMD advisories | Discover actual state/district bulletin pages and retain original bulletins | District, issue time, validity interval, original text and parsed evidence; no synthetic forecast fallback |
| Mandi prices | Official AGMARKNET/data.gov.in records, paginated incremental pulls and bounded backfills | Market/commodity/variety/grade/date/unit identity; freshness measured from arrival date; missing prices stay unknown |
| Regulatory/chemical labels | Dedicated reviewed registry of exact product/formulation/crop/pest approvals | Effective dates, restrictions, quantity units, label evidence, reviewer and amendment tracking |
| Farmer feedback/photos | Explicit opt-in collection and stratified sampling | Tenant/consent lineage, PII minimization, field/season grouping, qualified labels and deletion propagation |

IMD publishes district agromet bulletin surfaces; use these to establish verified adapters instead of assuming the unused `/api/advisories` string is a supported API. The official data.gov.in mandi catalog is a suitable source-registration starting point; verify its available resource schema and access conditions during adapter implementation. [IMD bulletins](https://mausam.imd.gov.in/imd_latest/contents/agromet/advisory/benglishmain.php), [official mandi catalog](https://www.data.gov.in/catalog/current-daily-price-various-commodities-various-markets-mandi)

Implement the pipeline as explicit stages:

* **Discover:** registry-approved hosts and publication patterns; canonical URL normalization; per-source crawl budgets; discovered candidates do not become trusted sources automatically.
* **Fetch:** allowlisted egress and redirect validation, host rate limits, Retry-After/backoff, timeouts, bounded bytes/pages, conditional requests with ETag/Last-Modified, content hashes and raw immutable storage. Robots and source access/reuse terms belong in the registry; public availability alone is not training permission.
* **Parse:** layout-aware PDF/HTML extraction; OCR when needed; page/table/cell coordinates; Marathi/Hindi Unicode normalization; preserve originals and numbers/units. Parse uncertainty enters quarantine, especially ambiguous decimals, concentrations and area units.
* **Deduplicate:** exact raw/text hashes, then scalable near-duplicate candidate generation and verification. The current pairwise character-gram scan can become quadratic; benchmark a MinHash/LSH or equivalent candidate index. Keep translations/editions in the same split family without deleting their distinct language variants.
* **Validate:** schema, source provenance, language, timestamps, units, region/crop applicability, contradictions, retrieval/training permissions, PII and topic risk. Lexical safety caps cannot substitute for formulation-specific label validation. I have not validated the repository's chemical recommendations against current labels.
* **Review and publish:** high-impact or conflicting recommendations need qualified adjudication. Publish a versioned evidence snapshot with an atomic index switch. Retain provenance and rejected material for audit with appropriate access controls.
* **Observe:** source uptime, fetch age, publication age, parse failures, duplicate rate, quarantine age, accepted coverage, retrieval improvement and cost per accepted document. A provider returning a template must not count as source uptime or live acquisition success.

Keep fast-changing prices, weather and scheme deadlines in retrieval/tools, not in weight updates intended to memorize today's facts. Use immutable partitioned records with validity intervals and explicit stale/unavailable responses.

## 7. Retrieval and model quality

Implement a measurable baseline: original-language normalization and entity extraction → metadata-filtered lexical and genuine multilingual dense retrieval → reciprocal rank fusion → a measured reranker → evidence selection → grounded generation → final claim checks. Keep the original farmer wording and units alongside normalized forms.

BGE-M3 is one candidate to benchmark because its research covers multilingual dense, sparse and multi-vector retrieval. It is not automatically the best model for Marathi farming questions; compare it on your own held-out corpus against the current lexical baseline. [BGE-M3 paper](https://arxiv.org/abs/2402.03216)

Do not attach a citation merely because a document was retrieved. Every material claim needs a supporting span. Measure citation correctness separately from document relevance, answer accuracy and source freshness. Use deterministic, unit-aware calculators for quantities. Return “insufficient evidence” when label/region/stage requirements cannot be established.

For generator choice, run a controlled comparison of the existing 18M model, a stronger hosted instruction model, and an appropriately sized open-weight multilingual instruction model under identical retrieval, prompt and safety conditions. Compare per-language/task accuracy, abstention, latency, cost, deployment constraints and data handling. Allocate a fixed benchmark budget before committing to a vendor or architecture. A 4 GB training target is a hardware constraint, not evidence of sufficient model capability.

## 8. Training pipeline improvements

1. **Immutable inputs.** Every job receives a dataset manifest and explicit base/tokenizer/config digests. Eliminate discovery of “latest” inputs inside workers. Dataset manifests include source IDs, review/consent status, split groups, languages, row/token counts, duplicate clusters and content hashes.
2. **Correct tokenization.** Repair F01, pin chat template and special tokens, assert tokenizer/model compatibility. SFT already masks prompt/pad labels in the reviewed path; preserve that behavior and test EOS/truncation boundaries. Framework-based trainers can reduce custom surface area, but require compatible model APIs and verified assistant masks. [TRL SFT documentation](https://huggingface.co/docs/trl/v0.24.0/en/sft_trainer)
3. **Representative data.** Train on verified agricultural explanations, clarification, abstention, evidence use, transliteration, multilingual turns, unit reasoning and tool use. Remove stale numeric facts, unsupported treatments and generic repeated templates. Track expert/source diversity rather than just a “super quality” score.
4. **Separate splits.** Source-family and farm/season-aware splits before tokenization; temporal holdouts for evolving guidance; frozen unseen tasks for release. Replay data, development evaluation and protected release tests must be separate artifacts.
5. **Reliable optimization.** Fixed/reported seeds, LR schedule, real accumulation and mixed precision, finite-loss/gradient checks, actual batch adaptation, saved optimizer/scaler/RNG/sampler state and resume checks against data/config digests. Record unique tokens and repeated epochs, not just steps.
6. **PEFT only when justified.** Replace random LoRA data and test supported modules. QLoRA is a memory-efficiency option for compatible larger models, not a cure for incorrect training data or poor evaluation. Benchmark on the actual selected hardware. [QLoRA paper](https://arxiv.org/abs/2305.14314)
7. **Immutable output.** Save candidate artifacts to run/version-specific directories, full content hashes, tokenizer/template, model card and validation reports. Test the exact exported/quantized artifact that serving will load. Verify downloads against the release manifest rather than file size alone.
8. **Candidate evaluation.** Compare candidate and production on the same protected set; require real generation with scripted anchors disabled for model-only evaluation. Evaluate the complete system separately, because a good card router can mask a weak model.

The current pretraining routine has useful accumulation, clipping, scaler state, atomic writes and validation hooks. Build on those. SFT needs a validation loop and best-checkpoint selection. Training from scratch should continue only if controlled experiments show value beyond adapting an existing capable base model.

## 9. Safe autonomous improvement flow

Use two independent loops: **knowledge refresh** for new facts and **model adaptation** for persistent behavioral/capability gaps. A refreshed bulletin should not require retraining the language model.

```mermaid
stateDiagram-v2
    [*] --> Observed
    Observed --> Triaged: de-identify and cluster failures
    Triaged --> RetrieveFix: missing or stale evidence
    RetrieveFix --> IndexCandidate
    IndexCandidate --> ValidatedKnowledge
    Triaged --> ReviewQueue: model or answer-quality gap
    ReviewQueue --> AdmittedData: evidence and qualified correction
    AdmittedData --> CandidateTraining: enough new value and budget
    CandidateTraining --> FrozenEvaluation
    FrozenEvaluation --> Hold: failure, missing evidence or regression
    FrozenEvaluation --> Shadow: passed candidate-bound gates
    Shadow --> Canary: reviewed rollout decision
    Canary --> Production: measured acceptance
    Canary --> Rollback: threshold breach
    Production --> Observed
```

An event should contain turn/trace ID, actual model and knowledge versions, route, failure class, language, consent version, optional reviewed correction, and source evidence. The public Node/UI path reviewed has no implemented feedback endpoint/control connected to the factory's local JSONL store; `FeedbackWorker` mostly reports local stats. Implement this bridge before calling the system self-learning.

Automation may collect consented signals, rank gaps, fetch approved sources, run parsers, create candidate datasets, train isolated candidates and run tests. Qualification of new source authority, unverified chemical guidance, changes to safety policy and production rollout should remain controlled until the corresponding automated gates have demonstrated reliability. Automatic rollbacks can be preauthorized by measured thresholds.

Use a durable queue/outbox, idempotent stages, leases, retry budgets, dead-letter handling and cancellation. Attach a token/GPU-hour/currency ceiling to each job and a global kill switch. Trigger training only after a minimum batch of newly validated information and evidence that the issue is model-related. “Daily” should not mean retraining on the same 50 gold rows every day.

Keep reviewed original data and a diverse replay pool. Unfiltered recursive training on model outputs can degrade distributions; synthetic examples need source grounding, diversity limits and independent evaluation. This is a documented risk, not a claim that every synthetic dataset inevitably fails. [Research on recursive model-generated training data](https://www.nature.com/articles/s41586-024-07566-y)

Version datasets, pipelines, models and deployments together. Google's MLOps guidance describes data/model validation and automation as distinct parts of the production lifecycle; a worker completing is not sufficient evidence to release its model. [Google MLOps architecture](https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning?hl=en)

## 10. Reliability and security implementation

* Budget the entire request, including auth, location, media processing, evidence, provider retries and inference. Bound concurrent model work and reject excess load with controlled retry information. A synchronous ASGI endpoint can execute concurrently in worker threads even when Uvicorn uses one process; the generator initialization lock is not an inference admission limit.
* Treat per-process minute limits and caches as local burst protection. The existing daily Firestore transaction is useful, but its memory fallback is per-instance and keyed without the date. Define explicit outage behavior and spend caps for costly paths. Reserve quota idempotently and release/refund it when no costly work starts; the current path can charge before returning a non-neural safe fallback.
* Keep liveness separate from readiness. Node's `/ready` is unconditional; publish dependencies/capabilities and degraded states without making optional services disable all basic chat. Measure actual p50/p95/p99 by route, cold/warm state and language.
* Use workload identity/service-to-service IAM where available, rotated secrets, narrow egress, and revocation-aware account policy. Test Firebase rules in an emulator. Admin SDK bypasses client rules; gateway schema/ownership enforcement must be tested independently. Current Firestore rule field names differ from the gateway's stored document schema.
* Keep photos in object storage with MIME/size/dimension validation and owner references. Enforce bounds after decoding as well as before. A 15 MB JSON parser does not accept a 15 MB image after base64 expansion; align limits or use upload URLs.
* Add request/turn IDs, real latency spans, route/model/data/policy versions, cache hit class, provider outcome and cost. Avoid logging query snippets, precise coordinates or raw images by default. Define retention, user deletion/export, backups and a restore drill.
* Produce build manifests, dependency locks, SBOM/security scans and import/deployment boundary checks. Retain one explicit release procedure; prevent legacy Firebase Functions or the separate gateway package from accidentally becoming another public backend.

## 11. Evaluation and release acceptance

These are proposed starting gates, not measured achievements or guarantees. Set final thresholds with an agronomist and pilot evidence. Report confidence intervals and failure slices; a tiny test set cannot establish a very low harmful-answer rate.

| Dimension | Initial acceptance proposal |
|---|---|
| Chat correctness | All account-switch, delayed-save, delete, retry and persistence regression cases pass |
| Data integrity | 100% served evidence has source identity/version; no synthetic record labeled live; protected split overlap is zero |
| Retrieval | Measure Recall@10 and nDCG by language/crop/problem; initial Recall@10 target >=0.90 on reviewed answerable queries |
| Citation quality | Initial supported-material-claim precision target >=0.98; unsupported safety-critical claims block release |
| Agronomic quality | Expert-scored correctness, actionability, necessary context and justified abstention; no severe failures in the release suite |
| Multilingual quality | Independent Marathi, Hindi, English and transliterated slices; preserve numbers, units, crop/pest entities and uncertainty |
| Model changes | Candidate-bound real generation; paired comparison against production; no material protected-slice regression |
| Vision | Field/season/device-separated tests; healthy/non-plant/OOD cases; calibrated diagnosis scores; unknown remains unknown |
| Performance | Start with cached/card p95 <1 s, grounded warm text completion p95 <8 s, first useful progress <2 s; define cold/photo/voice budgets separately |
| Operations | Initial 99.5% pilot availability objective; define failure budget and measure before raising to 99.9%; restore and rollback drills pass |

Build an initial 600–1,000 expert-reviewed task set, stratified by language, crop and risk, with multi-turn context, stale sources, contradictory guidance, unsupported regions, adversarial instructions and unavailable providers. Start smaller if review capacity requires it, but state the statistical limitations. Include authentic farm photos and adverse capture conditions for vision; clean benchmark leaf images alone are insufficient.

Keep evaluation-only answers inaccessible to training workers. Run system evaluations with real retrieval and separately run neural-only evaluations without cards/anchors. Use human adjudication on a sample of automated judge scores and all serious safety failures.

## 12. Implementation sequence and reviewable deliverables

Planning estimate: roughly 12–16 weeks for two experienced engineers with regular ML/data and agronomist participation, assuming provider access. This is not a delivery commitment; a single developer should reduce scope and sequence the same gates. Start with three priority crops and a limited Maharashtra geography before expanding.

| Phase | Work and ownership | Exit evidence |
|---|---|---|
| 0: first 3–5 working days | ML/backend: quarantine F01/F04–F08; retain auto-promotion off. Frontend/backend: repair F02/F03/F11–F15. Correct false live/progress labels. | Reproduction cases become desired-behavior regression tests; production artifact bytes unchanged; session and Node→Python contracts pass |
| 1: weeks 1–2 | Product engineer: canonical session/turn/answer schema, auth epoch, media retry, typed errors, feedback endpoint and separate consent | Emulator + component integration tests, cross-device persistence, no account leakage; end-to-end feedback lineage |
| 2: weeks 3–5 | Data/backend: source registry, raw storage, versioned fetch/parse/quarantine pipeline; actual IMD/mandi adapters; reviewed initial corpus | Source update/retry/outage fixtures, preserved provenance, no lost revised bulletin, freshness dashboard |
| 3: weeks 5–7 | ML/backend: one evidence-first RAG path, real embedding/reranker benchmark, claim validation, generator comparison | Protected multilingual benchmark; source-linked answers; explicit abstention; measured latency/cost report |
| 4: weeks 7–10 | ML/platform: isolated training, tokenizer/data digests, real LoRA or tested SFT, replay splits, candidate-bound release reports | Reproducible run, exact export evaluation, no leakage, no training writes to production, bad-candidate gate test |
| 5: weeks 10–12 | Platform/product: durable outbox/queues, telemetry, bounded inference, staged load/failure tests, accessible mobile UX | Defined SLOs and budgets, graceful outage behavior, no duplicate sends, successful restore and rollback |
| 6: weeks 12–16 | Team + agronomist: monitored farmer pilot, field vision validation, shadow/canary learning loop | Real task-success evidence; reviewed safety outcomes; justified decision on automation and crop/geography expansion |

Suggested first PR boundaries:

1. **Tokenizer contract and checkpoint audit:** shared resolver + digest enforcement; no training run bundled into the fix.
2. **Chat account/session correctness:** apply cloud state, auth epochs, request cancellation, one session API, schema migration and photo retry.
3. **Router/cache/infer contract:** complete cache context, neural-only service contract, explicit language and controlled error mapping.
4. **Learning admission:** remove negative-answer SFT and random-token LoRA; transactional feedback admission; reviewed correction schema.
5. **Immutable candidate and release gates:** run-local inputs/outputs, no shared production writes, real evaluation, report hash binding and hold states.
6. **Truthful acquisition:** provenance modes, correct source/version IDs, preserve original evidence, actual provider adapters and freshness behavior.

PRs 1–3 can establish a stable pilot; PRs 4–6 are prerequisites for expanding learning automation. Do not combine them into a broad architecture rewrite. Each PR should name the defect, include the smallest meaningful regression case, and provide migration/rollback instructions where state changes.

## 13. Verification performed

| Check | Result |
|---|---|
| `node --test test/*.mjs` in `products/chat` | 165 passed, 0 failed |
| `node --test test/gateway.test.js` in `deploy/gateway` | 6 passed, 0 failed |
| Frontend `tsc --noEmit -p .` | Passed |
| Frontend `vitest run` | 9 passed in one test file |
| Selected Python suites: autonomous learning, SFT data integrity, lake boundary, pretraining, serve | Initial run: 15 passed, 1 failed, 4 setup errors |
| Four Python setup-error cases rerun with workspace-local `--basetemp` | 4 passed; initial errors were Temp-directory permissions |
| Remaining Python failure | Pretrain smoke expects `COMPLETED`, but existing checkpoint returns `ALREADY_COMPLETE`; this test is state-dependent and touches the shared training path |
| Offline review probes | Confirmed cache collision, duplicate session routes, destructive message sanitation, inference false-flag rejection, tokenizer resolution mismatch, static IMD output, negative-answer admission, premature feedback consumption, stale-report policy acceptance and lost bulletin update |

Across those 20 distinct Python cases, 19 passed after resolving the setup location and one remained failed. This is a selected subset, not the full suite. Local Python is 3.14.7 rather than the CI 3.11/3.12 targets; installed frontend dependencies also emitted Vite compatibility warnings. These runs do not establish clean-lockfile/container reproducibility. The shell's npm launcher was broken; Node entrypoints were used directly. No live deployment, cloud mutation, autonomous training run or model promotion was performed. One existing pretraining smoke invoked the training entrypoint but detected an already-completed local checkpoint and performed no optimizer steps.

The reproducible script is `docs/reviews/review_probes_2026_09_07.py`; observed output is `docs/reviews/review-probe-results-2026-09-07.json`. It uses temporary data and mocks for mutable factory state, and does not fetch sources or train weights. Its assertions intentionally describe the current defects; convert them into tests for corrected behavior while implementing fixes.

Passing helper tests alongside these defects shows the main testing gap: integration boundaries, account lifecycle, artifact identity, and actual model/evidence quality. Those are the next tests to prioritize.
