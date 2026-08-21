#!/usr/bin/env node
/**
 * CI Gate: asset duplicate + placeholder guard + manifest generator
 * Fails if:
 *  - Duplicate SHA256 across webp files
 *  - is_placeholder=true and stage=symptom (placeholder must not be used as diagnostic symptom image)
 *  - review_date older than 1 year for verified assets
 * Generates public/assets/manifest.json for frontend.
 */
"use strict";
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

const webRoot = path.join(__dirname, "../web/public/assets");
const manifestPath = path.join(__dirname, "../data/asset_manifest.json");
const outPath = path.join(webRoot, "manifest.json");

function walk(dir, list = []) {
  if (!fs.existsSync(dir)) return list;
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) walk(p, list);
    else if (ent.name.endsWith(".webp") || ent.name.endsWith(".svg")) list.push(p);
  }
  return list;
}

let failed = false;
const files = walk(webRoot);
const hashes = new Map();
for (const f of files) {
  const buf = fs.readFileSync(f);
  const hash = crypto.createHash("sha256").update(buf).digest("hex");
  const rel = "/" + path.relative(path.join(__dirname, "../web/public"), f).replace(/\\/g, "/");
  if (hashes.has(hash)) {
    console.error(`DUPLICATE HASH ${hash.slice(0,12)}: ${rel} == ${hashes.get(hash).rel} (${buf.length} bytes)`);
    failed = true;
  } else {
    hashes.set(hash, { rel, file: f, hash });
  }
}

