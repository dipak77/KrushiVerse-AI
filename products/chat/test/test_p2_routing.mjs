/**
 * P2 unit tests — market intent, farmer mapping
 */

import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const {
  isMarketQuery,
  classifyIntentP2,
  buildMarketResponse,
  shouldProxyToFarmer,
  mapFarmerContractToChat,
  normalizeMarketPayload,
  extractMarketCrop,
} = require(path.join(root, "lib", "p2_routing.js"));
const { fastPathMeta } = require(path.join(root, "lib", "p0_guards.js"));

function base(q) {
  return { intent: "agri_advisory", confidence: 0.85 };
}

describe("P2 market intent", () => {
  it("detects market queries", () => {
    assert.equal(isMarketQuery("आजचे कापूस बाजार भाव"), true);
    assert.equal(isMarketQuery("cotton APMC price"), true);
    assert.equal(isMarketQuery("कापूस बोंड अळी डोस"), false);
    assert.equal(isMarketQuery("टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?"), false);
    assert.equal(isMarketQuery("डाळिंबावरील तेल्या रोगाचा प्रादुर्भाव रोखण्यासाठी कोणती औषधे फवारावीत?"), false);
    assert.equal(isMarketQuery("शेतातील पराली व काडीकचरा न जाळता त्यापासून दर्जेदार गांडूळ खत (Vermicompost) कसे तयार करावे?"), false);
    assert.equal(isMarketQuery("प्रधानमंत्री फसल बीमा योजना (PMFBY) में ₹1 में आवेदन और 72 घंटे में क्लेम कैसे दर्ज करें?"), false);
    assert.equal(isMarketQuery("मेरे क्षेत्र में अगले २४ घंटे बारिश की क्या संभावना है?"), false);
  });

  it("does not hijack plant protection queries to market_price", () => {
    const r = classifyIntentP2("टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?", base);
    assert.equal(r.intent, "agri_advisory");
  });

  it("classifies market before agri", () => {
    const r = classifyIntentP2("कापूस बाजार भाव", base);
    assert.equal(r.intent, "market_price");
  });

  it("extracts crop", () => {
    assert.equal(extractMarketCrop("सोयाबीन भाव")?.key, "soybean");
  });

  it("builds guidance-only market response honestly", () => {
    const resp = buildMarketResponse({
      query: "कांदा बाजार भाव",
      records: null,
      sourceMode: "guidance_only",
      fastPathMeta,
    });
    assert.equal(resp.premium.meta.neural, false);
    assert.equal(resp.premium.meta.model_name, "node-fast-path");
    assert.match(resp.answer, /agmarknet|APMC|मार्गदर्शक|guidance/i);
  });

  it("builds response with records", () => {
    const resp = buildMarketResponse({
      query: "कापूस भाव",
      records: [{ mandi: "Akola", modal_price_rs_quintal: 7200, crop: "Cotton" }],
      sourceMode: "live",
      fastPathMeta,
    });
    assert.match(resp.answer, /7200/);
    assert.equal(resp.premium.meta.n_records, 1);
  });
});

