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

test("namo shetkari scheme recommended query anchor", () => {
  const p = skillChatPayload("नमो शेतकरी महासन्मान निधी योजनेचा हप्ता व अर्जाची सोपी पद्धत सांगा");
  assert.ok(p);
  assert.match(p.answer, /६,०००|6000/);
  assert.match(p.answer, /PM-KISAN/);
  assert.equal(p.mode, "phase_f_skill_anchor");
});

test("solar pump subsidy recommended query anchor", () => {
  const p = skillChatPayload("मागेल त्याला सौर कृषी पंप योजनेसाठी ९०% सबसिडी कशी मिळवावी?");
  assert.ok(p);
  assert.match(p.answer, /सौर/);
  assert.match(p.answer, /सबसिडी|अनुदान/);
  assert.match(p.answer, /mahadiscom/);
});

test("pmfby crop insurance recommended query anchor", () => {
  const p = skillChatPayload("पंतप्रधान पीक विमा योजना (PMFBY) अंतर्गत १ रुपयात अर्ज आणि नुकसानीचा क्लेम कसा करावा?");
  assert.ok(p);
  assert.match(p.answer, /७२ तासां/);
  assert.match(p.answer, /Crop Insurance/);
});

test("mahadbt schemes recommended query anchor", () => {
  const p = skillChatPayload("महाडीबीटी शेतकरी पोर्टलवरून ट्रॅक्टर, ठिबक सिंचन आणि शेततळे सबसिडीसाठी अर्ज कसा करावा?");
  assert.ok(p);
  assert.match(p.answer, /महाडीबीटी|mahadbt/);
  assert.match(p.answer, /पूर्वसंमती/);
});

test("soil npk calculation recommended query anchor", () => {
  const p = skillChatPayload("पिकासाठी जमिनीची सुपीकता वाढवण्यासाठी NPK खताची योग्य मात्रा कशी ठरवावी?");
  assert.ok(p);
  assert.match(p.answer, /नत्र|Nitrogen/);
  assert.match(p.answer, /स्फुरद|Phosphorus/);
  assert.match(p.answer, /पालाश|Potash/);
});

test("soil sampling procedure recommended query anchor", () => {
  const p = skillChatPayload("माती परीक्षण करण्यासाठी शेतातील मातीचा नमुना 'V' आकारात कसा गोळा करावा?");
  assert.ok(p);
  assert.match(p.answer, /'V'|V आकार/);
  assert.match(p.answer, /५०० ग्रॅम|Quartering/);
});

test("tomato blight recommended query anchor", () => {
  const p = skillChatPayload("टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?");
  assert.ok(p);
  assert.match(p.answer, /अमिस्टार टॉप|रिडोमिल/);
  assert.ok(Array.isArray(p.images) && p.images.length >= 1);
});

test("wheat rust recommended query anchor", () => {
  const p = skillChatPayload("गव्हावरील तांबेरा (Rust) आणि गंज रोगावर काय फवारावे?");
  assert.ok(p);
  assert.match(p.answer, /टिल्ट|प्रोपिकोनॅझोल/);
  assert.ok(Array.isArray(p.images) && p.images.length >= 1);
});

test("pulse mandi rates recommended query anchor", () => {
  const p = skillChatPayload("तूर आणि हरभरा पिकाचे चालू बाजार भाव आणि हमीभाव (MSP) दर काय आहेत?");
  assert.ok(p);
  assert.match(p.answer, /MSP|हमीभाव/);
  assert.match(p.answer, /तूर/);
});


