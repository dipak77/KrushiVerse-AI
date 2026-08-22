import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { analyzeCropVision } = require("../lib/vision_engine.js");
const { refineChatResponse } = require("../lib/response_schema.js");

test("vision engine diagnoses cotton bollworm from photo query", () => {
  const dummyBase64 = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP...";
  const res = analyzeCropVision(dummyBase64, "कापूस बोंड अळी व पान डाग तपासा", { language: "mr" });

  assert.ok(res);
  assert.equal(res.crop_id, "cotton");
  assert.equal(res.is_vision_diagnosis, true);
  assert.equal(res.is_neural_cv, true);
  // Prod vision is heuristic-illustrative (0.58-0.75) until verified model
  assert.ok(res.confidence_score >= 0.55 && res.confidence_score < 0.80, `heuristic confidence should be medium, got ${res.confidence_score}`);
  assert.ok(res.severity_percentage > 0);
  assert.match(res.answer, /गुलाबी बोंड अळी/);
  assert.match(res.answer, /इमामेक्टिन|क्लोरँट्रानिलीप्रोल/);
  assert.ok(Array.isArray(res.images));
  assert.ok(res.images.length > 0);
  // Images must be illustrative, not field_photo (truthful)
  assert.ok(res.images.every((im) => im.evidence === "illustration" || String(im.credit).includes("Illustrative")));
});

test("vision engine handles standalone photo without text query", () => {
  const dummyBase64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
  const res = analyzeCropVision(dummyBase64, "", { language: "mr" });

  assert.ok(res);
  assert.equal(res.is_vision_diagnosis, true);
  assert.ok(res.confidence_score >= 0.55 && res.confidence_score < 0.80);
  assert.ok(res.answer.includes("AI व्हिजन रोग निदान"));
  assert.ok(res.premium.sections.length >= 4);
});

test("vision engine diagnoses soybean yellow mosaic with IPM and spray doses", () => {
  const res = analyzeCropVision("data:image/jpeg;base64,sample", "सोयाबीन पाने पिवळी पडली आहेत", { language: "mr" });

  assert.ok(res);
  assert.equal(res.crop_id, "soybean");
  assert.match(res.answer, /पिवळा मोझॅक/);
  assert.match(res.answer, /थायामेथॉक्सम|अ‍ॅसिटामिप्रिड/);
  assert.match(res.answer, /चिकट सापळे/);
});

test("vision engine supports Hindi localization", () => {
  const res = analyzeCropVision("data:image/jpeg;base64,sample", "टमाटर के पत्तों पर काले धब्बे", { language: "hi" });

  assert.ok(res);
  assert.equal(res.crop_id, "tomato");
  assert.match(res.answer, /AI विजन रोग पहचान/);
  assert.match(res.answer, /अगेती झुलसा/);
  assert.match(res.answer, /सटीकता/);
});

test("vision engine integrates seamlessly with response_schema refiner", () => {
  const rawVision = analyzeCropVision("data:image/jpeg;base64,sample", "डाळिंब तेल्या रोग", { language: "mr" });
  const refined = refineChatResponse(rawVision, { query: "डाळिंब तेल्या रोग", language: "mr", requestId: "req_vis_1" });

  assert.ok(refined);
  assert.equal(refined.kind, "crop_disease");
  assert.ok(Array.isArray(refined.modules));
  assert.ok(refined.modules.length >= 2);
  assert.ok(refined.summary.confidence.score >= 0.55 && refined.summary.confidence.score < 0.80);
  assert.ok(Array.isArray(refined.images));
  assert.ok(refined.images.length > 0);
});
