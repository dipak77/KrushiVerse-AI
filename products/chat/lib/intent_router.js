/**
 * Strict Intent Router — v12
 * 4 categories: agronomy, crop_health (needs_photo), diagnostic (has_photo), general
 */
"use strict";

function getHealthyIllustrationLocal(cropId) {
  const map = {
    banana: "/assets/crops_stagewise-disease/general_healthy.webp",
    brinjal: "/assets/plant-diseases/brinjal_healthy.webp",
    vegetable: "/assets/crops_stagewise-disease/general_healthy.webp",
    grape: "/assets/plant-diseases/grape_healthy.webp",
    maize: "/assets/plant-diseases/maize_healthy.webp",
    pomegranate: "/assets/plant-diseases/pomegranate_healthy.webp",
    rice: "/assets/plant-diseases/rice_healthy.webp",
    sugarcane: "/assets/plant-diseases/sugarcane_healthy.webp",
    wheat: "/assets/plant-diseases/wheat_healthy.webp",
    citrus: "/assets/plant-diseases/citrus_healthy.webp",
    pulses: "/assets/plant-diseases/pulses_healthy.webp",
    general: "/assets/crops_stagewise-disease/general_healthy.webp",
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
    signals: [["रोग", "कीड", "disease", "pest", "लक्षण", "symptom", "करपा", "माशी", "अळी", "मोझॅक", "बुरशी", "बोंड"]],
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

  // 1. Photo verification diagnostic
  if (hasPhoto && cropId) {
    return {
      kind: "diagnostic",
      crop_id: cropId,
      images: [], // comparison of uploaded photos
      modules: ["possibilities_with_confidence", "evidence_needed"],
      needs_photo: false,
    };
  }

  // 2. Safety-first: crop_health / pest queries take priority over pure agronomy
  if (matchesAny(qLower, INTENT_RULES.crop_health.signals)) {
    return {
      kind: "needs_photo",
      crop_id: cropId,
      images: [], // strict: no symptom image without verified photo
      modules: ["ask_for_photo"],
      prompt: "अचूक रोग/कीड निदानासाठी जवळच्या कृषी विज्ञान केंद्र (KVK) किंवा तालुका कृषी अधिकाऱ्यांकडे पानावरील लक्षणे दाखवून प्रत्यक्ष सल्ला घ्या.",
      needs_photo: true,
    };
  }

  // 3. Agronomy queries (planting/spacing/irrigation/fertilizer)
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

  return { kind: "general", crop_id: cropId, images: [], modules: [], needs_photo: false };
}

module.exports = { INTENT_RULES, routeIntent, getHealthyOnly };