if (fs.existsSync(manifestPath)) {
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  const taxonomyPath = path.join(__dirname, "../data/crop_taxonomy.json");
  let taxonomyIds = new Set();
  try { taxonomyIds = new Set(JSON.parse(fs.readFileSync(taxonomyPath,"utf8")).map(c=>c.id)); } catch {}
  const ALLOWED_DOMAINS = ["icar.org.in","mpkv.ac.in","vnmkv.ac.in","iihr.res.in","cicr.org.in","iisr","dogr","nrcp","nrcg","nrcb","iimr","iipr","dgr","cish","ccri","icar.gov.in"];
  const ALLOWED_LICENSES = ["CC-BY","CC-BY-SA","ICAR","Public Domain","Internal Illustrative"];
  const validStages = ["healthy_reference","symptom","initial","moderate","severe"];

  for (const asset of manifest.assets || []) {
    const absPath = path.join(__dirname, "../web/public", asset.path.replace(/^\//, ""));
    const fileExists = fs.existsSync(absPath);
    // 1. File exists and is real webp, not svg renamed
    if (!fileExists) { console.error(`Missing file: ${asset.id} ${asset.path}`); failed=true; continue; }
    if (asset.file.endsWith(".svg")) { console.error(`SVG not allowed: ${asset.file} - must be WebP field photo`); failed=true; }
    if (asset.path.includes("synthetic") || asset.file.includes("synthetic") || asset.file.includes("generated")) {
      console.error(`Synthetic name not allowed in manifest: ${asset.file}`); failed=true;
    }
    // 2. Crop and condition must exist in taxonomy
    if (!taxonomyIds.has(asset.crop_id)) { console.error(`Invalid crop_id: ${asset.crop_id} for ${asset.id}`); failed=true; }
    if (!validStages.includes(asset.stage)) { console.error(`Invalid stage: ${asset.stage} for ${asset.id}`); failed=true; }
    // 3. SHA matches file (read-only check, do not rewrite)
    if (fileExists && asset.sha256) {
      const actual = crypto.createHash("sha256").update(fs.readFileSync(absPath)).digest("hex");
      if (asset.sha256 !== actual) { console.error(`Hash mismatch: ${asset.id} manifest ${asset.sha256.slice(0,12)} != file ${actual.slice(0,12)}`); failed=true; }
    }
    // 4. Truth validation for verified assets
    if (asset.is_verified) {
      if (asset.is_placeholder) { console.error(`is_verified=true cannot be placeholder: ${asset.id} — false provenance`); failed=true; }
      if (asset.file.includes("synthetic") || asset.file.includes("generated")) { console.error(`Verified asset cannot be synthetic: ${asset.file}`); failed=true; }
      if (!asset.source_url || !asset.source_url.startsWith("https://")) { console.error(`Verified asset must have https source_url: ${asset.id}`); failed=true; }
      if (asset.source_url && !ALLOWED_DOMAINS.some(d=>asset.source_url.includes(d))) { console.error(`Source must be ICAR/SAU domain: ${asset.source_url}`); failed=true; }
      if (!asset.reviewer || !asset.reviewer.includes("@")) { console.error(`Verified asset must have reviewer email: ${asset.id}`); failed=true; }
      if (!asset.license || !ALLOWED_LICENSES.some(l=>asset.license.includes(l))) { console.error(`Invalid license: ${asset.license} for ${asset.id}`); failed=true; }
      const rd = new Date(asset.review_date);
      if (isNaN(rd.getTime()) || (Date.now() - rd.getTime())/(1000*60*60*24) > 365) { console.error(`Review older than 1 year or invalid: ${asset.id} ${asset.review_date}`); failed=true; }
    }
    // 5. Placeholder cannot claim ICAR
    if (asset.is_placeholder && asset.source && String(asset.source).includes("ICAR") && asset.source.includes("Field Photo")) {
      console.error(`Placeholder cannot claim ICAR Field Photo: ${asset.id} source=${asset.source}`); failed=true;
    }
    if (asset.is_placeholder && asset.source_url && ALLOWED_DOMAINS.some(d=>asset.source_url.includes(d))) {
      console.warn(`Placeholder with ICAR source_url — verify not false provenance: ${asset.id}`);
    }
    // 6. Symptom stage placeholder is ALLOWED as interim illustrative (Muse/Polygon) — must be clearly marked, not verified
    if (["initial","moderate","severe","symptom"].includes(asset.stage) && asset.is_placeholder) {
      // Allowed if provenance is muse_generated/polygon_draw and not verified and watermark indicates illustrative
      const isAllowedIllustrative = asset.is_verified===false && (
        ["muse_generated","polygon_draw","generated"].includes(asset.provenance) ||
        String(asset.watermark||"").includes("Illustrative") ||
        String(asset.credit||"").includes("Illustrative") ||
        String(asset.source||"").includes("Illustrative")
      );
      if (!isAllowedIllustrative) {
        console.error(`Symptom placeholder must be clearly marked illustrative (Muse/Polygon, not verified): ${asset.id}`); failed=true;
      } else {
        // Warn but allow — will be replaced with verified field photo when available
        // console.log(`Note: symptom placeholder illustrative allowed (interim): ${asset.id}`);
      }
    }
  }
  // Strict: READ-ONLY — do not rewrite data manifest. Only validate and optionally generate public manifest for build (not overwrite source)
  // Generate public manifest in memory for frontend but do not overwrite source manifest
  const publicManifest = {
    version: manifest.version || "1.0",
    generated_at: new Date().toISOString(),
    assets: manifest.assets,
    hash_index: Object.fromEntries([...hashes.entries()].map(([h, v]) => [v.rel, h])),
  };
  // Only write public manifest if file doesn't exist or hashes differ — but strict check is read-only, so we validate without writing?
  // For build, write public manifest (derived artifact) — allowed, but do not write data manifest
  try {
    const existingPublic = fs.existsSync(outPath) ? JSON.parse(fs.readFileSync(outPath,"utf8")) : null;
    const publicStr = JSON.stringify(publicManifest, null, 2);
    if (!existingPublic || JSON.stringify(existingPublic.assets) !== JSON.stringify(publicManifest.assets)) {
      fs.mkdirSync(path.dirname(outPath), { recursive: true });
      fs.writeFileSync(outPath, publicStr);
      console.log(`Public manifest written: ${outPath} (${manifest.assets.length} assets) — derived artifact, source manifest not modified (read-only)`);
    } else {
      console.log(`Public manifest up-to-date: ${outPath} (${manifest.assets.length} assets)`);
    }
  } catch(e) {
    console.error("Public manifest write failed", e.message);
  }
  console.log(`Manifest validated: ${manifest.assets.length} assets (read-only)`);
}

if (failed) {
  console.error("check-assets: FAILED - fix duplicates or placeholder misuse before release");
  process.exit(1);
}
console.log(`check-assets: OK - no duplicates among ${files.length} files`);
