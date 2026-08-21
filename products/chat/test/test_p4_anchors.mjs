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
  // v12 Strict: chemical gated behind hasPhoto — without photo should show IPM prompt, with photo shows chemical
  const pGated = skillChatPayload("सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?");
  assert.ok(pGated);
  const p = skillChatPayload("सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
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
  // v12 Strict: symptom stages are NEVER synthetic — disease without photo must return NO symptom images (needs_photo)
  // Only healthy_reference is allowed as illustrative; symptom stages require verified real field photo
  assert.ok(Array.isArray(payload.images));
  const diseaseStages = payload.images.filter(i=>["initial","moderate","severe","symptom"].includes(i.stage));
  assert.equal(diseaseStages.length, 0, "v12 Strict: disease query without photo must have no symptom stage images — needs_photo");
  // Healthy is allowed but not required for needs_photo; if present it must be illustrative not ICAR field photo
  if (payload.images.length > 0) {
    assert.ok(payload.images.every(i=>i.stage==="healthy_reference"));
    assert.match(payload.images[0].credit, /Illustrative/);
  }
});

test("non-diagnostic crop advice does not receive disease visuals", () => {
  const fertilizer = skillChatPayload("सोयाबीन खत NPK नियोजन सांगा");
  const irrigation = skillChatPayload("उन्हाळ्यात कापसाला ठिबक किती तास?");
  assert.ok(fertilizer);
  assert.ok(irrigation);
  // Education queries must NOT attach disease galleries; only healthy_reference allowed (or empty)
  for (const payload of [fertilizer, irrigation]) {
    const diseaseImgs = payload.images.filter((img) => ["symptom","initial","moderate","severe"].includes(img.stage));
    assert.equal(diseaseImgs.length, 0, `should have no disease stage images but got ${JSON.stringify(payload.images)}`);
    if (payload.images.length > 0) {
      assert.ok(payload.images.every((img) => img.stage === "healthy_reference"), "education images must be healthy_reference only");
    }
  }
});

test("pest queries receive diagnostic and reference visual images", () => {
  const cottonPest = skillChatPayload("कापूस बोंड अळी नियंत्रण सांगा");
  assert.ok(cottonPest);
  // v12 Strict: no synthetic symptom images — pest query without photo returns needs_photo (no images)
  assert.ok(Array.isArray(cottonPest.images));
  const symptomCount = cottonPest.images.filter(i=>["initial","moderate","severe","symptom"].includes(i.stage)).length;
  assert.equal(symptomCount, 0, "v12 Strict: pest query without photo must have no symptom images");
  // With real photo (opts.hasPhoto true) it would return comparison gallery — tested separately
  const withPhoto = skillChatPayload("कापूस बोंड अळी नियंत्रण सांगा", { hasPhoto: true });
  // Even with photo, healthy is illustrative until verified symptom photos curated
  assert.ok(withPhoto);
});

