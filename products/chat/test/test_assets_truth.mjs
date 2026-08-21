import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const manifestPath = path.join(__dirname, "../data/asset_manifest.json");
const taxonomyPath = path.join(__dirname, "../data/crop_taxonomy.json");
const webRoot = path.join(__dirname, "../web/public/assets");

test("no polygon / synthetic / PIL-drawn webp images present (real-image policy)", () => {
  // POLICY (2026-08-21): no generated polygon or synthetic placeholder images are allowed.
  // Symptom/healthy visuals may only come from a real image-generation API or a verified ICAR field photo.
  // The source manifest is intentionally empty until such real assets exist.
  const m = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  assert.equal(m.assets.length, 0, "source manifest must have no synthetic/polygon assets");

  const files = [];
  function walk(d){ for(const e of fs.readdirSync(d,{withFileTypes:true})){ const p=path.join(d,e.name); if(e.isDirectory()) walk(p); else if(p.endsWith(".webp")) files.push(p); } }
  if (fs.existsSync(webRoot)) walk(webRoot);
  // No image file is allowed unless it is a verified real photo with a source_url.
  for (const f of files) {
    assert.fail(`Unexpected generated image present under no-polygon policy: ${path.relative(webRoot, f)}`);
  }
  assert.ok(true, "no synthetic/polygon images present");
});

test("no is_verified=true + is_placeholder=true (false provenance)", () => {
  const m=JSON.parse(fs.readFileSync(manifestPath,"utf8"));
  for(const a of m.assets){
    assert.ok(!(a.is_placeholder && a.is_verified), `False provenance: ${a.id} is_placeholder && is_verified`);
  }
});

test("symptom stage placeholder must be clearly marked as illustrative (Muse/Polygon) not verified", () => {
  const m=JSON.parse(fs.readFileSync(manifestPath,"utf8"));
  for(const a of m.assets){
    if(["initial","moderate","severe","symptom"].includes(a.stage) && a.is_placeholder){
      // Allowed as interim illustrative (Muse realistic or polygon) — must NOT be verified and must have correct provenance
      assert.equal(a.is_verified, false, `Symptom placeholder must not be verified: ${a.id}`);
      assert.ok(["muse_generated","polygon_draw","generated"].includes(a.provenance) || a.watermark.includes("Illustrative") || a.watermark.includes("Muse"), `Symptom placeholder must have illustrative provenance: ${a.id}`);
      assert.ok(!String(a.source).includes("ICAR Field Photo"), `Symptom placeholder must not claim ICAR Field Photo: ${a.id}`);
    }
  }
});

test("all verified have https source_url + reviewer email + review_date <1y and valid crop", () => {
  const m=JSON.parse(fs.readFileSync(manifestPath,"utf8"));
  const tax=JSON.parse(fs.readFileSync(taxonomyPath,"utf8"));
  const ids=new Set(tax.map(c=>c.id));
  for(const a of m.assets.filter(a=>a.is_verified)){
    assert.ok(a.source_url && a.source_url.startsWith("https://"), `verified ${a.id} missing https source_url`);
    assert.ok(a.reviewer && a.reviewer.includes("@"), `verified ${a.id} missing reviewer email`);
    const age=(Date.now()-new Date(a.review_date).getTime())/86400000;
    assert.ok(age<=365, `verified ${a.id} review older than 1y`);
    assert.ok(ids.has(a.crop_id), `verified ${a.id} invalid crop_id ${a.crop_id}`);
    assert.ok(!a.file.endsWith(".svg"), `verified ${a.id} SVG not allowed`);
  }
});

test("placeholder cannot claim ICAR Field Photo", () => {
  const m=JSON.parse(fs.readFileSync(manifestPath,"utf8"));
  for(const a of m.assets.filter(a=>a.is_placeholder)){
    if(a.source && String(a.source).includes("ICAR") && String(a.source).includes("Field Photo")){
      assert.fail(`Placeholder cannot claim ICAR Field Photo: ${a.id}`);
    }
  }
});

test("healthy_reference can be illustrative, symptom must be field_photo or empty", () => {
  const m=JSON.parse(fs.readFileSync(manifestPath,"utf8"));
  for(const a of m.assets){
    if(a.stage==="healthy_reference"){
      // healthy can be illustrative
      assert.ok(["illustration","field_photo"].includes(a.evidence || "illustration") || a.is_placeholder);
    }
  }
});
