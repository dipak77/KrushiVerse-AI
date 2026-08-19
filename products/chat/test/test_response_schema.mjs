import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { refineChatResponse, inferResponseKind, RESPONSE_SCHEMA_VERSION } = require("../lib/response_schema.js");
const { skillChatPayload } = require("../lib/p4_anchors.js");

test("infers core response kinds", () => {
  assert.equal(inferResponseKind({ premium: { type: "weather_weekly" } }), "weather");
  assert.equal(inferResponseKind({ premium: { type: "scheme" } }), "scheme");
  assert.equal(inferResponseKind({}, "soybean fertilizer schedule"), "fertilizer");
  assert.equal(inferResponseKind({}, "tomato blight disease"), "crop_disease");
});

test("refines disease guidance into stage, treatment, nutrition and safety modules", () => {
  const legacy = skillChatPayload("सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?");
  const response = refineChatResponse(legacy, {
    query: "सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?",
    requestId: "test-disease-1",
    language: "mr",
    intent: "agri_advisory",
  });

  assert.equal(response.schema_version, RESPONSE_SCHEMA_VERSION);
  assert.equal(response.kind, "crop_disease");
  assert.equal(response.response_id, "resp_test-disease-1");
  assert.equal("think" in response, false);
  assert.ok(response.modules.some((module) => module.type === "action_plan"));
  assert.ok(response.modules.some((module) => module.type === "stage_gallery"));
  assert.ok(response.modules.some((module) => module.type === "treatment_options"));
  assert.ok(response.modules.some((module) => module.type === "nutrition_plan"));
  assert.ok(response.safety.notices.length >= 2);

  const gallery = response.modules.find((module) => module.type === "stage_gallery");
  assert.equal(gallery.stages.length, 4);
  assert.equal(gallery.stages[0].state, "healthy_reference");
  assert.equal(gallery.stages[0].label, "निरोगी संदर्भ");
  assert.equal(gallery.stages[0].image.evidence, "illustration");
  assert.equal(gallery.stages[1].image, undefined);
  assert.equal(gallery.stages[2].image.evidence, "field_photo");
  assert.match(response.safety.notices.join(" "), /लेबल|PPE/);
});

test("fertilizer response requests missing calculation inputs", () => {
  const legacy = skillChatPayload("सोयाबीन खत NPK नियोजन सांगा");
  const response = refineChatResponse(legacy, { query: "सोयाबीन खत NPK नियोजन सांगा", requestId: "fert-1", language: "mr" });
  assert.equal(response.kind, "fertilizer");
  assert.ok(response.modules.some((module) => module.type === "input_requirements"));
  assert.ok(response.modules.some((module) => module.type === "nutrition_plan"));
  assert.equal(response.summary.confidence.basis, "response_route");
});

test("keeps legacy fields for older clients", () => {
  const response = refineChatResponse({ answer: "Hello", premium: { direct_answer: "Hello", type: "greeting" } }, { query: "hello", requestId: "legacy" });
  assert.equal(response.answer, "Hello");
  assert.equal(response.premium.direct_answer, "Hello");
  assert.equal(response.summary.answer, "Hello");
  assert.equal(response.suggestions.length, 3);
});

test("crop queries retain images and build stage gallery module", () => {
  const legacy = skillChatPayload("ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?");
  const response = refineChatResponse(legacy, { query: "ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?", requestId: "crop-sugarcane-1", language: "mr" });
  assert.ok(response.images && response.images.length > 0);
  assert.ok(response.premium.images && response.premium.images.length > 0);
  assert.ok(response.modules.some((m) => m.type === "stage_gallery"));
});
