# Review of the uncommitted fixes after 96d82584

Reviewed 7 September 2026. HEAD remains `96d82584e3e804e3360536d0b71691aefa13f519`. This report evaluates the subsequent working-tree patch: 41 modified tracked files plus new learning helpers and regression tests. It supersedes the previous report's status assessment **for this working tree only**. The earlier report remains accurate for the committed version it reviewed.

## Assessment and verification

The patch addresses substantially more of the original review, including public chat and acquisition. Several reproduced defects are fixed. However, passing the new unit tests does not close the account-isolation, candidate-identity, tokenizer, and training-data boundaries. Production sign-off and automatic model promotion remain premature.

Verified locally:

| Check | Result |
|---|---|
| Seven targeted Python test files listed below | 51 passed; one Starlette deprecation warning |
| `npm.cmd test` in `products/chat` | 127 passed |
| `node node_modules/vitest/vitest.mjs run` in `products/chat/web` | 12 passed |
| `node node_modules/typescript/bin/tsc --noEmit` in `products/chat/web` | Passed |
| Additional review probes | Reproduced the residual failures below |

The Python files were `test_sft_loop_accounting.py`, `test_dag_lineage.py`, `test_eval_holdout.py`, `test_tokenizer_contract.py`, `test_acquisition_truth.py`, `test_prod_grace_regressions.py`, and `tests/serve/test_infer_app.py`. They were run with `python -m pytest ... -q -p no:cacheprovider --basetemp=.review-tmp-working`.

The supplied command transcript contains no result text, so it cannot establish a full-suite pass. I did not rerun the entire `tests/` tree or validate a deployed application/full model-training run. `py -3.14` failed with “No installed Python found!” in this tool environment; `python` successfully selected Python 3.14.7. That environment lacks SentencePiece, despite the mocked tokenizer regression tests passing. No dependency installations were performed during this review.

The acquisition test named `test_f09_offline_providers_return_no_live_records` does not mock the network; the discovery-summary test also invokes providers. Their passing results reflect this environment, not a deterministic offline fixture or proof of a working IMD integration. The added review probes themselves use temporary artifacts, in-memory stores and tiny CPU fixtures without provider calls or production model loading.

## Findings requiring changes

### W1 — P1: old session writes still replace new content and undo deletions

**Location:** `products/chat/index.js:1629–1637`.

The handler reads a document outside a transaction, computes `Math.max(previousRevision, submittedRevision)`, and unconditionally writes the submitted messages. Keeping the larger revision number does not reject older content. The same read/write gap allows DELETE to commit its tombstone, followed by an already running POST overwriting it with `deleted:false`.

**Reproduced using the actual POST handler with an isolated store:** save revision 200/new content, then revision 100/old content; the second response is 200 and stored content becomes old while revision remains 200. Injecting a deletion between GET and SET results in `deleted:false` and the in-flight messages reappearing.

**Fix:** use a transaction or conditional write for revision comparison and tombstone validation together. Reject stale revisions with an explicit conflict response. Keep deletion monotonic for the session ID. Add endpoint-level reordered-save and save/delete interleaving tests; sanitizer tests do not cover these behaviors.

### W2 — P1: authentication transitions still leave old state and requests active

**Location:** `products/chat/web/src/App.tsx:205–223`, `:481–506`; `products/chat/web/src/lib/api.ts:205`.

The auth observer calls `setUser(info)` and reads the new user's local cache, but does not apply that cache or clear the prior session map before awaiting cloud fetch. The previous account's messages remain visible while the new account is active. A user can interact with that map during a delayed/offline fetch.

The new UID ref guards only the cloud-session merge. The observer does not advance `sendSeqRef` or cancel queued saves on auth events; those operations occur in the local logout/delete handlers. A sign-out from another tab or account replacement can therefore leave an old chat response able to commit into the new map. The send closure captures old account persistence settings. The ref is updated in an effect rather than synchronously at the transition, and UID equality does not distinguish separate A→B→A authentication epochs.

**Fix:** one synchronous account-transition function must advance an epoch, update the current UID ref, cancel pending work, replace the session map/cursor, and then fetch. Verify both UID and epoch at every async completion and persistence boundary. Exercise actual auth callbacks under delayed requests; the current state-helper tests do not mount this flow.

### W3 — P1: evaluation can silently load different weights from the named candidate

**Location:** `core/inference/standalone_generator.py:829–833`, `:879`; callers `factory/learning/compare.py` and `factory/learning/nonregression.py`.

