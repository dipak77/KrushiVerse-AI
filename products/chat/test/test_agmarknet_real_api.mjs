/**
 * Real-API integration tests for Agmarknet APMC live pricing.
 * Makes live HTTP calls (no mocks) to verify real APMC records are fetched,
 * normalized, district-filtered, and formatted into trilingual responses.
 */

import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const { fetchLiveAgmarknetPrices } = require(path.join(root, "lib", "agmarknet_live.js"));
const { buildMarketResponse } = require(path.join(root, "lib", "p2_routing.js"));
const { fastPathMeta } = require(path.join(root, "lib", "p0_guards.js"));

describe("Agmarknet APMC Real API Integration", () => {
  for (const [cropKey, cropName] of [
    ["soybean", "Soybean"],
    ["cotton", "Cotton"],
    ["onion", "Onion"],
    ["gram", "Gram"],
  ]) {
    it(`fetches live Maharashtra APMC records for ${cropName}`, async () => {
      const res = await fetchLiveAgmarknetPrices({
        cropKey,
        cropName,
        state: "Maharashtra",
        limit: 5,
      });
      assert.ok(res, `Expected non-null live result for ${cropName}`);
      assert.equal(res.sourceMode, "live");
      assert.ok(Array.isArray(res.records) && res.records.length > 0, `Expected >=1 live record for ${cropName}`);

      const first = res.records[0];
      assert.ok(first.mandi && first.mandi.length > 1, "Expected mandi name");
      assert.equal(typeof first.modal_price_rs_quintal, "number");
      assert.ok(first.modal_price_rs_quintal > 0, "Expected positive modal price");
      assert.ok(first.arrival_date && first.arrival_date.length > 0, "Expected arrival_date");
      assert.equal(first.source_mode, "live");

      // Verify end-to-end formatting in Marathi, Hindi, and English
      for (const language of ["mr", "hi", "en"]) {
        const formatted = buildMarketResponse({
          query: `${cropName} mandi rate`,
          records: res.records,
          sourceMode: res.sourceMode,
          fastPathMeta,
          language,
        });
        assert.equal(formatted.premium.meta.source_mode, "live");
        assert.ok(formatted.premium.meta.n_records > 0);
        assert.ok(formatted.answer.includes(String(first.modal_price_rs_quintal)));
      }
    });
  }
});
