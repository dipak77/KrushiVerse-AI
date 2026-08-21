import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { routeIntent } = require("../lib/intent_router.js");
const { skillChatPayload } = require("../lib/p4_anchors.js");

test("cotton planting spacing should be agronomy, not disease", () => {
  const res = routeIntent("कापूस लागवड अंतर किती", { last_crop_id: "cotton" });
  assert.equal(res.kind, "agronomy");
  // Restored original assets allowed: agronomy may show a healthy_reference illustrative image,
  // but never a disease/symptom stage.
  assert.ok(res.images.every((i) => (i.stage || "healthy_reference") === "healthy_reference"), "agronomy images must be healthy_reference only");
  assert.ok(res.hide.includes("pesticide_safety"));
  // Also via skillChatPayload: planting should not attach disease gallery
  const payload = skillChatPayload("कापूस लागवड अंतर किती");
  assert.ok(payload);
  const hasDisease = payload.images.some(i=>["initial","moderate","severe","symptom"].includes(i.stage));
  assert.equal(hasDisease, false);
});

test("disease without photo should be needs_photo, not chemical", () => {
  const res = routeIntent("कापसावर बोंड अळी", { last_crop_id: "cotton" });
  assert.equal(res.kind, "needs_photo");
  assert.equal(res.images.length, 0);
  assert.ok(res.modules.includes("ask_for_photo"));
  const payload = skillChatPayload("कापसावर बोंड अळी", {});
  assert.ok(payload);
  // Gated: no chemical active ingredient without photo — only IPM gate
  const hasChemicalDose = payload.premium.sections.some(s=> s.content && s.content.includes("इमामेक्टिन"));
  const hasGate = payload.premium.sections.some(s=> s.title.includes("रासायनिक फवारणीपूर्वी"));
  assert.equal(hasChemicalDose, false);
  assert.equal(hasGate, true);
});

test("disease with photo should allow chemical when gated passes", () => {
  const payload = skillChatPayload("कापसावर बोंड अळी", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(payload);
  const hasChemicalDose = payload.premium.sections.some(s=> s.content && s.content.includes("इमामेक्टिन"));
  assert.equal(hasChemicalDose, true);
});

test("irrigation education should be agronomy with only healthy_reference image", () => {
  const res = routeIntent("ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?", { last_crop_id: "sugarcane" });
  assert.equal(res.kind, "agronomy");
  assert.ok(res.images.every((i) => (i.stage || "healthy_reference") === "healthy_reference"), "agronomy images must be healthy_reference only");
});

test("mixed query prioritizes pest safety over agronomy", () => {
  const res = routeIntent("कापूस लागवड अंतर आणि बोंड अळी उपाय काय?", { last_crop_id: "cotton" });
  assert.equal(res.kind, "needs_photo");
});

test("curated emamectin dose survives gateway sanitizer round-trip", () => {
  const { sanitizeNeuralPayload } = require("../lib/p0_guards.js");
  const payload = skillChatPayload("कापसावर बोंड अळी", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(payload);
  const sanitized = sanitizeNeuralPayload(payload, "कापसावर बोंड अळी", { isCurated: true });
  const hasEmamectin = sanitized.premium.sections.some(s => s.content && s.content.includes("इमामेक्टिन"));
  assert.equal(hasEmamectin, true);
});

test("isFollowUpQuery recognizes strong continuation signals", () => {
  const { isFollowUpQuery } = require("../lib/crop_context_extractor.js");
  assert.equal(isFollowUpQuery("प्रति एकर किती?"), true);
  assert.equal(isFollowUpQuery("डोस किती द्यावा?"), true);
  assert.equal(isFollowUpQuery("हवामान काय आहे?"), false);
  assert.equal(isFollowUpQuery("नमस्कार"), false);
});