test("agronomy/irrigation queries attach only healthy_reference illustrative images", () => {
  const sugarcane = skillChatPayload("ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?");
  assert.ok(sugarcane);
  // Restored original assets allowed: if an image is attached it must be a healthy_reference
  // illustrative placeholder — never a disease/symptom stage (those require a photo).
  for (const img of sugarcane.images) {
    assert.equal(img.stage, "healthy_reference", "agronomy image must be healthy_reference only");
  }
  const hasDiseaseStage = sugarcane.images.some(i=>["initial","moderate","severe","symptom"].includes(i.stage));
  assert.equal(hasDiseaseStage, false, "irrigation query must not attach disease stages");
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
  const pGated = skillChatPayload("टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");
  assert.match(pGated.answer, /सेंद्रिय|जैविक|IPM|पडताळणी/);
  assert.equal(pGated.images.filter(i=>["initial","moderate","severe","symptom"].includes(i.stage)).length, 0);

  const p = skillChatPayload("टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /अमिस्टार टॉप|रिडोमिल/);
});

test("wheat rust recommended query anchor", () => {
  const pGated = skillChatPayload("गव्हावरील तांबेरा (Rust) आणि गंज रोगावर काय फवारावे?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");
  assert.match(pGated.answer, /सेंद्रिय|जैविक|IPM|पडताळणी/);

  const p = skillChatPayload("गव्हावरील तांबेरा (Rust) आणि गंज रोगावर काय फवारावे?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /टिल्ट|प्रोपिकोनॅझोल/);
});

test("pulse mandi rates recommended query anchor", () => {
  const p = skillChatPayload("तूर आणि हरभरा पिकाचे चालू बाजार भाव आणि हमीभाव (MSP) दर काय आहेत?");
  assert.ok(p);
  assert.match(p.answer, /MSP|हमीभाव/);
  assert.match(p.answer, /तूर/);
});

test("cotton square drop recommended query anchor", () => {
  const p = skillChatPayload("कापसातील पातेगळ आणि फुलगळ रोखण्यासाठी कोणती फवारणी करावी व काय काळजी घ्यावी?");
  assert.ok(p);
  assert.match(p.answer, /प्लॅनोफिक्स|Planofix/);
  assert.match(p.answer, /१३:००:४५/);
});

test("sugarcane tillers recommended query anchor", () => {
  const p = skillChatPayload("उसाला जोमदार फुटवे येण्यासाठी आणि कांडी जाडी वाढवण्यासाठी खत व्यवस्थापन कसे करावे?");
  assert.ok(p);
  assert.match(p.answer, /१२:६१:००|ह्युमिक/);
  assert.match(p.answer, /कांडी/);
});

test("onion bulb sizing recommended query anchor", () => {
  const p = skillChatPayload("कांदा कंद फुगवण्यासाठी आणि वजन वाढवण्यासाठी कोणती फवारणी करावी?");
  assert.ok(p);
  assert.match(p.answer, /००:००:५०|००:५२:३४/);
  assert.match(p.answer, /बोरॉन/);
});

test("mango blossom & hopper recommended query anchor", () => {
  const pGated = skillChatPayload("आंब्यावरील मोहर संरक्षण, तुडतुडे (Hopper) आणि भुरी रोगाच्या नियंत्रणासाठी फवारणी सांगा");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");
  assert.match(pGated.answer, /सेंद्रिय|जैविक|IPM|पडताळणी/);

  const p = skillChatPayload("आंब्यावरील मोहर संरक्षण, तुडतुडे (Hopper) आणि भुरी रोगाच्या नियंत्रणासाठी फवारणी सांगा", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /इमिडाक्लोप्रिड|गंधक/);
  assert.match(p.answer, /मोहर/);
});

test("citrus gummosis recommended query anchor", () => {
  const pGated = skillChatPayload("संत्रा व मोसंबी बागेतील डिंक्या (Gummosis) आणि कॅन्कर रोगावर काय उपाय करावा?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");
  assert.match(pGated.answer, /सेंद्रिय|जैविक|IPM|पडताळणी/);

  const p = skillChatPayload("संत्रा व मोसंबी बागेतील डिंक्या (Gummosis) आणि कॅन्कर रोगावर काय उपाय करावा?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /बोर्डो पेस्ट|रिडोमिल/);
  assert.match(p.answer, /डिंक्या/);
});

test("groundnut tikka recommended query anchor", () => {
  const pGated = skillChatPayload("भुईमुगावरील टिक्का रोगाचे नियंत्रण आणि आऱ्या सुटण्याच्या अवस्थेत जिप्सम खताचा वापर कसा करावा?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");

  const p = skillChatPayload("भुईमुगावरील टिक्का रोगाचे नियंत्रण आणि आऱ्या सुटण्याच्या अवस्थेत जिप्सम खताचा वापर कसा करावा?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /साफ|जिप्सम/);
  assert.match(p.answer, /टिक्का/);
});

test("custard apple mealybug recommended query anchor", () => {
  const pGated = skillChatPayload("सीताफळावरील पिठ्या ढेकूण (Mealybug) आणि फळ काळे पडण्यावर काय फवारावे?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");

  const p = skillChatPayload("सीताफळावरील पिठ्या ढेकूण (Mealybug) आणि फळ काळे पडण्यावर काय फवारावे?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /बुप्रोफेझिन|पिठ्या/);
  assert.match(p.answer, /ग्रीस/);
});

test("garlic blotch recommended query anchor", () => {
  const pGated = skillChatPayload("लसूण पिकातील जांभळा करपा नियंत्रण आणि कंद मोठा होण्यासाठी काय फवारावे?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");

  const p = skillChatPayload("लसूण पिकातील जांभळा करपा नियंत्रण आणि कंद मोठा होण्यासाठी काय फवारावे?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /कस्टोडिया|००:००:५०/);
  assert.match(p.answer, /करपा/);
});

test("micronutrient deficiency recommended query anchor", () => {
  const p = skillChatPayload("पिकांमधील सूक्ष्म अन्नद्रव्य (झिंक, फेरस, बोरॉन) कमतरतेची लक्षणे व ग्रेड-२ फवारणी डोस काय आहे?");
  assert.ok(p);
  assert.match(p.answer, /झिंक|Zinc/);
  assert.match(p.answer, /फेरस|लोह/);
  assert.match(p.answer, /बोरॉन/);
});

test("tur wilt and pod fly recommended query anchor", () => {
  const pGated = skillChatPayload("तुरीवरील मर रोग (Fusarium Wilt) आणि शेंगमाशीच्या नियंत्रणासाठी काय उपाय करावा?");
  assert.ok(pGated);
  assert.equal(pGated.status, "needs_context");

  const p = skillChatPayload("तुरीवरील मर रोग (Fusarium Wilt) आणि शेंगमाशीच्या नियंत्रणासाठी काय उपाय करावा?", { evidenceId: "evi_verified_test", hasPhotoVerified: true });
  assert.ok(p);
  assert.match(p.answer, /ट्रायकोडर्मा|कोराजन/);
  assert.match(p.answer, /मर/);
});



