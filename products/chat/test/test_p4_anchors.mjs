import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const {
  skillChatPayload,
  isDegenerateNeuralAnswer,
  matchSkillAnswer,
} = require("../lib/p4_anchors.js");

test("sugarcane clay irrigation anchor", () => {
  const q = "ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?";
  const p = skillChatPayload(q);
  assert.ok(p);
  assert.match(p.answer, /12/);
  assert.match(p.answer, /15/);
  assert.equal(p.mode, "phase_f_skill_anchor");
  assert.equal(p.neural_used, false);
});

test("cotton drip anchor", () => {
  const p = skillChatPayload("उन्हाळ्यात कापसाला ठिबक किती तास?");
  assert.ok(p);
  assert.match(p.answer, /तास/);
  assert.match(p.answer, /कापूस/);
});

test("degenerate neural detector", () => {
  assert.equal(
    isDegenerateNeuralAnswer("all suitable Major suitable elongated Shoestring suitable"),
    true
  );
  assert.equal(
    isDegenerateNeuralAnswer("ऊस चिकण मातीत 12 ते 15 दिवसांनी पाणी द्यावे. पाणी साचू देऊ नये."),
    false
  );
});

test("rain irrigation stop anchor", () => {
  const p = skillChatPayload("पावसामुळे पाणी देणे थांबवावे का?");
  assert.ok(p);
  assert.match(p.answer, /वाफसा/);
  assert.match(p.answer, /थांबवावे/);
  assert.equal(p.mode, "phase_f_skill_anchor");
});

test("rainy weather spray guide anchor", () => {
  const p = skillChatPayload("या हवामानात कोणती फवारणी करावी?");
  assert.ok(p);
  assert.match(p.answer, /स्टिकर/);
  assert.match(p.answer, /फवारणी/);
});

test("seed treatment anchor", () => {
  const p = skillChatPayload("बियाणे प्रक्रिया (Seed Treatment) कशी करावी?");
  assert.ok(p);
  assert.match(p.answer, /F-I-B/);
  assert.match(p.answer, /बुरशीनाशक/);
});

test("soil test report guide anchor", () => {
  const p = skillChatPayload("माती परीक्षण रिपोर्ट कशी वाचावी?");
  assert.ok(p);
  assert.match(p.answer, /pH/);
  assert.match(p.answer, /सेंद्रिय कर्ब/);
});

test("soybean whitefly mosaic anchor", () => {
  const p = skillChatPayload("सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?");
  assert.ok(p);
  assert.match(p.answer, /थायमेथॉक्झम/);
  assert.match(p.answer, /पांढरी माशी/);
});

test("no false positive on empty unrelated", () => {
  assert.equal(matchSkillAnswer("hello world only", ""), null);
});

test("plant visuals use explicit, non-causal stages", () => {
  const payload = skillChatPayload("सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?");
  assert.ok(payload);
  assert.equal(payload.images[0].stage, "symptom");
  assert.equal(payload.images[1].stage, "healthy_reference");
  assert.doesNotMatch(payload.images[1].symptoms, /१००%|100%|पूर्ण नष्ट|उत्पादन वाढ/);
});

test("non-diagnostic crop advice does not receive disease visuals", () => {
  const fertilizer = skillChatPayload("सोयाबीन खत NPK नियोजन सांगा");
  const irrigation = skillChatPayload("उन्हाळ्यात कापसाला ठिबक किती तास?");
  assert.ok(fertilizer);
  assert.ok(irrigation);
  assert.deepEqual(fertilizer.images, []);
  assert.deepEqual(irrigation.images, []);
});

test("pest queries receive diagnostic and reference visual images", () => {
  const cottonPest = skillChatPayload("कापूस बोंड अळी नियंत्रण सांगा");
  assert.ok(cottonPest);
  assert.ok(Array.isArray(cottonPest.images) && cottonPest.images.length >= 2);
  assert.match(cottonPest.images[0].url, /cotton_bollworm/);
});

test("crop queries receive crop health visual reference images", () => {
  const sugarcane = skillChatPayload("ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?");
  assert.ok(sugarcane);
  assert.ok(Array.isArray(sugarcane.images) && sugarcane.images.length >= 1);
  assert.ok(sugarcane.images.some((img) => img.stage === "healthy_reference" || img.stage === "symptom"));
});

