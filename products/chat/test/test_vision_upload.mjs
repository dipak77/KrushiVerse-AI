import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { parseAndValidateImageBase64 } = require("../index.js");
const { chatCacheKey } = require("../lib/p1_chat.js");

// Tiny 1x1 PNG base64 (valid)
const PNG_1x1 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
// Tiny JPEG header base64 (FF D8 FF)
const JPEG_MIN = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP==";

test("parseAndValidateImageBase64 accepts valid PNG with data URI prefix", () => {
  const r = parseAndValidateImageBase64(PNG_1x1);
  assert.equal(r.valid, true);
  assert.ok(r.hash);
  assert.equal(r.mime, "image/png");
  assert.ok(r.size > 0);
});

test("parseAndValidateImageBase64 accepts valid PNG without prefix", () => {
  const raw = PNG_1x1.replace(/^data:image\/png;base64,/, "");
  const r = parseAndValidateImageBase64(raw);
  assert.equal(r.valid, true);
  assert.equal(r.mime, "image/png");
});

test("parseAndValidateImageBase64 rejects invalid base64", () => {
  const r = parseAndValidateImageBase64("not-base64!!!");
  assert.equal(r.valid, false);
});

test("parseAndValidateImageBase64 rejects too small / empty", () => {
  const r = parseAndValidateImageBase64("data:image/png;base64,abcd");
  assert.equal(r.valid, false);
});

test("parseAndValidateImageBase64 returns same hash for same image", () => {
  const a = parseAndValidateImageBase64(PNG_1x1);
  const b = parseAndValidateImageBase64(PNG_1x1);
  assert.equal(a.hash, b.hash);
});

test("chatCacheKey varies on image_hash (Issue 5 fix)", () => {
  const q = "कापूस बोंड अळी डोस";
  const h = [];
  const k1 = chatCacheKey(q, h, { has_photo: "0", image_hash: "none", uid_hash: "aaa" });
  const k2 = chatCacheKey(q, h, { has_photo: "1", image_hash: "abc123", uid_hash: "aaa" });
  const k3 = chatCacheKey(q, h, { has_photo: "1", image_hash: "xyz789", uid_hash: "aaa" });
  assert.notEqual(k1, k2);
  assert.notEqual(k2, k3);
});

test("chatCacheKey varies on uid_hash (global cache not poisoning across users)", () => {
  const q = "कापूस बोंड अळी";
  const kA = chatCacheKey(q, [], { has_photo: "1", image_hash: "h1", uid_hash: "userA" });
  const kB = chatCacheKey(q, [], { has_photo: "1", image_hash: "h1", uid_hash: "userB" });
  assert.notEqual(kA, kB);
});

test("chatCacheKey still varies on language/city as before", () => {
  const q = "पुणे हवामान";
  const k1 = chatCacheKey(q, [], { language: "mr", city: "पुणे" });
  const k2 = chatCacheKey(q, [], { language: "hi", city: "पुणे" });
  assert.notEqual(k1, k2);
});