The loader always appends shared SFT/pretrain checkpoints after an explicit candidate. If the candidate fails the newly added tokenizer check, loading continues to another checkpoint. Compare/nonregression do not assert that `gen.ckpt_loaded` is the requested artifact. Comparison still hashes and names the original candidate file.

**Reproduced:** an explicit tiny candidate with the wrong tokenizer digest was rejected, but `_load_checkpoint(candidate)` returned `production.pt`. This proves substitution; it does not claim a real bad model was promoted during review.

**Fix:** explicit candidate loading must be exclusive and fail on incompatibility. Capture the actual loaded artifact's full hash in evaluation, enforce equality with the requested hash, and disable product fallback/routing for model-quality measurements. Both candidate and production should be measured on the same frozen cases. The current comparison mostly checks candidate answer length/keyword overlap; production is fingerprinted rather than evaluated alongside it.

### W4 — P1: SFT still has an independent tokenizer fallback and can relabel unaudited ancestry

**Location:** `factory/sft_18M_pro.py:122–149`, `:271–288`; `factory/pretrain_18M_pro.py` resume lineage.

Strict pretraining now correctly rejects unloadable SentencePiece artifacts. But `SFTDataset` still tries an alternate tokenizer and then word vocabulary. Trainer metadata verifies/hashes the canonical file independently of the tokenizer that actually produced the dataset tokens. Consequently a valid canonical file plus a missing SentencePiece dependency can train word IDs while recording the canonical digest.

**Reproduced:** `SFTDataset` returned `word-fallback` when tokenizer construction failed; this environment also naturally takes that path because SentencePiece is not installed. No optimizer was run on these records.

A further ancestry gap remains: SFT marks a base `verified` whenever a digest exists, ignoring the base's `tokenizer_lineage="unaudited_legacy"`. A first continuation of legacy weights writes a current digest; a second continuation can upgrade that ancestry without an audit. Pretrain resume also needs to preserve inherited uncertainty.

**Fix:** construct one strict tokenizer instance/identity, use it for actual encoding, and bind its digest to every checkpoint. Reject unknown ancestry for production jobs or require an explicit audited migration. Test the real SFT entry point with missing dependency, alternate tokenizer, mismatched IDs and multi-generation legacy lineage.

### W5 — P1: training and promotion still lack complete run-to-artifact handoff

**Locations:** `factory/TASK_DAG.template.continuous.json:88`; `factory/workers/run_paths.py`; `factory/workers/continuous_sft_worker.py`; `factory/learning/policy.py:79–81`, `:140–162`.

There are several linked residual gaps:

- The template's compare task does not supply `version`, while registration/promotion use `3.1.0`. CompareWorker writes `candidate_version=None`, which the strengthened policy correctly rejects. A successful training/comparison run still cannot produce promotable evidence using this template as written.
- Training returns `selected_checkpoint_path`, but compare/register derive `checkpoint_sft_final.pt` from the run ID. They do not read the actual training result. A validation-selected best checkpoint is ignored. The continuous worker also does not pass validation data to the trainer.
- Training constructs its run tag directly from `self.run_id`, falling back to `adhoc`; downstream workers additionally infer IDs from `factory/runs/<id>`. Invoking a worker with only `factory_dir` can therefore write and read different directories.
- Delta pointers are best effort, their stored digest/run ID is not checked when consumed, and the global latest fallback remains. Delta filenames still use second-resolution timestamps with ordinary overwrite writes. Per-run pointers do not make shared mutable targets immutable.
- Policy trusts a registry-recorded checkpoint hash without checking the current artifact. Run ID is required to be nonempty, but is not compared with the producing run. Report schema, base/tokenizer/evaluation/data identities and explicit quality pass are not fully enforced.

**Reproduced:** the run resolver selected final when a best artifact also existed. `require_bound_compare` returned no reasons for a report matching the recorded hash even though the actual registered bytes had a different digest; the fixture also omitted schema/base/evaluation identities and used an unrelated nonempty run ID.

**Fix:** emit one immutable manifest from training with candidate/base/data/tokenizer/config/run identities and selected artifact. Pass that manifest through compare/register/gate/release. Verify the actual bytes (or a verified immutable object generation) at promotion. Require the same run/version throughout the template and remove global fallbacks. Test the complete DAG, including two concurrent runs and validation-best selection.

### W6 — P1: the protected evaluation filter can be bypassed by normal SFT entry points

