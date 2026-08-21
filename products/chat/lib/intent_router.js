/**
 * Strict Intent Router — v12
 * 4 categories: agronomy, crop_health (needs_photo), diagnostic (has_photo), general
 */
"use strict";

function getHealthyIllustrationLocal(cropId) {
  // POLICY (2026-08-21): no polygon / synthetic / PIL-drawn images.
  // Real images are only returned when produced by a verified image-generation API or a
  // real ICAR/SAU field photo. Until such assets exist, return null so the UI shows
  // text guidance + an upload-photo prompt instead of a fake illustration.
  return null;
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
