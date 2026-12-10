/**
 * Admin observability backend: real-DB-only stats, lake inventory honesty.
 * No fabricated numbers — absent data yields nulls, never estimates.
 */
import { describe, it, test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const app = require("../index.js");

const { isAdminUser, recordTelemetry, getTelemetrySnapshot } = app;

test("isAdminUser: denies null or unauthenticated user", () => {
  assert.equal(isAdminUser({}), false);
  assert.equal(isAdminUser({ user: null }), false);
});

test("isAdminUser: grants access to haranedipak@gmail.com", () => {
  assert.equal(isAdminUser({ user: { email: "haranedipak@gmail.com", uid: "user123" } }), true);
  assert.equal(isAdminUser({ user: { email: "  Haranedipak@gmail.com ", uid: "user123" } }), true);
});

test("isAdminUser: denies non-admin email", () => {
  assert.equal(isAdminUser({ user: { email: "farmer123@gmail.com", uid: "user456" } }), false);
  assert.equal(isAdminUser({ user: { email: "attacker@gmail.com", uid: "evil" } }), false);
});

test("isAdminUser: honors role: admin or admin claim", () => {
  assert.equal(isAdminUser({ user: { email: "custom@example.com", role: "admin", uid: "adm" } }), true);
  assert.equal(isAdminUser({ user: { email: "custom2@example.com", admin: true, uid: "adm2" } }), true);
});

test("telemetry: records requests and computes metrics accurately", () => {
  recordTelemetry({
    timestamp: new Date().toISOString(),
    requestId: "test-req-1",
    method: "POST",
    endpoint: "/api/chat",
    statusCode: 200,
    latencyMs: 50,
    intent: "weather",
    model: "fast-path",
    cached: false,
  });

  recordTelemetry({
    timestamp: new Date().toISOString(),
    requestId: "test-req-2",
    method: "POST",
    endpoint: "/api/chat",
    statusCode: 429,
    latencyMs: 10,
    intent: "crop",
    model: "none",
    cached: false,
  });

  recordTelemetry({
    timestamp: new Date().toISOString(),
    requestId: "test-req-state",
    method: "POST",
    endpoint: "/api/chat",
    statusCode: 200,
    latencyMs: 42,
    intent: "crop_disease",
    model: "farmer_proxy",
    cached: false,
    trace_events: [{ node: "node_tool_worker", duration_ms: 15, status: "ok" }],
    safety_violations: [{ code: "CHEMICAL_UNGROUNDED", severity: "HIGH" }],
    grounding: { numerals_supported: true, sources_retrieved: true, status: "grounded" },
    finalAnswer: "सोयाबीनवरील कीड नियंत्रण सल्ला",
    tokens_in: 25,
    tokens_out: 120,
    tokensIn: 25,
    tokensOut: 120,
    cost_usd: 0.00015,
    costUsd: 0.00015,
  });

  const snapshot = getTelemetrySnapshot();
  assert.ok(snapshot.totalRequests >= 3);
  assert.ok(snapshot.recentLogs.length >= 3);
  assert.ok(snapshot.statusCounts[200] >= 2);
  assert.ok(snapshot.statusCounts[429] >= 1);
  assert.ok(Number(snapshot.successRatePct) <= 100);

  const stateLog = snapshot.recentLogs.find((l) => l.requestId === "test-req-state");
  assert.ok(stateLog);
  assert.equal(stateLog.trace_events.length, 1);
  assert.equal(stateLog.trace_events[0].node, "node_tool_worker");
  assert.equal(stateLog.safety_violations.length, 1);
  assert.equal(stateLog.safety_violations[0].code, "CHEMICAL_UNGROUNDED");
  assert.equal(stateLog.grounding.status, "grounded");
  assert.equal(stateLog.finalAnswer, "सोयाबीनवरील कीड नियंत्रण सल्ला");
  assert.equal(stateLog.tokens_in, 25);
  assert.equal(stateLog.tokens_out, 120);
  assert.equal(stateLog.cost_usd, 0.00015);
});

describe("computeFeedbackStats measures rows, never invents", () => {
  it("computes totals, corrections, average and low counts", () => {
    const s = app.computeFeedbackStats([
      { rating: 2 },
      { rating: 5, correction: "x", used_in_delta: true },
      { rating: null },
      {},
    ]);
    assert.equal(s.total, 4);
    assert.equal(s.unused, 3);
    assert.equal(s.with_correction, 1);
    assert.equal(s.avg_rating, 3.5);
    assert.equal(s.low_rating_count, 1);
    assert.equal(s.computed_live, true);
  });

  it("empty input yields empty stats, not zeros dressed as data", () => {
    const s = app.computeFeedbackStats([]);
    assert.equal(s.total, 0);
    assert.equal(s.avg_rating, null);
  });

  it("ignores out-of-range ratings", () => {
    const s = app.computeFeedbackStats([{ rating: 99 }, { rating: 0 }, { rating: 4 }]);
    assert.equal(s.avg_rating, 4);
    assert.equal(s.low_rating_count, 0);
  });
});

describe("lakeFileInventory reports existence honestly", () => {
  it("returns one row per curated path with exists flags", () => {
    const inv = app.lakeFileInventory();
    assert.ok(Array.isArray(inv) && inv.length >= 10);
    for (const row of inv) {
      assert.equal(typeof row.path, "string");
      assert.equal(typeof row.exists, "boolean");
      if (row.exists) {
        assert.ok(typeof row.bytes === "number" && row.bytes >= 0);
        assert.ok(typeof row.mtime === "string");
      } else {
        assert.equal(row.rows, null);
      }
    }
  });

  it("feedback.jsonl row count matches the real file when present", () => {
    const fs = require("fs");
    const path = require("path");
    const { fileURLToPath } = require("url");
    const here = path.dirname(fileURLToPath(import.meta.url));
    const abs = path.resolve(here, "../../../data/lake/feedback/feedback.jsonl");
    const inv = app.lakeFileInventory();
    const row = inv.find((r) => r.path.endsWith("feedback/feedback.jsonl"));
    if (!fs.existsSync(abs)) {
      assert.equal(row.exists, false);
      return;
    }
    const lines = fs.readFileSync(abs, "utf8").split("\n").filter(Boolean).length;
    assert.equal(row.exists, true);
    assert.equal(row.rows, lines);
  });
});


test("security: isAdminUser rejects unverified admin email claims", () => {
  assert.equal(
    isAdminUser({ user: { email: "haranedipak@gmail.com", email_verified: false, uid: "unverif" } }),
    false
  );
  assert.equal(
    isAdminUser({ user: { email: "haranedipak@gmail.com", email_verified: true, uid: "verif" } }),
    true
  );
});

test("security: recordTelemetry masks email and scrubs phone/Aadhaar PII", () => {
  recordTelemetry({
    timestamp: new Date().toISOString(),
    requestId: "sec-pii-1",
    method: "POST",
    endpoint: "/api/chat",
    statusCode: 200,
    latencyMs: 12,
    email: "farmer.patil@gmail.com",
    querySnippet: "Call me at 9876543210 or 1234 5678 9012",
    fullQuery: "My email farmer.patil@gmail.com phone 9876543210",
    finalAnswer: "Contact farmer.patil@gmail.com",
  });
  const snap = getTelemetrySnapshot();
  const row = snap.recentLogs.find((l) => l.requestId === "sec-pii-1");
  assert.ok(row);
  assert.equal(row.email, "f***@gmail.com");
  assert.ok(!row.querySnippet.includes("9876543210"));
  assert.ok(!row.fullQuery.includes("farmer.patil@gmail.com"));
  assert.ok(!row.finalAnswer.includes("farmer.patil@gmail.com"));
});

test("security: parseAndValidateImageBase64 blocks >50MP PNG decompression bomb headers", () => {
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(25);
  ihdr.writeUInt32BE(13, 0);
  ihdr.write("IHDR", 4, "ascii");
  ihdr.writeUInt32BE(10000, 8); // 10000 x 10000 = 100 MP > 50 MP limit
  ihdr.writeUInt32BE(10000, 12);
  ihdr[16] = 8;
  ihdr[17] = 2;
  const fakeBomb = Buffer.concat([sig, ihdr, Buffer.alloc(64)]);
  const res = app.parseAndValidateImageBase64(`data:image/png;base64,${fakeBomb.toString("base64")}`);
  assert.equal(res.valid, false);
  assert.match(res.error || "", /50 MP/i);
});

test("security: infer_auth returns clean headers locally without metadata crash", async () => {
  const { getInferAuthHeaders } = require("../lib/infer_auth.js");
  const prevK = process.env.K_SERVICE;
  delete process.env.K_SERVICE;
  try {
    const hdrs = await getInferAuthHeaders("https://krushi-infer.example.run.app/infer", "rot-key-123");
    assert.equal(hdrs["X-Internal-Key"], "rot-key-123");
    assert.equal(hdrs.Authorization, undefined);
  } finally {
    if (prevK !== undefined) process.env.K_SERVICE = prevK;
  }
});