**Location:** `factory/sft_18M_pro.py:SFTDataset/run_sft_training`; `factory/learning/eval_holdout.py:load_holdout/is_eval_overlap`.

The delta builder and continuous worker apply the new overlap screen, but the direct SFT trainer/CLI does not. An explicit file containing protected evaluation rows goes straight into `SFTDataset`. Missing/unreadable/empty holdout data is represented as `missing` and makes overlap checks return false; import failures in pretraining can also disable screening. That is not a production exclusion gate.

**Reproduced:** a temporary evaluation row was accepted by `SFTDataset`; the shared filter, given that same temporary holdout, drops it. No real evaluation file was used as training input.

**Fix:** enforce a required, versioned, validated holdout manifest at the common dataset admission boundary. Reject missing/empty/invalid holdouts for production jobs. Preserve whole document IDs as well as QA-row and duplicate-family identity. The new cross-file clustering is useful, but non-QA paragraphs from one source document can still be separated and heuristic candidate caps do not prove all near duplicates were found.

### W7 — P1: LoRA export fallback can turn an incompatible state into a valid random model

**Location:** `factory/workers/continuous_sft_worker.py:332–358`, `:381`.

When `save_pretrained` fails, the code saves the PEFT-wrapped state dictionary. The fallback then constructs a fresh base model, calls `load_state_dict(..., strict=False)` and ignores missing/unexpected keys. PEFT-wrapped keys need not match a bare MiniLM. A fresh model can accept no useful trained tensors, still execute the random-token forward probe, and then save a structurally valid “merged” checkpoint. The final reload also ignores incompatibility.

**Fix:** make export failure fatal unless a supported adapter/base transformation succeeds. Require exact tensor-key coverage, finite output, and output equivalence between trained, reloaded and merged models on fixed token inputs. Persist tokenizer/base hashes in the merged artifact. This review did not run real PEFT training; this is a conditional failure path established by code inspection.

### W8 — P2: optimizer accounting still counts GradScaler-skipped updates

**Location:** `factory/sft_18M_pro.py:527–531`, `:343`.

The original microbatch-budget regression is fixed and its tests pass. However, `opt_steps` increments before `GradScaler.step()`, which can skip an update on gradient overflow even with finite forward loss. The finite-loss check does not detect that case. Validation also returns zero if every batch loss is nonfinite, allowing an invalid evaluation to become “best.”

**Reproduced with a CPU scaler double implementing skipped-step behavior:** two updates were reported and completion returned while the parameter remained unchanged. This demonstrates the counter contract, not a measured CUDA overflow.

**Fix:** count actual optimizer updates, track overflow skips explicitly, bound retry/abort behavior, and reject validation with no finite observations. Add failure-path fixtures alongside the new calm/pressure/validation tests.

### W9 — P2: session size and retry metadata still fail the full round trip

**Location:** `products/chat/index.js:1573`; `products/chat/web/src/lib/api.ts:216–226`, `:246–265`.

`fitSessionBytes` only removes images. Oversized text/response metadata remains above the document budget. An isolated 60-message Marathi fixture produced **2,894,581 bytes after fitting to a 900,000-byte budget**. Such long rich sessions can still fail persistence. The new test checks small text plus images; it does not cover this case.

The backend sanitizer accepts timestamps and `failedImage`, but the frontend save mapper omits both. Cloud normalization also omits `failedImage`. The image retry callback is fixed for in-memory errors, but a reloaded error message cannot recover the same photo through this path.

**Fix:** enforce the final serialized document budget, preferably with messages stored separately and images in object storage. Round-trip the same versioned message schema on both sides, including timestamps and bounded image references. Add API→storage→reload→retry tests using Marathi content.

### W10 — P2: acquisition source identity and validity are still discarded

**Location:** `core/lake/autonomous_discovery.py:388`, `:510–526`, `:552–570`.

Versioned content filenames preserve revised text, and mandi identity now includes market fields. But advisory identity still excludes provider/source record; the seen set is keyed only by normalized content. Identical text from two publishers becomes one record and loses the second source. Provider district/issued-at/valid-until fields are not propagated into the staged document/version index, so evidence validity cannot be enforced downstream. The document body still labels every entry a synthetic seed even when its acquisition mode says published/live.

**Reproduced:** two source URLs with the same advisory text produced one staged file and no preserved second-source identity. This was a temporary local ingestion fixture.

**Fix:** separate content-blob deduplication from source-record identity. Preserve full hashes, source object IDs, publication/effective/expiry times, district/crop applicability and review state. Commit raw object, version index and seen state recoverably; keep all provenance edges when identical bytes are reused.

