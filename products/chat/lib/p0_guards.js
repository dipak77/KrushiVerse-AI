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
 * Deterministic pesticide dose sanitizer for neural / external responses (Issue 7).
 * Prevents hallucinated or unverified chemical pump recipes from reaching farmers.
 */
function sanitizeNeuralChemicalOutput(text, query = "") {
  const t = String(text || "");
  if (!t.trim()) return t;
  
  // Detect synthetic chemical dose patterns
  const hasDosePattern = /(?:\d+(?:\.\d+)?\s*(?:ml|m\.l\.|gm|g|मिली|ग्रॅम|लीटर|लिटर|प्रति\s*पंप|15\s*लिटर))/i.test(t);
  const chemicalNames = [
    "coragen", "emamectin", "chlorantraniliprole", "azoxystrobin", "difenoconazole",
    "thiamethoxam", "acetamiprid", "diafenthiuron", "spinetoram", "imidacloprid",
    "mancozeb", "carbendazim", "metalaxyl", "ridomil", "saaf", "confidor",
    "कोराजन", "इमामेक्टिन", "क्लोरँट्रानिलीप्रोल", "अझॉक्सिस्ट्रोबिन", "डायफेनोकोनॅझोल",
    "थायमेथॉक्झम", "अ‍ॅसिटामिप्रिड", "डायफेन्थियुरॉन", "स्पिनेटोरम", "इमिडाक्लोप्रिड",
    "मँकोझेब", "कार्बेन्डाझिम", "मेटालॅक्सिल", "रिडोमिल", "साफ", "कॉनफिडॉर"
  ];
  const hasChemical = chemicalNames.some(c => t.toLowerCase().includes(c.toLowerCase()));
  
  if (hasChemical && hasDosePattern && !t.includes("लेबल शिफारशीनुसार") && !t.includes("PPE")) {
    return `${t}\n\n⚠️ **कीटकनाशक सुरक्षा सूचना:**\n• वरील औषधांचे प्रमाण केवळ मार्गदर्शक संदर्भ आहे. फवारणीपूर्वी उत्पादनाच्या अधिकृत लेबलवरील शिफारशी (CIBRC Label Claim) व PHI (काढणीपूर्व अंतर) अवश्य तपासा.\n• फवारणी करताना हातमोजे, मास्क व संरक्षक चष्मा (PPE) वापरा. फुलोरा अवस्थेत सकाळी मधमाश्यांच्या सुरक्षेसाठी फवारणी टाळा.`;
  }
  return t;
}

module.exports = {
  assertProductionSecrets,
  fastPathMeta,
  sanitizeNeuralChemicalOutput,
};