describe("P2 farmer proxy mapping", () => {
  it("shouldProxyToFarmer only when enabled+url", () => {
    assert.equal(shouldProxyToFarmer("agri_advisory", { enabled: false, farmerUrl: "http://x" }), false);
    assert.equal(shouldProxyToFarmer("agri_advisory", { enabled: true, farmerUrl: "" }), false);
    assert.equal(shouldProxyToFarmer("agri_advisory", { enabled: true, farmerUrl: "http://x" }), true);
    assert.equal(shouldProxyToFarmer("greeting", { enabled: true, farmerUrl: "http://x" }), false);
  });

  it("maps Phase-7-D contract", () => {
    const chat = mapFarmerContractToChat(
      {
        schema_version: "2.0",
        kind: "crop_disease",
        answer: "निंबोळी अर्क ५%",
        model_variant: "kv-agri-18m@3.0.0",
        citations: [{ title: "ICAR" }],
        safety: { footer_applied: true },
        chat_path: "api_query",
        latency_ms: 100,
        modules: [{ id: "next", type: "action_plan", title: "Next", items: [] }],
      },
      { query: "कापूस", latencyMs: 120 }
    );
    assert.match(chat.answer, /निंबोळी/);
    assert.equal(chat.mode, "farmer_proxy");
    assert.equal(chat.premium.meta.model_variant, "kv-agri-18m@3.0.0");
    assert.equal(chat.premium.meta.neural, false); // No execution evidence was supplied.
    assert.equal(chat.schema_version, "2.0");
    assert.equal(chat.kind, "crop_disease");
    assert.equal(chat.modules[0].type, "action_plan");
    assert.ok(chat.premium.sections.some((s) => s.title.includes("स्रोत")));
  });

  it("normalizeMarketPayload", () => {
    const a = normalizeMarketPayload([{ mandi: "X", price: 1 }]);
    assert.equal(a.records.length, 1);
    const b = normalizeMarketPayload({ records: [{ a: 1 }], source_mode: "live" });
    assert.equal(b.sourceMode, "live");
  });

  it("parses Agmarknet daily feed HTML table and filters by district", () => {
    const { parseDailyFeedHtml, filterByDistrict, normalizeDataGovRecords } = require(path.join(root, "lib", "agmarknet_live.js"));
    const sampleHtml = `
      <table>
        <tr><th>Sl</th><th>State</th><th>District</th><th>Market</th><th>Commodity</th><th>Variety</th><th>Min</th><th>Max</th><th>Modal</th><th>Date</th></tr>
        <tr><td>1</td><td>Maharashtra</td><td>Nagpur</td><td>APMC Umared</td><td>Soyabean</td><td>Yellow</td><td>6800</td><td>7310</td><td>7050</td><td>12 Dec</td></tr>
        <tr><td>2</td><td>Maharashtra</td><td>Buldhana</td><td>APMC Malkapur</td><td>Soyabean</td><td>Yellow</td><td>5875</td><td>7360</td><td>7250</td><td>12 Dec</td></tr>
      </table>
    `;
    const parsed = parseDailyFeedHtml(sampleHtml, "Soybean", 10);
    assert.equal(parsed.length, 2);
    assert.equal(parsed[0].mandi, "APMC Umared");
    assert.equal(parsed[0].modal_price_rs_quintal, 7050);
    assert.equal(parsed[0].source_mode, "live");

    const nagpurOnly = filterByDistrict(parsed, "Nagpur");
    assert.equal(nagpurOnly.length, 1);
    assert.equal(nagpurOnly[0].district, "Nagpur");

    const govRows = normalizeDataGovRecords([
      { market: "Lasalgaon", district: "Nashik", state: "Maharashtra", commodity: "Onion", min_price: "1800", max_price: "2900", modal_price: "2450", arrival_date: "13/12/2026" },
    ], "Onion");
    assert.equal(govRows.length, 1);
    assert.equal(govRows[0].modal_price_rs_quintal, 2450);
    assert.equal(govRows[0].source, "data.gov.in Agmarknet");
  });

  it("localizes buildMarketResponse for English and Hindi", () => {
    const enResp = buildMarketResponse({
      query: "onion mandi price",
      records: [{ mandi: "Lasalgaon", district: "Nashik", modal_price_rs_quintal: 2450, min_price_rs_quintal: 1800, max_price_rs_quintal: 2900, arrival_date: "12 Dec", crop: "Onion" }],
      sourceMode: "live",
      fastPathMeta,
      language: "en",
    });
    assert.match(enResp.answer, /Live APMC Mandi Rates/);
    assert.match(enResp.answer, /Lasalgaon/);
    assert.match(enResp.answer, /2450/);

    const hiResp = buildMarketResponse({
      query: "प्याज मंडी भाव",
      records: [{ mandi: "Lasalgaon", district: "Nashik", modal_price_rs_quintal: 2450, crop: "Onion" }],
      sourceMode: "live",
      fastPathMeta,
      language: "hi",
    });
    assert.match(hiResp.answer, /ताज़ा APMC मंडी भाव/);
  });
});
