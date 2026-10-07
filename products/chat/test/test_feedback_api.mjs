/**
 * Chat feedback ingestion: pure row builder + the admin stats it feeds.
 * No network, no fs writes — only buildFeedbackRow / computeFeedbackStats.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { buildFeedbackRow, computeFeedbackStats } = require("../index.js");

test("valid up verdict yields rating 5 and preserved ids", () => {
  const { row, error } = buildFeedbackRow({
    verdict: "up",
    sessionId: "sess_abc-123",
    messageId: "msg_01XYZ",
    language: "mr",
    traceId: "trace-1",
  }, "uid_1");
  assert.equal(error, undefined);
  assert.equal(row.verdict, "up");
  assert.equal(row.rating, 5);
  assert.equal(row.used_in_delta, false);
  assert.equal(row.session_id, "sess_abc-123");
  assert.equal(row.message_id, "msg_01XYZ");
  assert.equal(row.uid, "uid_1");
  assert.equal(row.source, "chat_web");
  assert.ok(!Number.isNaN(Date.parse(row.ts)));
});

test("valid down verdict yields rating 2 (needs_review path)", () => {
  const { row, error } = buildFeedbackRow({
    verdict: "down",
    sessionId: "s1",
    messageId: "m1",
  }, "uid_2");
  assert.equal(error, undefined);
  assert.equal(row.verdict, "down");
  assert.equal(row.rating, 2);
  assert.equal(row.used_in_delta, false);
});

test("missing or invalid verdict is rejected", () => {
  assert.deepEqual(buildFeedbackRow({ sessionId: "s1", messageId: "m1" }, "u"), { error: "invalid_verdict" });
  assert.deepEqual(buildFeedbackRow({ verdict: "meh", sessionId: "s1", messageId: "m1" }, "u"), { error: "invalid_verdict" });
  assert.deepEqual(buildFeedbackRow(null, "u"), { error: "invalid_verdict" });
});

test("malformed session/message ids are rejected", () => {
  assert.deepEqual(
    buildFeedbackRow({ verdict: "up", sessionId: "bad id!", messageId: "m1" }, "u"),
    { error: "invalid_ids" },
  );
  assert.deepEqual(
    buildFeedbackRow({ verdict: "up", sessionId: "s1", messageId: "../../etc" }, "u"),
    { error: "invalid_ids" },
  );
  assert.deepEqual(
    buildFeedbackRow({ verdict: "down", sessionId: "", messageId: "m1" }, "u"),
    { error: "invalid_ids" },
  );
});

test("comment is truncated to 500 chars, unknown language falls back to mr", () => {
  const { row } = buildFeedbackRow({
    verdict: "down",
    sessionId: "s1",
    messageId: "m1",
    comment: "x".repeat(900),
    language: "xx-invalid",
  }, "u");
  assert.equal(row.correction.length, 500);
  assert.equal(row.language, "mr");

  const blank = buildFeedbackRow({ verdict: "up", sessionId: "s1", messageId: "m1", comment: "   " }, "u").row;
  assert.equal(blank.correction, null);

  const en = buildFeedbackRow({ verdict: "up", sessionId: "s1", messageId: "m1", language: "en" }, "u").row;
  assert.equal(en.language, "en");
});

test("built rows feed computeFeedbackStats exactly as the admin Feedback tab reads them", () => {
  const rowUp = buildFeedbackRow({ verdict: "up", sessionId: "s1", messageId: "m1" }, "u").row;
  const rowDown = buildFeedbackRow({ verdict: "down", sessionId: "s1", messageId: "m2" }, "u").row;
  const s = computeFeedbackStats([rowUp, rowDown]);
  assert.equal(s.total, 2);
  assert.equal(s.avg_rating, 3.5);
  assert.equal(s.low_rating_count, 1);
  assert.equal(s.unused, 2);
  assert.equal(s.computed_live, true);
});
