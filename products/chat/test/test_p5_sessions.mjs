import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { sanitizeSessionMessages } = require("../index.js");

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
