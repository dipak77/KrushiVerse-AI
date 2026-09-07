import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { analyzeCropVision } = require("../lib/vision_engine.js");
const { refineChatResponse } = require("../lib/response_schema.js");

const PNG_1x1 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
const PNG_1x1_ALT = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEklEQVR42mP8z8BQz0AEYBxVgF+ODO9tEAAAAABJRU5ErkJggg=="; // different 2x2 checker

test("vision engine fallback is deterministic — no hash-jitter fake precision", () => {
  const r1 = analyzeCropVision(PNG_1x1, "कापूस बोंड अळी", { language: "mr" });
  const r2 = analyzeCropVision(PNG_1x1_ALT, "कापूस बोंड अळी", { language: "mr" });
  assert.ok(r1 && r2);
  // Fallback numbers are fixed template constants (not image measurements), so they
  // must NOT vary per photo. Byte-sensitivity is enforced by the magic-byte gate
  // (corrupt input → null), covered below — not by fake numeric variance.
  assert.equal(r1.confidence_score, r2.confidence_score, "fallback confidence must be deterministic");
  assert.equal(r1.severity_percentage, r2.severity_percentage, "fallback severity must be deterministic");
  assert.equal(r1.crop_id, r2.crop_id);
  assert.match(r1.answer, /टेम्पलेट अंदाज|template estimate/);
});

test("F18: unmeasured severity is unknown, latency is measured", () => {
  const res = analyzeCropVision(PNG_1x1, "कापूस बोंड अळी", { language: "mr" });
  assert.ok(res);
  // No pixel analysis ran for these fixtures: severity must be null (unknown),
  // never a per-crop template number dressed as a measurement.
  assert.equal(res.severity_percentage, null);
  assert.equal(res.severity_measured, false);
  assert.equal(res.premium.meta.severity_pct, null);
  assert.equal(res.premium.meta.lesion_spots, null);
  assert.match(res.answer, /अज्ञात|unknown/);
  // Latency is elapsed time, not a hardcoded constant.
  assert.ok(Number.isFinite(res.latency_ms) && res.latency_ms >= 1);
  assert.ok(Number.isFinite(res.premium.meta.latency_ms) && res.premium.meta.latency_ms >= 1);
});

test("vision engine is stable for same image with paraphrased same-crop queries", () => {
  const a = analyzeCropVision(PNG_1x1, "कापूस बोंड अळी", { language: "mr" });
  const b = analyzeCropVision(PNG_1x1, "कापसावरील गुलाबी बोंड अळीचा प्रादुर्भाव", { language: "mr" });
  assert.ok(a && b);
  assert.equal(a.crop_id, b.crop_id);
  assert.equal(a.confidence_score, b.confidence_score, "same image must give stable confidence regardless of phrasing");
});

test("vision engine diagnoses cotton heuristically without emitting chemical doses", () => {
  const res = analyzeCropVision(PNG_1x1, "कापूस बोंड अळी व पान डाग तपासा", { language: "mr" });
  assert.ok(res);
  assert.equal(res.crop_id, "cotton");
  assert.equal(res.is_vision_diagnosis, true);
  assert.equal(res.is_neural_cv, false);
  assert.equal(res.needs_more_photos, true);
  assert.ok(res.confidence_score >= 0.55 && res.confidence_score < 0.80);
  assert.equal(res.severity_percentage, null, "unmeasured severity must be unknown, not a template number");
  // Heuristic must NOT contain numeric chemical doses
  assert.ok(!/इमामेक्टिन|क्लोरँट्रानिलीप्रोल|Emamectin|Coragen/.test(res.answer), "heuristic must not emit chemical doses");
  assert.match(res.answer, /हीउरिस्टिक|heuristic|needs_more_photos|3 फोटो/i);
  assert.ok(Array.isArray(res.images));
  assert.ok(res.images.every((im) => im.evidence === "illustration"));
});

test("vision engine returns not_covered for unsupported crop (no cotton fallback)", () => {
  // maize is in taxonomy but not in vision KB (10 crops)
  const res = analyzeCropVision(PNG_1x1, "मका पिकावर लष्करी अळी", { language: "mr" });
  // maize should be unsupported — we return not_covered, not cotton
  // If cropId is maize and not in KB, it returns not_covered
  // For this test, use a crop that is definitely not in KB like "tur" or "maize"
  // Our KB has no maize entry, so it should be not_covered
  // However our heuristic currently maps mका to maize, which is not in KB
  if (res && res.crop_id === "maize") {
    assert.equal(res.is_unsupported_crop, true);
    assert.equal(res.disease_id, "not_covered");
    assert.match(res.answer, /कव्हरेज नाही|Not yet covered|कवरेज बाहर/);
  } else {
    // If still cotton fallback, fail the test to ensure fix
    assert.ok(res && res.crop_id !== "cotton", "unsupported crop must not fallback to cotton");
  }
});

test("vision engine rejects corrupt data and plain text", () => {
  assert.equal(analyzeCropVision("THIS IS NOT AN IMAGE", "कापूस", { language: "mr" }), null);
  assert.equal(analyzeCropVision("data:image/jpeg;base64,THISISNOTBASE64!!!", "कापूस", { language: "mr" }), null);
  assert.equal(analyzeCropVision("data:image/png;base64,abcd", "कापूस", { language: "mr" }), null);
});

test("vision engine handles standalone photo without text query", () => {
  const res = analyzeCropVision(PNG_1x1, "", { language: "mr" });
  assert.ok(res);
  assert.equal(res.is_vision_diagnosis, true);
  assert.equal(res.is_neural_cv, false);
  assert.ok(res.confidence_score >= 0.55 && res.confidence_score < 0.80);
  assert.ok(res.premium.sections.length >= 4);
  assert.ok(res.premium.sections.some(s => /3 फोटो|3 photos|needs_more/i.test(s.content)));
});

test("vision engine supports Hindi localization without chemical", () => {
  const res = analyzeCropVision(PNG_1x1, "टमाटर के पत्तों पर काले धब्बे", { language: "hi" });
  assert.ok(res);
  assert.equal(res.crop_id, "tomato");
  assert.match(res.answer, /हीउरिस्टिक|heuristic/);
  assert.ok(!/अगेती झुलसा.*Amistar|Score/.test(res.answer) || !/15ml/.test(res.answer), "no chemical dose expected");
});

test("vision engine integrates with response_schema refiner as needs_more_photos", () => {
  const rawVision = analyzeCropVision(PNG_1x1, "डाळिंब तेल्या रोग", { language: "mr" });
  assert.ok(rawVision);
  const refined = refineChatResponse(rawVision, { query: "डाळिंब तेल्या रोग", language: "mr", requestId: "req_vis_1" });
  assert.ok(refined);
  assert.equal(refined.kind, "crop_disease");
  assert.ok(Array.isArray(refined.modules));
  assert.ok(refined.summary.confidence.score >= 0.45 && refined.summary.confidence.score < 0.80);
  assert.ok(Array.isArray(refined.images));
});
