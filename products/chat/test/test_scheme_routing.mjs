/**
 * Scheme intent routing — Marathi inflections and PM-Kisan spellings.
 * Regression: "PM-Kisan योजनेची माहिती द्या" classified as `general` and
 * missed the scheme fast-path / graph scheme tools.
 */
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const app = require("../index.js");

describe("scheme intent covers inflections and PM-Kisan spellings", () => {
  const cases = [
    "पीक विमा योजना माहिती हवी",
    "PM-Kisan योजनेची माहिती द्या",
    "योजनेसाठी अर्ज कसा करावा",
    "योजनेचा लाभ कोणाला मिळतो",
    "pm-kisan benefits",
    "pmkisan status",
    "pm kisan installment date",
  ];
  for (const q of cases) {
    it(`routes ${JSON.stringify(q.slice(0, 28))} to scheme`, () => {
      assert.equal(app.classifyIntent(q).intent, "scheme");
    });
  }

  it("does not hijack unrelated crop queries", () => {
    assert.equal(app.classifyIntent("कापूस बोंड अळी उपाय सांगा").intent, "agri_advisory");
    assert.equal(app.classifyIntent("नमस्कार").intent, "greeting");
  });
});

describe("romanized Marathi/Hindi farm queries route correctly", () => {
  const agri = [
    "namaskar, favarani kashi karavi",
    "pavsa nantar favarani karavi ka",
    "kapus rog niyantran kasa karava",
    "paus padel ka",
  ];
  for (const q of agri) {
    it(`routes ${JSON.stringify(q.slice(0, 30))} to a farm intent`, () => {
      assert.notEqual(app.classifyIntent(q).intent, "general", q);
    });
  }

  it("paus padel ka -> weather_weekly", () => {
    assert.equal(app.classifyIntent("paus padel ka").intent, "weather_weekly");
  });

  it("pavsa+spray -> agri_advisory (spray timing, not just weather)", () => {
    assert.equal(app.classifyIntent("pavsa nantar favarani karavi ka").intent, "agri_advisory");
  });

  it("tula koni banavle -> identity", () => {
    assert.equal(app.classifyIntent("tula koni banavle").intent, "identity");
  });

  it("namaskar alone stays greeting", () => {
    assert.equal(app.classifyIntent("namaskar").intent, "greeting");
  });

  it("plain English stays general (no false positives)", () => {
    assert.equal(app.classifyIntent("suitcase chain").intent, "general");
    assert.equal(app.classifyIntent("pause the video").intent, "general");
  });
});

describe("scheme fast-path cards", () => {
  it("matches hyphenated scheme names", () => {
    const r = app.getSchemeFastPath("pm-kisan benefits");
    assert.equal(r.premium.meta.scheme_id, "pm_kisan");
  });

  it("every card carries a verify-current-amounts pointer", () => {
    for (const q of ["pm-kisan benefits", "नमो शेतकरी हप्ता", "some unknown scheme xyz"]) {
      const r = app.getSchemeFastPath(q);
      const titles = (r.premium.sections || []).map((s) => s.title);
      assert.ok(titles.some((t) => t.includes("अद्ययावत")), q);
    }
  });

  it("does not mutate the shared knowledge map across calls", () => {
    const before = app.getSchemeFastPath("pm-kisan benefits").premium.sections.length;
    app.getSchemeFastPath("pm-kisan benefits");
    app.getSchemeFastPath("pm-kisan benefits");
    const after = app.getSchemeFastPath("pm-kisan benefits").premium.sections.length;
    assert.equal(before, after);
  });
});
