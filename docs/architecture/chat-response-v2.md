# Chat Response Contract v2

## Purpose

The public chat boundary returns one versioned response envelope regardless of
whether the answer came from a Node fast path, the Farmer multi-agent service,
RAG, a local model, live weather, a market feed, or a controlled fallback.

The model provides answer content. Deterministic application code owns response
type, module order, evidence labels, safety notices, sources, and follow-up
actions. This prevents model prose from silently controlling trust indicators.

## Envelope

```json
{
  "schema_version": "2.0",
  "response_id": "resp_request-id",
  "request_id": "request-id",
  "status": "complete",
  "kind": "crop_disease",
  "language": "mr",
  "context": { "crop": "सोयाबीन", "location": null },
  "summary": {
    "title": "Crop health guidance",
    "answer": "Direct answer shown first",
    "confidence": {
      "level": "supported",
      "score": null,
      "basis": "source_grounding",
      "note": "Grounding is not a confirmed field diagnosis."
    },
    "urgency": "inspect_promptly"
  },
  "modules": [],
  "sources": [],
  "safety": { "level": "caution", "notices": [], "escalation": "" },
  "suggestions": [],
  "trace": {
    "mode": "phase_f_skill_anchor",
    "model": "edge-agri-card",
    "neural": false,
    "cached": false,
    "latency_ms": 10
  }
}
```

Legacy `answer`, `answer_clean`, `premium`, and `images` fields remain during
the migration. New clients render v2 modules first and fall back to legacy
sections for saved conversations.

## Response Kinds

| Kind | Primary modules | Trust rule |
| --- | --- | --- |
| `crop_disease` | action plan, stage gallery, treatment options, nutrition, safety | Never present a text/filename match as a confirmed image diagnosis |
| `fertilizer` | required inputs, stage nutrition plan, safeguards | Exact dose requires crop stage, area, soil test, and irrigation method |
| `irrigation` | key points, schedule, checks | Separate live weather facts from agronomic guidance |
| `crop_advisory` | direct answer, key points, action plan | Preserve source and locality assumptions |
| `weather` | current conditions, forecast, farm window | Numeric weather values must come from the live provider |
| `market` | market rows, freshness, selling checks | Guidance-only mode must not look like a live price ticker |
| `scheme` | eligibility, documents, application steps, official source | Benefits and deadlines need source date and official URL |
| `identity`, `greeting`, `general` | concise answer, key points, suggestions | Keep presentation light; do not fabricate expert modules |

## Crop Disease Structure

The disease response order is deliberate:

1. Direct conclusion and uncertainty.
2. Safety and escalation conditions.
3. Immediate, 24-hour, and 48-72-hour actions.
4. Crop-health progression.
5. Cultural/biological, management, and chemical options.
6. Nutrition during stress.
7. Sources and follow-up questions.

The stage gallery supports `healthy_reference`, `early_symptom`,
`established_symptom`, `severe_symptom`, and `recovery_reference`. Every stage
has an evidence value:

- `field_photo`: a real field or research image with source credit.
- `illustration`: an explanatory image, never treatment-outcome proof.
- `guidance_only`: inspection text with no image.

Missing images stay visibly missing. The API must not reuse one photo as several
severity stages or label a healthy illustration as an “after treatment” result.

## Treatment And Fertilizer Rules

Chemical recommendations are grouped separately and accompanied by a label
verification notice covering crop, target, formulation, dose, registration,
pre-harvest interval, and PPE. The response composer does not invent a dose.

For crop stress, fertilizer is presented as supportive nutrition, not a cure.
Recovery is assessed from healthy new growth and reduced spread; old damaged
leaves are not expected to become healthy again.

For a calculated fertilizer plan, the response asks for missing inputs before
showing precision. Future calculators should return both nutrient targets and
commercial-product conversions with units, assumptions, and rounding method.

## Grounding And Privacy

Structured citations are the only evidence counted by QA. Text such as “ICAR
source” inside a model answer does not count. Empty retrieval is reported as
`no_retrievable_documents`; it is never converted into a fake citation.

The public response does not return or render raw `<think>` or chain-of-thought
content. `trace` exposes operational facts such as route, model, cache state,
and latency without exposing private reasoning.

## Remaining Data Work

The current repository has disease field photos and healthy illustrations for
cotton, soybean, tomato, chilli, and onion, but it does not have verified photos
for every severity stage. A production stage-image dataset should add:

1. Crop, disease/pest, cultivar, stage, severity, organ, district, and capture date.
2. Original license, publisher, source URL, and attribution text.
3. Expert verification status and reviewer identity.
4. Image hash, duplicate detection, train/eval split, and leakage controls.
5. Explicit distinction between field photo, lab image, illustration, and generated media.

Until that dataset exists, v2 intentionally shows guidance-only stages rather
than manufacturing visual completeness.

## Rollout

1. Gateway and Farmer API emit v2 plus legacy fields.
2. Web client renders v2 and preserves legacy fallback.
3. Saved-session sanitization stores bounded v2 modules and sources.
4. QA tracks schema validity, citation integrity, missing-context behavior, and safety.
5. Remove legacy fields only after mobile/web clients and stored sessions have migrated.