## All 18 original findings: current status

“Core fixed” refers to the original specific defect, not a complete production acceptance decision.

| ID | Current status | What changed / what remains |
|---|---|---|
| F01 | Partial | Strict pretrain loading/full digest/resume checks added; SFT encoding and inherited lineage still bypass the contract (W4). |
| F02 | Partial | Successful cloud fetch now applies sessions; immediate account isolation still missing (W2). |
| F03 | Core fixed | Crop/stage/pest and full query now affect cache keys; added tests pass. Runtime knowledge/model version fields still need actual version values supplied by callers. |
| F04 | Core fixed; trust remains partial | Negative-only targets excluded; empty reviewer registry and URL-shape checks improve admission. An allowlisted name is not authentication of the reviewer making a particular correction. |
| F05 | Partial | Filelock-backed append/rewrite now share a lock; concurrent test passes. Dataset/admission/consumed state remains nontransactional; Windows OS-lock fallback still swallows lock-acquisition errors. |
| F06 | Partial | Text-derived tokens and adapter reload/merge added. Incompatible-state export path remains unsafe (W7); real PEFT round trip unverified. |
| F07 | Partial | Missing version/date/results now rejected; aggregate comparison persisted. Exact loaded candidate, immutable bytes, full evidence binding and baseline comparison remain incomplete (W3/W5). |
| F08 | Partial | Legacy shared paths removed from template; newest-file selection removed; GC scoped. Actual selected artifact, consistent run IDs, delta immutability and task handoff remain incomplete (W5). |
| F09 | Core fabricated-output bug fixed; integration unverified | IMD now attempts a fetch and returns unavailable on request failure; modes distinguish static/live. Mocked response tests do not verify the real endpoint/schema or applicability/expiry. |
| F10 | Partial | Revised content and different markets get separate files. Source collisions, lost validity metadata and transaction gaps remain (W10). |
| F11 | Core schema bug fixed | `force_neural=false` is accepted; tests pass. Newly added language is included in cache/response metadata but is not passed to or applied in the generator call (`serve/infer/app.py:269`); requested output language is not thereby enforced. |
| F12 | Core overwrite and short-sanitizer bugs fixed | Validated answer is retained; short sanitizer no longer restores rejected text. Grounding with zero retrieved documents and coverage of the actual public serving path still need broader acceptance tests. |
| F13 | Partial | Duplicate GET removed; backend retains error roles/title/timestamps. Frontend timestamp/photo retry serialization still incomplete (W9). |
| F14 | Partial | Local logout/delete invalidate sends; queued timers can be cancelled; tombstones added. Auth observer isolation and transactional stale-write protection remain broken (W1/W2). |
| F15 | Partial | In-memory retry forwards image; 400/401/403/429 are surfaced. Cloud-reloaded retry drops its image; fallback still broadly covers other error statuses (W9). |
| F16 | Partial | Cross-file duplicate clustering, QA-row grouping and shared holdout filter added; gapmix default removed. Direct SFT and missing-holdout paths remain unprotected (W6). |
| F17 | Partial | Pressure adaptation now reaches requested steps and writes/reloads final; validation cadence/best path added. AMP skip counting, invalid validation and downstream best selection remain (W5/W8). |
| F18 | Partial | Invented backend stages removed; server latency measured; unmeasured severity removed; lexical RAG honestly named. Offline client still hardcodes 20 ms and fixed confidence scores; timer advances by increments rather than measuring elapsed wall time. |

## Implementation order and evidence files

1. Fix account/session correctness (W1/W2/W9) and verify with reordered requests, auth transitions, and storage round trips.
2. Close the common training/evaluation boundaries (W3/W4/W6/W7/W8), using failure-path tests that reach actual loaders rather than only helpers.
3. Make the complete DAG consume one immutable training manifest (W5), including successful progression and two-run isolation tests.
4. Preserve source/validity provenance and validate real provider contracts (W10); finish remaining language/progress/metadata semantics.

Additional executable evidence is saved in `review_working_tree_probes.py`, `review-working-tree-python-results.json`, `review_working_tree_sessions.cjs`, and `review-working-tree-session-results.json`. The session probe extracts the actual POST callback and supplies an isolated store; its deterministic interleavings do not contact Firestore. The Python probes use temporary files and tiny model/scaler fixtures. None of these probes measures real model quality or authorizes release.

No production source code was changed or committed by this review. Existing user changes were preserved.
