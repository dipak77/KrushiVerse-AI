/**
 * Phase P0 pure helpers for KrushiVerse chat Node gateway.
 * Safe to unit-test without Firebase / Express.
 */

"use strict";

/**
 * Refuse production boot with placeholder secrets.
 * @returns {{ ok: boolean, skipped?: boolean, reason?: string, secrets?: string[], message?: string }}
 */
function assertProductionSecrets(opts = {}) {
  const env = opts.nodeEnv ?? process.env.NODE_ENV ?? "development";
  const internalKey =
    opts.internalKey ?? process.env.INTERNAL_KEY ?? "changeme-internal-key-production";
  const adminSecret =
    opts.adminSecret ?? process.env.ADMIN_SECRET ?? "changeme-admin-secret-production";
  const allowFlag = String(
    opts.allowInsecure ?? process.env.ALLOW_INSECURE_SECRETS ?? ""
  ).toLowerCase();
  const allowInsecure = allowFlag === "1" || allowFlag === "true";

  if (env !== "production") {
    return { ok: true, skipped: true, reason: "not_production" };
  }
  if (allowInsecure) {
    return { ok: true, skipped: true, reason: "allow_insecure_override" };
  }

  const bad = [];
  const isPlaceholder = (v) =>
    !v ||
    /changeme/i.test(String(v)) ||
    v === "changeme-internal-key-production" ||
    v === "changeme-admin-secret-production";

  if (isPlaceholder(internalKey)) bad.push("INTERNAL_KEY");
  if (isPlaceholder(adminSecret)) bad.push("ADMIN_SECRET");

  if (bad.length) {
    return {
      ok: false,
      secrets: bad,
      message:
        "Refusing to start: production secrets are missing or still placeholders. " +
        "Set INTERNAL_KEY and ADMIN_SECRET (e.g. Secret Manager). " +
        "For emergency local smoke only: ALLOW_INSECURE_SECRETS=1",
    };
  }
  return { ok: true, secrets: [] };
}

/**
 * Honest meta for Node fast-paths (no neural weights).
 */
function fastPathMeta({
  intent,
  confidence = 0.9,
  latency_ms = 10,
  mode,
  tokens = 0,
  cache_hit = true,
  extra = {},
} = {}) {
  return {
    intent,
    confidence,
    latency_ms,
    latency_class: "fast",
    cache_hit: !!cache_hit,
    device: "node-cache",
    mode: mode || "fast_path",
    tokens,
    neural: false,
    source: "node_gateway_fast_path",
    model_name: "node-fast-path",
    model_variant: "cache",
    checkpoint: null,
    note: "Answer served by Node edge (no GPU / no SFT checkpoint)",
    ...extra,
  };
}

/**
 * Deterministic pesticide dose sanitizer for neural / external responses.
 * Strips unverified numeric chemical pump recipes and replaces them with
 * verified CIBRC label verification standards across all response fields.
 * If opts.isCurated is true or provenance is curated, preserves verified CIBRC doses.
 */
