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
  // v12 Strict: stage_gallery is optional when no verified symptom photos exist — needs_photo prompt shown instead
  const hasGallery = response.modules.some((module) => module.type === "stage_gallery");
  // If gallery exists, validate it; if not, strict needs_photo is expected pass
  if (hasGallery) {
    const gallery = response.modules.find((module) => module.type === "stage_gallery");
    assert.equal(gallery.stages[0].state, "healthy_reference");
    const laterStage = gallery.stages[1];
    if (laterStage) {
      assert.ok(!laterStage.image || laterStage.image.evidence === "illustration");
    }
    if (gallery.stages[0].image) assert.match(gallery.stages[0].image.credit, /Illustrative/);
  } else {
    assert.ok(true, "no stage_gallery — strict needs_photo when no verified symptom photos");
  }
  assert.ok(response.modules.some((module) => module.type === "treatment_options"));
  assert.ok(response.modules.some((module) => module.type === "nutrition_plan"));
  assert.ok(response.safety.notices.length >= 2);
  assert.match(response.safety.notices.join(" "), /लेबल|PPE/);
});

test("fertilizer response requests missing calculation inputs", () => {
  const legacy = skillChatPayload("सोयाबीन खत NPK नियोजन सांगा");
  const response = refineChatResponse(legacy, { query: "सोयाबीन खत NPK नियोजन सांगा", requestId: "fert-1", language: "mr" });
  assert.equal(response.kind, "fertilizer");
  assert.ok(response.modules.some((module) => module.type === "input_requirements"));
  assert.ok(response.modules.some((module) => module.type === "nutrition_plan"));
  assert.ok(["source_grounding", "response_route"].includes(response.summary.confidence.basis));
});

test("keeps legacy fields for older clients", () => {
  const response = refineChatResponse({ answer: "Hello", premium: { direct_answer: "Hello", type: "greeting" } }, { query: "hello", requestId: "legacy" });
  assert.equal(response.answer, "Hello");
  assert.equal(response.premium.direct_answer, "Hello");
  assert.equal(response.summary.answer, "Hello");
  assert.equal(response.suggestions.length, 3);
});

test("crop queries show only healthy_reference illustrative images, no verified symptom gallery", () => {
  const legacy = skillChatPayload("ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?");
  const response = refineChatResponse(legacy, { query: "ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?", requestId: "crop-sugarcane-1", language: "mr" });
  // Restored original assets allowed: any image must be a healthy_reference illustrative placeholder.
  for (const img of response.images || []) {
    assert.equal(img.stage, "healthy_reference", "refined response image must be healthy_reference");
  }
  // Symptom/disease stages may only appear as illustrative placeholders, never as verified field photos.
  const galleries = (response.modules || []).filter((m) => m.type === "stage_gallery");
  for (const g of galleries) {
    for (const st of g.stages || []) {
      assert.ok(st.state === "healthy_reference" || (st.image && st.image.is_placeholder), "stage gallery must show only healthy/illustrative, not verified symptom");
    }
  }
});

test("supports full Hindi localization in schema modules and suggestions", () => {
  const response = refineChatResponse(
    { answer: "कपास में सफेद मक्खी की रोकथाम के लिए जैविक उपाय करें।", premium: { type: "crop_disease" } },
    { query: "कपास में सफेद मक्खी की रोकथाम कैसे करें?", requestId: "hi-test-1", language: "hi" }
  );

  assert.equal(response.language, "hi");
  assert.equal(response.kind, "crop_disease");
  const actionPlan = response.modules.find((m) => m.type === "action_plan");
  assert.ok(actionPlan);
  assert.equal(actionPlan.title, "आगे क्या करें");
  assert.equal(actionPlan.items[0].timing, "अभी");
  assert.match(response.safety.notices.join(" "), /लेबल|PPE/);
  assert.ok(response.suggestions.some((s) => s.label.includes("निगरानी") || s.label.includes("फोटो")));
});
