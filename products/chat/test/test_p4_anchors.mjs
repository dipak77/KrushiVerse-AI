import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const {
  skillChatPayload,
  isDegenerateNeuralAnswer,
  matchSkillAnswer,
} = require("../lib/p4_anchors.js");

test("sugarcane clay irrigation anchor", () => {
  const q = "ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?";
  const p = skillChatPayload(q);
  assert.ok(p);
  assert.match(p.answer, /12/);
  assert.match(p.answer, /15/);
  assert.equal(p.mode, "phase_f_skill_anchor");
  assert.equal(p.neural_used, false);
});

test("cotton drip anchor", () => {
  const p = skillChatPayload("उन्हाळ्यात कापसाला ठिबक किती तास?");
  assert.ok(p);
  assert.match(p.answer, /2-3/);
});

test("degenerate neural detector", () => {
  assert.equal(
    isDegenerateNeuralAnswer("all suitable Major suitable elongated Shoestring suitable"),
    true
  );
  assert.equal(
    isDegenerateNeuralAnswer("ऊस चिकण मातीत 12 ते 15 दिवसांनी पाणी द्यावे. पाणी साचू देऊ नये."),
    false
  );
});

test("no false positive on empty unrelated", () => {
  assert.equal(matchSkillAnswer("hello world only", ""), null);
});
