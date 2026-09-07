import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { sanitizeSessionMessages, fitSessionBytes, writeSessionAtomically } = require("../index.js");

test("session persistence caps messages and untrusted fields", () => {
  const messages = Array.from({ length: 80 }, (_, index) => ({
    role: index % 2 ? "assistant" : "user",
    id: `msg_${index}`,
    content: "x".repeat(5000),
    data: {
      answer: "a".repeat(5000),
      unexpected: { deeply: { nested: "drop me" } },
      premium: {
        sections: Array.from({ length: 20 }, () => ({ title: "t", content: "c".repeat(2000) })),
        images: [{ url: "/leaf.svg", title: "Leaf", stage: "invalid" }],
        meta: { neural: true, secret: "drop me" },
      },
    },
  }));

  const sanitized = sanitizeSessionMessages(messages);
  assert.equal(sanitized.length, 60);
  assert.equal(sanitized[0].content.length, 4000);
  assert.equal(sanitized[0].data.premium.sections.length, 8);
  assert.equal(sanitized[0].data.premium.images[0].stage, "reference");
  assert.equal("unexpected" in sanitized[0].data, false);
  assert.equal("secret" in sanitized[0].data.premium.meta, false);
});

test("session sanitizer rejects empty content and non-array inputs", () => {
  assert.deepEqual(sanitizeSessionMessages(null), []);
  assert.deepEqual(sanitizeSessionMessages("not an array"), []);
  assert.deepEqual(sanitizeSessionMessages([{ role: "user", content: "" }]), []);
  assert.deepEqual(sanitizeSessionMessages([{ role: "user", content: "  " }]), []);
  
  const valid = sanitizeSessionMessages([{ role: "user", content: "कापूस कीड व्यवस्थापन" }]);
  assert.equal(valid.length, 1);
  assert.equal(valid[0].content, "कापूस कीड व्यवस्थापन");
});

test("F13: error turns remain errors with stable metadata", () => {
  const out = sanitizeSessionMessages([{
    role: "error",
    content: "timeout",
    id: "err-1",
    timestamp: 1700000000000,
    failedQuery: "dose?",
    error: true,
  }]);
  assert.equal(out.length, 1);
  assert.equal(out[0].role, "error");
  assert.equal(out[0].id, "err-1");
  assert.equal(out[0].timestamp, 1700000000000);
  assert.equal(out[0].failedQuery, "dose?");
  assert.equal(out[0].error, true);
});

test("F13: unknown roles fall back to user, timestamps preserved", () => {
  const out = sanitizeSessionMessages([
    { role: "system", content: "hi", timestamp: 123 },
    { role: "user", content: "q", imageUrl: "data:image/webp;base64,AAAA", image_hash: "h1" },
  ]);
  assert.equal(out[0].role, "user");
  assert.equal(out[0].timestamp, 123);
  assert.equal(out[1].imageUrl, "data:image/webp;base64,AAAA");
  assert.equal(out[1].image_hash, "h1");
});

test("F13: fitSessionBytes sheds images but keeps text and retry queries", () => {
  const big = "data:image/webp;base64," + "A".repeat(500000);
  const msgs = sanitizeSessionMessages([
    { role: "user", content: "leaf?", imageUrl: big, failedQuery: "dose?" },
    { role: "user", content: "other?", imageUrl: big },
  ]);
  const fitted = fitSessionBytes(msgs, 900000);
  assert.ok(Buffer.byteLength(JSON.stringify(fitted), "utf8") <= 900000);
  assert.equal(fitted[0].content, "leaf?");
  assert.equal(fitted[0].failedQuery, "dose?");
  assert.equal(fitted[1].content, "other?");
});

test("W1: session writer rejects stale revisions and tombstones inside the transaction", async () => {
  const ref = { data: { ownerUid: "u1", revision: 200, messages: [{ content: "new" }] } };
  const runTransaction = async (callback) => callback({
    get: async () => ({ exists: true, data: () => ref.data }),
    set: (_ref, payload) => { ref.data = { ...ref.data, ...payload }; },
  });
  await assert.rejects(
    () => writeSessionAtomically({ ref, uid: "u1", messages: [{ content: "old" }], revision: 100, runTransaction }),
    (err) => err.code === "stale_session_revision",
  );
  ref.data = { ownerUid: "u1", deleted: true, revision: 200 };
  await assert.rejects(
    () => writeSessionAtomically({ ref, uid: "u1", messages: [{ content: "late" }], revision: 300, runTransaction }),
    (err) => err.code === "session_deleted",
  );
});

test("W9: byte fitting removes rich payloads and retains a document below the limit", () => {
  const messages = Array.from({ length: 60 }, () => ({
    role: "assistant",
    content: "क".repeat(4000),
    data: { answer: "क".repeat(4000), answer_clean: "क".repeat(4000), premium: { direct_answer: "क".repeat(4000) } },
  }));
  const fitted = fitSessionBytes(sanitizeSessionMessages(messages), 900000);
  assert.ok(Buffer.byteLength(JSON.stringify(fitted), "utf8") <= 900000);
  assert.ok(fitted.every((m) => m.content));
});
