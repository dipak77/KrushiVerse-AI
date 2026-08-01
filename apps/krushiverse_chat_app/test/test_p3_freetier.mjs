import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const {
  freeTierDocId,
  evaluateFreeTierUsage,
  snapshotFromUsage,
  dayKeyUtc,
} = require(path.join(root, "lib", "p3_freetier.js"));

describe("P3 free-tier pure helpers", () => {
  it("day key format", () => {
    assert.match(dayKeyUtc(new Date("2026-08-01T12:00:00Z")), /^20260801$/);
  });

  it("stable doc id", () => {
    const a = freeTierDocId("user-1", "20260801");
    const b = freeTierDocId("user-1", "20260801");
    assert.equal(a, b);
    assert.match(a, /^free_[a-f0-9]+_day_20260801$/);
  });

  it("blocks at limit", () => {
    const r = evaluateFreeTierUsage(30, 30);
    assert.equal(r.allowed, false);
  });

  it("allows under limit", () => {
    const r = evaluateFreeTierUsage(5, 30);
    assert.equal(r.allowed, true);
  });

  it("snapshot remaining", () => {
    const s = snapshotFromUsage(10, 30, false);
    assert.equal(s.remaining, 20);
  });
});
