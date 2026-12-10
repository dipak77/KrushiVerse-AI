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

import zlib from "node:zlib";

function crc32(buf) {
  let c = -1;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (c & 1 ? 0xedb88320 : 0);
  }
  return (c ^ -1) >>> 0;
}

function pngChunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const typeBuf = Buffer.from(type, "ascii");
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([len, typeBuf, data, crc]);
}

function makeTestPngDataUri(width, height, pixelFn) {
  const stride = width * 3 + 1;
  const raw = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    raw[y * stride] = 0;
    for (let x = 0; x < width; x++) {
      const [r, g, b] = pixelFn(x, y);
      const idx = y * stride + 1 + x * 3;
      raw[idx] = r;
      raw[idx + 1] = g;
      raw[idx + 2] = b;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  const idat = zlib.deflateSync(raw);
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const png = Buffer.concat([sig, pngChunk("IHDR", ihdr), pngChunk("IDAT", idat), pngChunk("IEND", Buffer.alloc(0))]);
  return `data:image/png;base64,${png.toString("base64")}`;
}

const { analyzeCropVisionAuto } = require("../lib/vision_engine.js");
const { analyzePngBase64InNode } = require("../lib/node_png_scanner.js");

test("Pure-Node PNG scanner & engine flag non-plant grey wall photo BEFORE crop fallback", async () => {
  const wallUri = makeTestPngDataUri(128, 128, (x, y) => {
    const tex = ((x * 7 + y * 13) % 40) - 20;
    return [140 + tex, 142 + tex, 148 + tex];
  });
  const scan = analyzePngBase64InNode(wallUri.replace(/^data:image\/png;base64,/, ""));
  assert.ok(scan && scan.ok);
  assert.equal(scan.is_plant, false);
  assert.ok(scan.quality_flags.includes("no_plant_detected"));

  const res = await analyzeCropVisionAuto(wallUri, "", { language: "en", enableVlm: false });
  assert.equal(res.intent_kind, "vision_retake");
  assert.equal(res.photo_quality, "poor");
  assert.ok(res.quality_flags.includes("no_plant_detected"));
  assert.equal(res.disease_id, "needs_photo");
});

test("Real healthy green textured leaf PNG measures < 1.2% lesion & detects healthy_foliage", async () => {
  const healthyLeaf = makeTestPngDataUri(128, 128, (x, y) => {
    // High-frequency crisp leaf veins (sharp Laplacian) with green ExG > 25
    const insideLeaf = x >= 12 && x < 116 && y >= 12 && y < 116;
    if (!insideLeaf) return [215, 220, 215];
    const vein = (x % 8 === 0 || y % 8 === 0) ? 28 : 0;
    return [35 + vein, 155 + (vein ? -15 : 0), 40 + vein];
  });
  const res = await analyzeCropVisionAuto(healthyLeaf, "टोमॅटो पान तपासा", { language: "mr", enableVlm: false });
  assert.ok(res);
  assert.equal(res.crop_id, "tomato");
  assert.equal(res.severity_measured, true);
  assert.equal(res.is_healthy, true);
  assert.equal(res.disease_id, "healthy_foliage");
  assert.ok(res.severity_percentage !== null && res.severity_percentage < 1.5);
  assert.ok(res.vision_features && res.vision_features.vegetation_ratio > 0.5);
});

test("Real diseased spotted leaf PNG measures actual necrosis % & spot count", async () => {
  const spottedLeaf = makeTestPngDataUri(128, 128, (x, y) => {
    const inLeaf = x >= 10 && x < 118 && y >= 10 && y < 118;
    if (!inLeaf) return [215, 218, 212];
    const spot1 = (x - 42) ** 2 + (y - 44) ** 2 <= 144;
    const spot2 = (x - 82) ** 2 + (y - 78) ** 2 <= 196;
    if (spot1 || spot2) return [135, 50, 25]; // dark brown necrotic lesions
    const vein = (x % 6 === 0 || y % 6 === 0) ? 24 : 0;
    return [38 + vein, 160 - (vein ? 12 : 0), 42 + vein];
  });
  const res = await analyzeCropVisionAuto(spottedLeaf, "tomato leaf spots", { language: "en", enableVlm: false });
  assert.ok(res);
  assert.equal(res.crop_id, "tomato");
  assert.equal(res.severity_measured, true);
  assert.equal(res.is_healthy, false);
  assert.ok(res.severity_percentage > 4 && res.severity_percentage < 30, `expected realistic lesion %, got ${res.severity_percentage}`);
  assert.ok(res.lesion_spots >= 1);
  assert.equal(res.photo_quality, "ok");
});

test("VLM multimodal result auto-resolves crop from photo & marks is_neural_cv true", () => {
  const realVlmRes = analyzeCropVision(PNG_1x1, "", {
    language: "mr",
    features: {
      ok: true,
      width: 1024,
      height: 768,
      vegetation_ratio: 0.64,
      lesion_coverage_pct: 14.2,
      necrosis_pct: 9.8,
      chlorosis_pct: 4.4,
      powdery_white_pct: 0,
      rust_orange_pct: 0,
      lesion_spot_count: 7,
      blur_score: 210,
      blur_flag: false,
      brightness: 132,
      exposure_flag: "ok",
      is_plant: true,
      organ_type: "leaf",
      organ_bbox: [0.1, 0.1, 0.8, 0.8],
      visual_syndrome: "necrotic_blight_spots",
      advisory_level: "good",
      verified_by_vlm: true,
      confidence_score: 0.91,
      crop_detected: "tomato",
      model: "KrushiVision-VLM+SpectralCV-v2",
      route_taken: "vlm_multimodal_opencv",
      vlm_diagnosis: {
        crop_id: "tomato",
        crop_name_mr: "टोमॅटो",
        crop_name_en: "Tomato",
        disease_id: "tomato_early_blight",
        disease_name_mr: "टोमॅटो अर्ली ब्लाईट (अल्टरनेरिया करपा)",
        disease_name_en: "Tomato Early Blight (Alternaria solani)",
        is_healthy: false,
        confidence_score: 0.91,
        visual_reasoning_mr: "पानांवर गोलाकार तपकिरी-काळे डाग आणि पिवळी किनार स्पष्ट दिसत आहे.",
        action_recommendation_mr: "• रोगट पाने काढून नष्ट करा.\n• प्रतिबंधात्मक जैविक उपाय वापरा.",
      },
    },
  });
  assert.equal(realVlmRes.crop_id, "tomato");
  assert.equal(realVlmRes.disease_id, "tomato_early_blight");
  assert.equal(realVlmRes.is_neural_cv, true);
  assert.equal(realVlmRes.is_heuristic, false);
  assert.equal(realVlmRes.needs_more_photos, false);
  assert.equal(realVlmRes.confidence_score, 0.91);
  assert.equal(realVlmRes.severity_percentage, 14.2);
  assert.equal(realVlmRes.premium.meta.model_name, "KrushiVision-VLM+SpectralCV-v2");
});
