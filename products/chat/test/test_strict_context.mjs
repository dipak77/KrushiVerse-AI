import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { extractCropFromUserMessage, getStructuredContext, isFollowUpQuery } = require("../lib/crop_context_extractor.js");
const { extractCropId } = require("../lib/p1_chat.js");

// Strict substring tests
test("price should NOT match rice", () => {
  assert.equal(extractCropFromUserMessage("what is the price of cotton"), "cotton");
  assert.equal(extractCropFromUserMessage("price"), null);
  assert.equal(extractCropFromUserMessage("sacrifice"), null);
  // Ensure rice only matches word boundary
  assert.equal(extractCropFromUserMessage("rice blast"), "rice");
  assert.equal(extractCropFromUserMessage("what is the price?"), null);
});

test("future should NOT match tur", () => {
  assert.equal(extractCropFromUserMessage("future of farming"), null);
  assert.equal(extractCropFromUserMessage("culture of farming"), null);
  assert.equal(extractCropFromUserMessage("picture of crop"), null);
  assert.equal(extractCropFromUserMessage("तूर लागवड"), "tur");
  assert.equal(extractCropFromUserMessage("tur wilt"), "tur");
});

test("program should NOT match gram", () => {
  assert.equal(extractCropFromUserMessage("program for farmers"), null);
  assert.equal(extractCropFromUserMessage("Instagram program"), null);
  assert.equal(extractCropFromUserMessage("हरभरा घाटे अळी"), "gram");
  assert.equal(extractCropFromUserMessage("gram pod borer"), "gram");
});

test("धन्यवाद after soybean should NOT inherit soybean", () => {
  const history = [{role:"user", content:"सोयाबीन पिवळा मोझॅक उपाय"}, {role:"assistant", content:"सोयाबीन माहिती"}, {role:"user", content:"धन्यवाद"}];
  const ctx = getStructuredContext(history, "धन्यवाद");
  assert.equal(ctx.last_crop_id, "soybean"); // last crop is still soybean from history
  assert.equal(ctx.is_follow_up, false);
  // धन्यवाद itself should not be considered follow-up needing enrichment
  assert.equal(isFollowUpQuery("धन्यवाद", history), false);
});

test("नमस्कार after cotton should NOT be cotton नमस्कार", () => {
  const history = [{role:"user", content:"कापूस बोंड अळी"}, {role:"assistant", content:"info"}];
  const ctx = getStructuredContext([...history, {role:"user", content:"नमस्कार"}], "नमस्कार");
  assert.equal(ctx.is_follow_up, false);
  assert.equal(ctx.enriched_query, "नमस्कार");
});

test("per acre after cotton SHOULD be follow-up", () => {
  const history = [{role:"user", content:"कापूस बोंड अळी"}, {role:"assistant", content:"info"}];
  const ctx = getStructuredContext(history, "प्रति एकर किती?");
  assert.equal(ctx.is_follow_up, true);
  assert.equal(ctx.enriched_query, "cotton प्रति एकर किती?");
});

test("cotton spacing should be detected as cotton", () => {
  assert.equal(extractCropFromUserMessage("cotton spacing"), "cotton");
  assert.equal(extractCropFromUserMessage("कापूस लागवड अंतर"), "cotton");
});

test("Marathi inflected crop names still extract (सोयाबीनवरील, कापसावर)", () => {
  assert.equal(extractCropFromUserMessage("सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?"), "soybean");
  assert.equal(extractCropFromUserMessage("कापसावर बोंड अळी"), "cotton");
});

test("legacy p1_chat extractCropId also uses word boundaries", () => {
  assert.equal(extractCropId("price of cotton"), "cotton");
  assert.equal(extractCropId("future farming"), null);
  assert.equal(extractCropId("program"), null);
});