function sanitizeNeuralChemicalOutput(text, query = "", opts = {}) {
  let t = String(text || "");
  if (!t.trim()) return t;
  if (opts.isCurated === true || opts.provenance === "curated" || opts.mode === "edge-agri-card") {
    return t;
  }
  
  const chemicalNames = [
    "coragen", "emamectin", "chlorantraniliprole", "azoxystrobin", "difenoconazole",
    "thiamethoxam", "acetamiprid", "diafenthiuron", "spinetoram", "imidacloprid",
    "mancozeb", "carbendazim", "metalaxyl", "ridomil", "saaf", "confidor",
    "कोराजन", "इमामेक्टिन", "क्लोरँट्रानिलीप्रोल", "अझॉक्सिस्ट्रोबिन", "डायफेनोकोनॅझोल",
    "थायमेथॉक्झम", "अ‍ॅसिटामिप्रिड", "डायफेन्थियुरॉन", "स्पिनेटोरम", "इमिडाक्लोप्रिड",
    "मँकोझेब", "कार्बेन्डाझिम", "मेटालॅक्सिल", "रिडोमिल", "साफ", "कॉनफिडॉर"
  ];
  const hasChemical = chemicalNames.some(c => t.toLowerCase().includes(c.toLowerCase()));
  
  // Pattern matching raw numeric chemical doses (e.g. 4 g per 15 L, 10 ml/pump, 50 ग्रॅम प्रति एकर)
  const doseRegex = /(?:\b\d+(?:\.\d+)?(?:\s*ते\s*\d+(?:\.\d+)?)?\s*(?:ml|m\.l\.|gm|g|मिली|ग्रॅम|लीटर|लिटर|मिलीलीटर)\s*(?:प्रति|per|\/)\s*(?:15\s*(?:l|लीटर|लिटर)|पंप|pump|एकरी|एकर|acre|हेक्टर|ha|10\s*l|100\s*l))/gi;
  
  if (hasChemical) {
    t = t.replace(doseRegex, "(मात्रा: अधिकृत CIBRC लेबल शिफारशीनुसार तपासा)");
    if (!t.includes("CIBRC") && !t.includes("लेबल शिफारशीनुसार")) {
      t += "\n\n⚠️ **कीटकनाशक सुरक्षा सूचना (CIBRC शिफारस):**\n• रासायनिक औषधांचा वापर करताना उत्पादनाच्या अधिकृत लेबलवरील शिफारशीनुसारच (CIBRC Label Claim) अचूक डोस, PHI व REI तपासून फवारणी करावी.\n• फवारणी करताना संरक्षक किट (PPE) वापरावी व फुलोरा अवस्थेत सकाळी मधमाश्यांच्या सुरखेसाठी फवारणी टाळावी.";
    }
  }
  return t;
}

/**
 * Recursively sanitize all text fields, sections, and modules in a response payload.
 */
function sanitizeNeuralPayload(payload, query = "", opts = {}) {
  if (!payload || typeof payload !== "object") return payload;

  const isCurated = opts.isCurated === true || payload.provenance === "curated" || payload.mode === "edge-agri-card" || payload.path === "phase_f_skill_anchor";
  if (isCurated) return payload;

  if (typeof payload.answer === "string") {
    payload.answer = sanitizeNeuralChemicalOutput(payload.answer, query, opts);
  }
  if (typeof payload.answer_clean === "string") {
    payload.answer_clean = sanitizeNeuralChemicalOutput(payload.answer_clean, query, opts);
  }

  if (payload.premium && typeof payload.premium === "object") {
    if (typeof payload.premium.direct_answer === "string") {
      payload.premium.direct_answer = sanitizeNeuralChemicalOutput(payload.premium.direct_answer, query, opts);
    }
    if (typeof payload.premium.raw_clean === "string") {
      payload.premium.raw_clean = sanitizeNeuralChemicalOutput(payload.premium.raw_clean, query, opts);
    }
    if (Array.isArray(payload.premium.sections)) {
      payload.premium.sections = payload.premium.sections.map((s) => ({
        ...s,
        content: typeof s.content === "string" ? sanitizeNeuralChemicalOutput(s.content, query, opts) : s.content,
      }));
    }
  }

  if (payload.modules && typeof payload.modules === "object") {
    if (Array.isArray(payload.modules.treatment)) {
      payload.modules.treatment = payload.modules.treatment.map((t) => ({
        ...t,
        detail: typeof t.detail === "string" ? sanitizeNeuralChemicalOutput(t.detail, query, opts) : t.detail,
        name: typeof t.name === "string" ? sanitizeNeuralChemicalOutput(t.name, query, opts) : t.name,
      }));
    }
    if (Array.isArray(payload.modules.safety)) {
      payload.modules.safety = payload.modules.safety.map((s) => ({
        ...s,
        detail: typeof s.detail === "string" ? sanitizeNeuralChemicalOutput(s.detail, query, opts) : s.detail,
      }));
    }
  }

  return payload;
}

module.exports = {
  assertProductionSecrets,
  fastPathMeta,
  sanitizeNeuralChemicalOutput,
  sanitizeNeuralPayload,
};
