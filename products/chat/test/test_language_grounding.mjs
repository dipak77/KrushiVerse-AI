import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { detectLanguage, buildGreetingResponse } = require("../lib/p1_chat");
const { buildFarmerRequest, mapFarmerContractToChat, requiresGrounding } = require("../lib/p2_routing");
const { refineChatResponse } = require("../lib/response_schema");
const { localizedWeather, unavailableResponse } = require("../lib/localized_responses");

test("explicit language overrides query; roman detection uses words", () => {
  assert.equal(detectLanguage("कापूस फवारणी", "en"), "en");
  assert.equal(detectLanguage("cotton irrigation", "hi"), "hi");
  assert.equal(detectLanguage("cotton supply chain"), "en");
  assert.equal(detectLanguage("wheat spike"), "en");
  assert.match(buildGreetingResponse({query: "नमस्कार", language: "en"}).answer, /Hello/);
});
test("farmer request preserves disabled controls and session resume", () => {
  const body = buildFarmerRequest({query:"cotton", language:"hi", uid:"user1", session_id:"tabA", resume:"cotton", enable_web:false, use_local_llm:false});
  assert.equal(body.enable_web, false);
  assert.equal(body.use_local_llm, false);
  assert.equal(body.session_id, "tabA");
  assert.equal(body.resume, "cotton");
  assert.notEqual(body.farm_id, buildFarmerRequest({uid:"user2"}).farm_id);
  assert.equal(requiresGrounding("latest research", {enable_web:false}), true);
  assert.equal(requiresGrounding("cotton", {resume:"cotton"}), true);
});
test("graph metadata survives gateway without fake confidence or diagnosis images", () => {
  const mapped = mapFarmerContractToChat({answer:"Retrieved references", language:"en", outcome:"INTERRUPTED", session_id:"tabA", interrupt:{question:"Crop?"},
    grounding:{status:"sources_retrieved"}, trace:{neural:false}, images:[{image_url:"https://images.example/cotton.jpg", url:"https://example.org/cotton", title:"Cotton"}],
    citations:[{title:"Paper", url:"https://example.org/paper", content:"Actual excerpt", source_id:"web_1"}]});
  const result = refineChatResponse(mapped, {query:"cotton image search", language:"en"});
  assert.equal(result.outcome, "INTERRUPTED");
  assert.equal(result.session_id, "tabA");
  assert.equal(result.trace.neural, false);
  assert.equal(result.grounded, false);
  assert.equal(result.images.length, 0);
  assert.equal(result.search_images.length, 1);
  assert.equal(result.sources[0].excerpt, "Actual excerpt");
  assert.equal(result.summary.confidence.score, null);
  assert.ok(!result.modules.some(m => m.type === "stage_gallery"));
});
test("sources cannot be manufactured from a premium label", () => {
  const result = refineChatResponse({answer:"text", premium:{reference:"Planner + RAG"}, citations:[{title:"Local document"}]}, {language:"en"});
  assert.equal(result.sources.length, 1);
  assert.equal(result.sources[0].url, "");
  assert.equal(result.sources[0].publisher, "");
});
test("weather and unavailable replies honor explicit output language and missing data", () => {
  assert.match(localizedWeather("पाऊस", {}, {askCity:true}, "en").answer, /provide your city/);
  assert.match(localizedWeather("rain", {}, {askCity:true}, "hi").answer, /अपना शहर/);
  assert.equal(localizedWeather("weather", {}, {}, "en").status, "unavailable");
  assert.match(unavailableResponse("en").answer, /reliable answer/);
  const live = localizedWeather("पाऊस", {city:"Pune", days:[{date:"2026-09-10", min_temp:20,max_temp:30,precipitation:null}]}, {}, "en");
  assert.equal(live.premium.meta.forecast.total_rain_mm, null);
  assert.ok(!/[\u0900-\u097F]/.test(live.answer));
});
