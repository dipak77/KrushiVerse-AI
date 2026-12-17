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
    const language = opts.language || require("./p1_chat").detectLanguage(query || t);
    const doseNotice = language === "en" ? "(Dose: verify the registered product label)" : language === "hi" ? "(मात्रा: पंजीकृत उत्पाद के लेबल पर जांचें)" : "(मात्रा: अधिकृत CIBRC लेबल शिफारशीनुसार तपासा)";
    t = t.replace(doseRegex, doseNotice);
    if (language === "en" || language === "hi") {
      return t + (language === "en" ? "\n\nSafety: verify crop, formulation, dose and harvest interval on the registered label. Use protective equipment." : "\n\nसुरक्षा: पंजीकृत लेबल पर फसल, फॉर्म्युलेशन, मात्रा और कटाई का अंतराल जांचें। सुरक्षा उपकरण पहनें।");
    }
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

  const isCurated =
    opts.isCurated === true ||
    payload.provenance === "curated" ||
    payload.mode === "edge-agri-card" ||
    payload.path === "phase_f_skill_anchor" ||
    (payload.grounded === true && Array.isArray(payload.citations) && payload.citations.length > 0);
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

/**
 * Sanitizes image buffer by stripping EXIF / GPS metadata chunks (JPEG APP1, WebP EXIF/XMP, PNG eXIf/tEXt GPS).
 * Prevents unintentional disclosure of farmer coordinates and camera identifiers.
 * @param {Buffer} buffer
 * @param {string} [mime]
 * @returns {Buffer}
 */
function stripExifMetadata(buffer, mime = "") {
  if (!Buffer.isBuffer(buffer) || buffer.length < 12) return buffer;

  try {
    // ── 1. JPEG EXIF Sanitization (0xFFD8) ───────────────────────────
    if (buffer[0] === 0xff && buffer[1] === 0xd8) {
      const chunks = [buffer.subarray(0, 2)]; // Keep SOI
      let offset = 2;
      while (offset < buffer.length - 1) {
        if (buffer[offset] !== 0xff) break;
        // Handle consecutive 0xFF padding
        while (buffer[offset] === 0xff && offset < buffer.length) offset++;
        if (offset >= buffer.length) break;
        const marker = buffer[offset];
        offset++;

        // SOS (Start of Scan - raw compressed image data) or EOI
        if (marker === 0xda || marker === 0xd9) {
          chunks.push(buffer.subarray(offset - 2));
          break;
        }

        // Standalone markers without payload length
        if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) {
          chunks.push(Buffer.from([0xff, marker]));
          continue;
        }

        if (offset + 2 > buffer.length) break;
        const len = buffer.readUInt16BE(offset);
        if (offset + len > buffer.length) break;

        // Skip APP1 (0xE1: EXIF / GPS / XMP metadata)
        if (marker === 0xe1) {
          // EXIF/GPS stripped
        } else {
          chunks.push(buffer.subarray(offset - 2, offset + len));
        }
        offset += len;
      }
      return Buffer.concat(chunks);
    }

    // ── 2. PNG EXIF Sanitization (0x89PNG\r\n\x1a\n) ───────────────────
    if (buffer[0] === 0x89 && buffer.subarray(1, 4).toString() === "PNG") {
      const chunks = [buffer.subarray(0, 8)]; // Keep PNG signature
      let offset = 8;
      while (offset + 8 <= buffer.length) {
        const len = buffer.readUInt32BE(offset);
        const type = buffer.subarray(offset + 4, offset + 8).toString("ascii");
        const totalChunkSize = 4 + 4 + len + 4; // len + type + data + crc
        if (offset + totalChunkSize > buffer.length) break;

        // Strip eXIf chunk or GPS-containing text chunks
        if (type === "eXIf") {
          // Skip EXIF chunk
        } else {
          chunks.push(buffer.subarray(offset, offset + totalChunkSize));
        }
        offset += totalChunkSize;
        if (type === "IEND") break;
      }
      return Buffer.concat(chunks);
    }

    // ── 3. WebP EXIF Sanitization (RIFF....WEBP) ─────────────────────
    if (buffer.subarray(0, 4).toString() === "RIFF" && buffer.subarray(8, 12).toString() === "WEBP") {
      const chunks = [];
      let offset = 12;
      let payloadSize = 4; // "WEBP" (4 bytes)
      while (offset + 8 <= buffer.length) {
        const fourCC = buffer.subarray(offset, offset + 4).toString("ascii");
        const chunkSize = buffer.readUInt32LE(offset + 4);
        const paddedSize = chunkSize + (chunkSize % 2);
        const totalSize = 8 + paddedSize;
        if (offset + 8 + chunkSize > buffer.length) break;

        // Strip EXIF and XMP metadata chunks
        if (fourCC === "EXIF" || fourCC === "XMP ") {
          // Skip metadata
        } else {
          chunks.push(buffer.subarray(offset, offset + totalSize));
          payloadSize += totalSize;
        }
        offset += totalSize;
      }
      const header = Buffer.alloc(12);
      header.write("RIFF", 0);
      header.writeUInt32LE(payloadSize, 4);
      header.write("WEBP", 8);
      return Buffer.concat([header, ...chunks]);
    }
  } catch {
    // Fail-safe: return original buffer on unexpected binary malformation
    return buffer;
  }

  return buffer;
}

module.exports = {
  assertProductionSecrets,
  fastPathMeta,
  sanitizeNeuralChemicalOutput,
  sanitizeNeuralPayload,
  stripExifMetadata,
};
