/**
 * P0 unit tests — pure guards (no Firebase / no server start)
 * Run: node --test apps/krushiverse_chat_app/test/test_p0_guards.mjs
 */

import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const { assertProductionSecrets, fastPathMeta } = require(path.join(root, "lib", "p0_guards.js"));

describe("P0-2 assertProductionSecrets", () => {
  it("allows development with placeholder secrets", () => {
    const r = assertProductionSecrets({
      nodeEnv: "development",
      internalKey: "changeme-internal-key-production",
      adminSecret: "changeme-admin-secret-production",
    });
    assert.equal(r.ok, true);
    assert.equal(r.skipped, true);
  });

  it("refuses production with changeme secrets", () => {
    const r = assertProductionSecrets({
      nodeEnv: "production",
      internalKey: "changeme-internal-key-production",
      adminSecret: "real-enough-secret-value-32chars!!",
      allowInsecure: false,
    });
    assert.equal(r.ok, false);
    assert.ok(r.secrets.includes("INTERNAL_KEY"));
  });

  it("refuses production when both placeholders", () => {
    const r = assertProductionSecrets({
      nodeEnv: "production",
      internalKey: "changeme",
      adminSecret: "changeme",
      allowInsecure: false,
    });
    assert.equal(r.ok, false);
    assert.ok(r.secrets.includes("INTERNAL_KEY"));
    assert.ok(r.secrets.includes("ADMIN_SECRET"));
  });

  it("allows production with real secrets", () => {
    const r = assertProductionSecrets({
      nodeEnv: "production",
      internalKey: "a".repeat(40),
      adminSecret: "b".repeat(40),
      allowInsecure: false,
    });
    assert.equal(r.ok, true);
  });

  it("allows insecure override only when flagged", () => {
    const r = assertProductionSecrets({
      nodeEnv: "production",
      internalKey: "changeme",
      adminSecret: "changeme",
      allowInsecure: true,
    });
    assert.equal(r.ok, true);
    assert.equal(r.reason, "allow_insecure_override");
  });
});

describe("P0-3 fastPathMeta honest labels", () => {
  it("never claims neural checkpoint", () => {
    const m = fastPathMeta({
      intent: "weather_weekly",
      mode: "weather_live",
      latency_ms: 120,
      cache_hit: false,
    });
    assert.equal(m.neural, false);
    assert.equal(m.model_name, "node-fast-path");
    assert.equal(m.model_variant, "cache");
    assert.equal(m.checkpoint, null);
    assert.equal(m.device, "node-cache");
    assert.equal(m.source, "node_gateway_fast_path");
    assert.ok(!String(m.model_name).includes("18.12M"));
    assert.ok(!String(m.checkpoint || "").includes("checkpoint_sft"));
  });

    it("marks identity cache as non-neural", () => {
    const m = fastPathMeta({ intent: "identity", mode: "identity_cache", latency_ms: 5 });
    assert.equal(m.cache_hit, true);
    assert.equal(m.intent, "identity");
    assert.match(m.note, /no GPU/i);
  });
});

const { sanitizeNeuralChemicalOutput, sanitizeNeuralPayload } = require(path.join(root, "lib", "p0_guards.js"));

describe("P0-4 Neural Chemical Dose Sanitizer", () => {
  it("strips numeric chemical pump doses consistently without regex statefulness", () => {
    const input = "कापूस बोंड अळीसाठी कोराजन 6 ml प्रति 15 l फवारा.";
    // Call multiple times in succession to verify non-stateful regex execution
    const out1 = sanitizeNeuralChemicalOutput(input);
    const out2 = sanitizeNeuralChemicalOutput(input);
    const out3 = sanitizeNeuralChemicalOutput(input);

    assert.ok(out1.includes("CIBRC लेबल शिफारशीनुसार"));
    assert.ok(!out1.includes("6 ml प्रति 15 l"));
    assert.equal(out1, out2);
    assert.equal(out2, out3);
  });

  it("recursively sanitizes complex neural payload objects", () => {
    const payload = {
      answer: "Spray emamectin 4 g per 15 L on soybean.",
      premium: {
        direct_answer: "Spray chlorantraniliprole 10 ml/pump.",
        sections: [{ title: "Dose", content: "Use coragen 6 ml प्रति पंप." }]
      }
    };
    const sanitized = sanitizeNeuralPayload(payload);
    assert.ok(!sanitized.answer.includes("4 g per 15 L"));
    assert.ok(!sanitized.premium.direct_answer.includes("10 ml/pump"));
    assert.ok(!sanitized.premium.sections[0].content.includes("6 ml प्रति पंप"));
  });
});
