/**
 * Strict Intent Router — v12
 * 4 categories: agronomy, crop_health (needs_photo), diagnostic (has_photo), general
 */
"use strict";

function getHealthyIllustrationLocal(cropId) {
  // Minimal healthy lookup without circular import — mirror of p4_anchors healthy urls
  const map = {
    cotton: "/assets/crops_stagewise-disease/cotton_bollworm_healthy.webp",
    soybean: "/assets/crops_stagewise-disease/soybean_mosaic_healthy.webp",
    tomato: "/assets/crops_stagewise-disease/tomato_blight_healthy.webp",
    chilli: "/assets/crops_stagewise-disease/chilli_curl_healthy.webp",
    onion: "/assets/crops_stagewise-disease/onion_purple_healthy.webp",
    sugarcane: "/assets/crops_stagewise-disease/sugarcane_borer_healthy.webp",
    rice: "/assets/crops_stagewise-disease/rice_blast_healthy.webp",
    wheat: "/assets/crops_stagewise-disease/wheat_rust_healthy.webp",
    maize: "/assets/crops_stagewise-disease/maize_faw_healthy.webp",
    brinjal: "/assets/crops_stagewise-disease/brinjal_borer_healthy.webp",
    pomegranate: "/assets/crops_stagewise-disease/pomegranate_blight_healthy.webp",
    grape: "/assets/crops_stagewise-disease/grape_mildew_healthy.webp",
    banana: "/assets/crops_stagewise-disease/banana_sigatoka_healthy.webp",
    gram: "/assets/crops_stagewise-disease/gram_borer_healthy.webp",
    tur: "/assets/crops_stagewise-disease/tur_wilt_healthy.webp",
    groundnut: "/assets/crops_stagewise-disease/groundnut_tikka_healthy.webp",
    ginger: "/assets/crops_stagewise-disease/ginger_rot_healthy.webp",
    turmeric: "/assets/crops_stagewise-disease/turmeric_spot_healthy.webp",
    garlic: "/assets/crops_stagewise-disease/garlic_blotch_healthy.webp",
    mango: "/assets/crops_stagewise-disease/mango_anthracnose_healthy.webp",
    custard_apple: "/assets/crops_stagewise-disease/custard_apple_mealybug_healthy.webp",
    citrus: "/assets/crops_stagewise-disease/citrus_canker_healthy.webp",
    pulses: "/assets/crops_stagewise-disease/pulses_borer_healthy.webp",
    vegetable: "/assets/crops_stagewise-disease/vegetable_general_healthy.webp",
    general: "/assets/crops_stagewise-disease/vegetable_general_healthy.webp",
  };
  const url = map[cropId] || map["general"];
  return url ? { url, stage: "healthy_reference", evidence: "illustration", confidence: 0.62, title: "Healthy Reference", tag: "Illustrative - Not ICAR Field Photo", credit: "KrushiVerse — Illustrative Reference - AI Generated, Not Field Diagnosis" } : null;
}

const INTENT_RULES = {
  agronomy: {
    signals: [
      ["पाणी", "सिंचन", "irrigation", "water"],
      ["खत", "fertilizer", "npk", "dose", "fertilizer"],
      ["अंतर", "spacing", "distance", "ओळ"],
      ["लागवड", "पेरणी", "sowing", "planting", "बियाणे", "seed rate"],
      ["खर्च", "cost", "बियाणे", "seed"],
      ["फुटवे", "tiller", "कांडी", "वाढ"],
    ],
    images: "healthy_only",
    hide: ["disease_progression", "treatment", "pesticide_safety"],
  },
  crop_health: {
    signals: [["रोग", "कीड", "disease", "pest", "लक्षण", "symptom", "करपा", "माशी", "अळी", "मोझॅक", "बुरशी"]],
    images: "verified_symptom_only",
    needs_photo: true,
  },
};

function matchesAny(qLower, signalGroups) {
  return signalGroups.some((group) => group.some((tok) => qLower.includes(tok.toLowerCase())));
}

function getHealthyOnly(cropId) {
  const img = getHealthyIllustrationLocal(cropId || "general");
  return img ? [img] : [];
}

function routeIntent(query, context = {}) {
  const qLower = String(query || "").toLowerCase();
  const hasPhoto = Boolean(context.has_photo);
  const cropId = context.last_crop_id || context.crop_id || null;

  // Agronomy always wins: planting/spacing/irrigation/f fertilizer never disease
  if (matchesAny(qLower, INTENT_RULES.agronomy.signals)) {
    return {
      kind: "agronomy",
      crop_id: cropId,
      images: getHealthyOnly(cropId),
      modules: ["agronomy_info"],
      hide: INTENT_RULES.agronomy.hide,
      needs_photo: false,
    };
  }
  if (hasPhoto && cropId) {
    return {
      kind: "diagnostic",
      crop_id: cropId,
      images: [], // will be comparison of uploaded photos
      modules: ["possibilities_with_confidence", "evidence_needed"],
      needs_photo: false,
    };
  }
  if (matchesAny(qLower, INTENT_RULES.crop_health.signals)) {
    return {
      kind: "needs_photo",
      crop_id: cropId,
      images: [], // strict: no symptom image without verified photo
      modules: ["ask_for_photo"],
      prompt: "या अचूक ओळखीसाठी झाडाचा आणि पानाच्या खालच्या बाजूचा फोटो द्या",
      needs_photo: true,
    };
  }
  return { kind: "general", crop_id: cropId, images: [], modules: [], needs_photo: false };
}

module.exports = { INTENT_RULES, routeIntent, getHealthyOnly };
