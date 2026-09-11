import test from "node:test";
import assert from "node:assert/strict";
import app from "../index.js";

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

  const snapshot = getTelemetrySnapshot();
  assert.ok(snapshot.totalRequests >= 2);
  assert.ok(snapshot.recentLogs.length >= 2);
  assert.ok(snapshot.statusCounts[200] >= 1);
  assert.ok(snapshot.statusCounts[429] >= 1);
  assert.ok(Number(snapshot.successRatePct) <= 100);
});
