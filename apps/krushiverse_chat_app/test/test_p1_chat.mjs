/**
 * P1 unit tests — history, tokens, free-tier (no Firebase)
 * Run: node --test apps/krushiverse_chat_app/test/test_p1_chat.mjs
 */

import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const {
  normalizeHistory,
  buildQueryWithHistory,
  maxTokensForIntent,
  chatCacheKey,
  evaluateFreeTier,
} = require(path.join(root, "lib", "p1_chat.js"));

describe("P1-1 history", () => {
  it("normalizes and caps turns", () => {
    const h = normalizeHistory([
      { role: "user", content: "hello" },
      { role: "system", content: "ignore" },
      { role: "assistant", content: "hi" },
      { role: "user", content: "a".repeat(800) },
    ]);
    assert.equal(h.length, 3);
    assert.equal(h[0].role, "user");
    assert.ok(h[2].content.length <= 500);
  });

  it("buildQueryWithHistory folds turns", () => {
    const q = buildQueryWithHistory("कापूस डोस?", [
      { role: "user", content: "कापूस" },
      { role: "assistant", content: "कापूस पिकाबद्दल विचारा" },
    ]);
    assert.match(q, /Previous conversation/);
    assert.match(q, /Current question: कापूस डोस\?/);
    assert.match(q, /User: कापूस/);
  });

  it("empty history returns raw query", () => {
    assert.equal(buildQueryWithHistory("x", []), "x");
  });

  it("cache key differs with history", () => {
    const a = chatCacheKey("q", []);
    const b = chatCacheKey("q", [{ role: "user", content: "before" }]);
    assert.notEqual(a, b);
  });
});

describe("P1-3 max tokens", () => {
  it("agri gets higher budget than greeting", () => {
    assert.ok(maxTokensForIntent("agri_advisory") > maxTokensForIntent("greeting"));
    assert.ok(maxTokensForIntent("agri_advisory") <= 512);
    assert.equal(maxTokensForIntent("agri_advisory"), 384);
    assert.equal(maxTokensForIntent("general"), 256);
  });
});

describe("P1-2 free tier", () => {
  it("blocks at limit", () => {
    const r = evaluateFreeTier("u1", 30, 30, { isAdmin: false });
    assert.equal(r.allowed, false);
  });

  it("admin unlimited", () => {
    const r = evaluateFreeTier("admin", 999, 30, { isAdmin: true });
    assert.equal(r.allowed, true);
    assert.equal(r.unlimited, true);
  });

  it("under limit allowed", () => {
    const r = evaluateFreeTier("u1", 5, 30);
    assert.equal(r.allowed, true);
    assert.equal(r.usage, 5);
  });
});
