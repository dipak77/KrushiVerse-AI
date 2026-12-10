/**
 * Pure-Node built-in PNG decoder & spectral leaf scanner (zero native addons).
 * Used when Python/OpenCV sidecar (`PYTHON_INFER_URL` / local python3) is unavailable,
 * such as inside `node:20-slim` edge fallback or standalone Node unit tests.
 *
 * Skips tiny synthetic test fixtures (< 16x16 pixels) so fallback contract tests
 * remain deterministic and honest ("unmeasured") when no real leaf photo was analyzed.
 */

"use strict";

const zlib = require("zlib");
const crypto = require("crypto");

function paethPredictor(a, b, c) {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  if (pa <= pb && pa <= pc) return a;
  if (pb <= pc) return b;
  return c;
}

/**
 * Decode an 8-bit non-interlaced PNG buffer (colorType 0 Gray, 2 RGB, 4 GA, 6 RGBA)
 * into flat RGBA bytes. Returns null for unsupported PNG variants or <16x16 fixtures.
 */
function decodePngRgba(buf) {
  if (!Buffer.isBuffer(buf) || buf.length < 33) return null;
  if (buf[0] !== 0x89 || buf.subarray(1, 4).toString("ascii") !== "PNG") return null;

  let width = 0;
  let height = 0;
  let bitDepth = 0;
  let colorType = 0;
  let interlace = 0;
  const idatChunks = [];
  let offset = 8;

  while (offset + 8 <= buf.length) {
    const len = buf.readUInt32BE(offset);
    const type = buf.subarray(offset + 4, offset + 8).toString("ascii");
    const dataStart = offset + 8;
    const next = dataStart + len + 4;
    if (next > buf.length) break;

    if (type === "IHDR" && len >= 13) {
      width = buf.readUInt32BE(dataStart);
      height = buf.readUInt32BE(dataStart + 4);
      bitDepth = buf[dataStart + 8];
      colorType = buf[dataStart + 9];
      interlace = buf[dataStart + 12];
    } else if (type === "IDAT") {
      idatChunks.push(buf.subarray(dataStart, dataStart + len));
    } else if (type === "IEND") {
      break;
    }
    offset = next;
  }

  // Skip tiny synthetic fixtures (< 16x16), interlaced, non-8-bit, indexed, or huge bombs
  if (width < 16 || height < 16 || width * height > 12_000_000) return null;
  if (bitDepth !== 8 || interlace !== 0 || ![0, 2, 4, 6].includes(colorType)) return null;
  if (!idatChunks.length) return null;

  let inflated;
  try {
    inflated = zlib.inflateSync(Buffer.concat(idatChunks), { maxOutputLength: 64 * 1024 * 1024 });
  } catch {
    return null;
  }

  const bpp = colorType === 6 ? 4 : colorType === 2 ? 3 : colorType === 4 ? 2 : 1;
  const stride = width * bpp;
  if (inflated.length < height * (stride + 1)) return null;

  const raw = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    const filter = inflated[y * (stride + 1)];
    const rowIn = y * (stride + 1) + 1;
    const rowOut = y * stride;
    const prevOut = (y - 1) * stride;

    for (let i = 0; i < stride; i++) {
      const x = inflated[rowIn + i];
      const a = i >= bpp ? raw[rowOut + i - bpp] : 0;
      const b = y > 0 ? raw[prevOut + i] : 0;
      const c = y > 0 && i >= bpp ? raw[prevOut + i - bpp] : 0;
      let val = x;
      if (filter === 1) val = (x + a) & 0xff;
      else if (filter === 2) val = (x + b) & 0xff;
      else if (filter === 3) val = (x + ((a + b) >> 1)) & 0xff;
      else if (filter === 4) val = (x + paethPredictor(a, b, c)) & 0xff;
      raw[rowOut + i] = val;
    }
  }

  const rgba = new Uint8Array(width * height * 4);
  for (let i = 0, n = width * height; i < n; i++) {
    const src = i * bpp;
    const dst = i * 4;
    if (colorType === 6) {
      rgba[dst] = raw[src];
      rgba[dst + 1] = raw[src + 1];
      rgba[dst + 2] = raw[src + 2];
      rgba[dst + 3] = raw[src + 3];
    } else if (colorType === 2) {
      rgba[dst] = raw[src];
      rgba[dst + 1] = raw[src + 1];
      rgba[dst + 2] = raw[src + 2];
      rgba[dst + 3] = 255;
    } else if (colorType === 4) {
      rgba[dst] = rgba[dst + 1] = rgba[dst + 2] = raw[src];
      rgba[dst + 3] = raw[src + 1];
    } else {
      rgba[dst] = rgba[dst + 1] = rgba[dst + 2] = raw[src];
      rgba[dst + 3] = 255;
    }
  }

  return { width, height, data: rgba };
}

function rgbToHsvDeg(r, g, b) {
  const rn = r / 255, gn = g / 255, bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const d = max - min;
  let h = 0;
  if (d > 0) {
    if (max === rn) h = 60 * (((gn - bn) / d) % 6);
    else if (max === gn) h = 60 * ((bn - rn) / d + 2);
    else h = 60 * ((rn - gn) / d + 4);
    if (h < 0) h += 360;
  }
  const s = max === 0 ? 0 : (d / max) * 255;
  const v = max * 255;
  return [h, s, v];
}

/**
 * Analyze an RGBA pixel buffer (from Node PNG decoder or canvas ImageData).
 */
function analyzeRgbaPixels(width, height, rgba) {
  if (!width || !height || !rgba || rgba.length < width * height * 4) return null;

  // Subsample stride for very large images (> 640px) so edge analysis takes < 15ms
  const step = Math.max(1, Math.floor(Math.max(width, height) / 360));
  const sw = Math.max(4, Math.floor(width / step));
  const sh = Math.max(4, Math.floor(height / step));

  const gray = new Float32Array(sw * sh);
  let totalBright = 0;
  let vegCount = 0;
  let brownCount = 0;
  let chlorosisCount = 0;
  let rustCount = 0;
  let whiteCount = 0;
  let skinCount = 0;
  let plantCount = 0;
  let minPx = sw, maxPx = 0, minPy = sh, maxPy = 0;

  // First pass: spectral classification
  const labels = new Uint8Array(sw * sh); // 0=bg, 1=veg, 2=brown, 3=yellow, 4=rust, 5=white-cand
  for (let sy = 0; sy < sh; sy++) {
    const oy = sy * step;
    for (let sx = 0; sx < sw; sx++) {
      const ox = sx * step;
      const idx4 = (oy * width + ox) * 4;
      const a = rgba[idx4 + 3] / 255;
      const r = Math.round(rgba[idx4] * a + 255 * (1 - a));
      const g = Math.round(rgba[idx4 + 1] * a + 255 * (1 - a));
      const b = Math.round(rgba[idx4 + 2] * a + 255 * (1 - a));

      const yLum = 0.299 * r + 0.587 * g + 0.114 * b;
      const sIdx = sy * sw + sx;
      gray[sIdx] = yLum;
      totalBright += yLum;

      const exg = 2 * g - r - b;
      const cr = 128 + 0.713 * (r - yLum);
      const cb = 128 + 0.564 * (b - yLum);
      if (cr >= 133 && cr <= 173 && cb >= 77 && cb <= 127) skinCount++;

      const [hDeg, sat, val] = rgbToHsvDeg(r, g, b);
      const hCv = hDeg / 2; // 0..180 scale matching OpenCV

      if (exg > 25) {
        labels[sIdx] = 1;
        vegCount++;
      } else if (r > g + 18 && r > b && exg < -5) {
        labels[sIdx] = 2;
      } else if (hCv >= 6 && hCv <= 18 && sat >= 90 && val >= 70 && val <= 225) {
        labels[sIdx] = 4;
      } else if (hCv >= 19 && hCv <= 36 && sat >= 42 && val >= 65 && exg <= 25) {
        labels[sIdx] = 3;
      } else if (sat <= 45 && val >= 165) {
        labels[sIdx] = 5;
      }
    }
  }

  // Second pass: keep non-green lesions that are adjacent to leaf tissue (3x3 neighborhood)
  for (let sy = 0; sy < sh; sy++) {
    for (let sx = 0; sx < sw; sx++) {
      const sIdx = sy * sw + sx;
      const lbl = labels[sIdx];
      if (lbl === 1) {
        plantCount++;
        if (sx < minPx) minPx = sx;
        if (sx > maxPx) maxPx = sx;
        if (sy < minPy) minPy = sy;
        if (sy > maxPy) maxPy = sy;
        continue;
      }
      if (lbl === 5) {
        // Powdery mildew candidate must be enclosed inside leaf tissue (leaf pixels in all 4 cardinal directions)
        let up = false, down = false, left = false, right = false;
        const maxD = Math.max(sw, sh);
        for (let d = 1; d <= maxD; d++) {
          if (!up && sy - d >= 0) { const v = labels[(sy - d) * sw + sx]; if (v === 1 || v === 2 || v === 3) up = true; }
          if (!down && sy + d < sh) { const v = labels[(sy + d) * sw + sx]; if (v === 1 || v === 2 || v === 3) down = true; }
          if (!left && sx - d >= 0) { const v = labels[sy * sw + (sx - d)]; if (v === 1 || v === 2 || v === 3) left = true; }
          if (!right && sx + d < sw) { const v = labels[sy * sw + (sx + d)]; if (v === 1 || v === 2 || v === 3) right = true; }
          if (up && down && left && right) break;
        }
        if (up && down && left && right) {
          plantCount++;
          whiteCount++;
          if (sx < minPx) minPx = sx;
          if (sx > maxPx) maxPx = sx;
          if (sy < minPy) minPy = sy;
          if (sy > maxPy) maxPy = sy;
        }
        continue;
      }
      if (lbl >= 2 && lbl <= 4) {
        let nearVeg = false;
        for (let dy = -3; dy <= 3 && !nearVeg; dy++) {
          const yy = sy + dy;
          if (yy < 0 || yy >= sh) continue;
          for (let dx = -3; dx <= 3; dx++) {
            const xx = sx + dx;
            if (xx >= 0 && xx < sw && (labels[yy * sw + xx] === 1 || labels[yy * sw + xx] === 2 || labels[yy * sw + xx] === 3)) {
              nearVeg = true;
              break;
            }
          }
        }
        if (nearVeg) {
          plantCount++;
          if (lbl === 2) brownCount++;
          else if (lbl === 3) chlorosisCount++;
          else if (lbl === 4) rustCount++;
          if (sx < minPx) minPx = sx;
          if (sx > maxPx) maxPx = sx;
          if (sy < minPy) minPy = sy;
          if (sy > maxPy) maxPy = sy;
        }
      }
    }
  }

  // Laplacian variance on sampled grayscale
  let lapSum = 0;
  let lapSqSum = 0;
  let lapCount = 0;
  for (let sy = 1; sy < sh - 1; sy++) {
    for (let sx = 1; sx < sw - 1; sx++) {
      const c = gray[sy * sw + sx];
      const lap =
        gray[(sy - 1) * sw + sx] +
        gray[(sy + 1) * sw + sx] +
        gray[sy * sw + (sx - 1)] +
        gray[sy * sw + (sx + 1)] -
        4 * c;
      lapSum += lap;
      lapSqSum += lap * lap;
      lapCount++;
    }
  }
  const lapMean = lapCount > 0 ? lapSum / lapCount : 0;
  const lapVar = lapCount > 0 ? Math.max(0, lapSqSum / lapCount - lapMean * lapMean) : 0;

  const totalPx = sw * sh;
  const brightness = totalBright / totalPx;
  const vegetationRatio = vegCount / totalPx;
  const plantRatioTotal = plantCount / totalPx;
  const skinRatio = skinCount / totalPx;

  const isPlant =
    (vegetationRatio >= 0.12 || (plantRatioTotal >= 0.16 && vegetationRatio >= 0.04)) &&
    !(skinRatio > 0.32 && vegetationRatio < 0.06);

  const blurFlag = lapVar < 90.0 || Math.min(width, height) < 16;
  const exposureFlag = brightness < 42.0 ? "dark" : brightness > 225.0 ? "bright" : "ok";

  const denom = Math.max(1, plantCount);
  const necrosisPct = isPlant ? (100 * brownCount) / denom : 0;
  const chlorosisPct = isPlant ? (100 * chlorosisCount) / denom : 0;
  const rustPct = isPlant ? (100 * rustCount) / denom : 0;
  const powderyPct = isPlant ? (100 * whiteCount) / denom : 0;
  const lesionCoveragePct = isPlant
    ? Math.min(100, (100 * (brownCount + rustCount + whiteCount + chlorosisCount * 0.7)) / denom)
    : 0;

  let visualSyndrome = "early_mild_stress";
  if (!isPlant) visualSyndrome = "non_plant";
  else if (blurFlag || exposureFlag !== "ok") visualSyndrome = "low_quality_retake";
  else if (lesionCoveragePct < 1.2 && chlorosisPct < 4.5 && powderyPct < 1.8) visualSyndrome = "healthy_tissue";
  else if (powderyPct >= Math.max(necrosisPct, rustPct) && powderyPct >= 2.2) visualSyndrome = "powdery_mildew_like";
  else if (rustPct >= Math.max(necrosisPct * 0.75, powderyPct) && rustPct >= 1.8) visualSyndrome = "rust_pustule_like";
  else if (chlorosisPct >= Math.max(necrosisPct * 1.4, 8.0)) visualSyndrome = "chlorosis_mosaic_stress";
  else if (necrosisPct >= 2.5 || lesionCoveragePct >= 3.0) visualSyndrome = "necrotic_blight_spots";

  const qualityFlags = [];
  if (blurFlag) qualityFlags.push("blurry");
  if (exposureFlag === "dark") qualityFlags.push("too_dark");
  else if (exposureFlag === "bright") qualityFlags.push("overexposed");
  if (!isPlant) qualityFlags.push("no_plant_detected");
  else if (lesionCoveragePct < 1.0) qualityFlags.push("no_visible_lesion");

  const organBbox =
    isPlant && maxPx > minPx && maxPy > minPy
      ? [
          Number((minPx / sw).toFixed(3)),
          Number((minPy / sh).toFixed(3)),
          Number(((maxPx - minPx) / sw).toFixed(3)),
          Number(((maxPy - minPy) / sh).toFixed(3)),
        ]
      : [0, 0, 1, 1];

  const featVec = `${width}x${height}|${lapVar.toFixed(1)}|${brightness.toFixed(1)}|${vegetationRatio.toFixed(4)}|${lesionCoveragePct.toFixed(2)}`;
  const featuresHash = crypto.createHash("sha256").update(featVec).digest("hex").slice(0, 16);

  return {
    ok: true,
    width,
    height,
    blur_score: Number(lapVar.toFixed(2)),
    blur_flag: blurFlag,
    brightness: Number(brightness.toFixed(2)),
    exposure_flag: exposureFlag,
    vegetation_ratio: Number(vegetationRatio.toFixed(4)),
    plant_ratio_total: Number(plantRatioTotal.toFixed(4)),
    is_plant: isPlant,
    organ_type: isPlant ? "leaf" : "non_plant",
    organ_confidence: isPlant ? Number(Math.min(0.92, 0.52 + plantRatioTotal * 0.4).toFixed(3)) : 0,
    organ_bbox: organBbox,
    lesion_coverage_pct: Number(lesionCoveragePct.toFixed(2)),
    necrosis_pct: Number(necrosisPct.toFixed(2)),
    chlorosis_pct: Number(chlorosisPct.toFixed(2)),
    powdery_white_pct: Number(powderyPct.toFixed(2)),
    rust_orange_pct: Number(rustPct.toFixed(2)),
    lesion_spot_count: isPlant && lesionCoveragePct >= 1.0 ? Math.max(1, Math.round(lesionCoveragePct * 0.6)) : 0,
    spatial_pattern: !isPlant ? "none" : lesionCoveragePct < 1.2 ? "clean_foliage" : "scattered_spots",
    visual_syndrome: visualSyndrome,
    quality_flags: qualityFlags,
    advisory_level: isPlant && !blurFlag && exposureFlag === "ok" ? "good" : "retake",
    features_hash: featuresHash,
    model: "KrushiVision-NodeSpectral-v1",
  };
}

function analyzePngBase64InNode(b64Clean) {
  try {
    const raw = Buffer.from(b64Clean, "base64");
    const decoded = decodePngRgba(raw);
    if (!decoded) return null;
    return analyzeRgbaPixels(decoded.width, decoded.height, decoded.data);
  } catch {
    return null;
  }
}

module.exports = {
  decodePngRgba,
  analyzeRgbaPixels,
  analyzePngBase64InNode,
};
