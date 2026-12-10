import type { VisionFeaturesTelemetry } from "../types";

function rgbToHsvDeg(r: number, g: number, b: number): [number, number, number] {
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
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

export function scanRgbaImageData(
  width: number,
  height: number,
  rgba: Uint8ClampedArray | Uint8Array,
): VisionFeaturesTelemetry | null {
  if (!width || !height || !rgba || rgba.length < width * height * 4) return null;
  if (width < 16 || height < 16) return null;

  const step = Math.max(1, Math.floor(Math.max(width, height) / 300));
  const sw = Math.max(4, Math.floor(width / step));
  const sh = Math.max(4, Math.floor(height / step));

  const gray = new Float32Array(sw * sh);
  const labels = new Uint8Array(sw * sh);
  let totalBright = 0;
  let vegCount = 0;
  let brownCount = 0;
  let chlorosisCount = 0;
  let rustCount = 0;
  let whiteCount = 0;
  let skinCount = 0;
  let plantCount = 0;
  let minPx = sw, maxPx = 0, minPy = sh, maxPy = 0;

  for (let sy = 0; sy < sh; sy++) {
    const oy = sy * step;
    for (let sx = 0; sx < sw; sx++) {
      const ox = sx * step;
      const idx4 = (oy * width + ox) * 4;
      const a = rgba[idx4 + 3]! / 255;
      const r = Math.round(rgba[idx4]! * a + 255 * (1 - a));
      const g = Math.round(rgba[idx4 + 1]! * a + 255 * (1 - a));
      const b = Math.round(rgba[idx4 + 2]! * a + 255 * (1 - a));

      const yLum = 0.299 * r + 0.587 * g + 0.114 * b;
      const sIdx = sy * sw + sx;
      gray[sIdx] = yLum;
      totalBright += yLum;

      const exg = 2 * g - r - b;
      const cr = 128 + 0.713 * (r - yLum);
      const cb = 128 + 0.564 * (b - yLum);
      if (cr >= 133 && cr <= 173 && cb >= 77 && cb <= 127) skinCount++;

      const [hDeg, sat, val] = rgbToHsvDeg(r, g, b);
      const hCv = hDeg / 2;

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

  for (let sy = 0; sy < sh; sy++) {
    for (let sx = 0; sx < sw; sx++) {
      const sIdx = sy * sw + sx;
      const lbl = labels[sIdx]!;
      if (lbl === 1) {
        plantCount++;
        if (sx < minPx) minPx = sx;
        if (sx > maxPx) maxPx = sx;
        if (sy < minPy) minPy = sy;
        if (sy > maxPy) maxPy = sy;
        continue;
      }
      if (lbl === 5) {
        let up = false, down = false, left = false, right = false;
        const maxD = Math.max(sw, sh);
        for (let d = 1; d <= maxD; d++) {
          if (!up && sy - d >= 0) { const v = labels[(sy - d) * sw + sx]!; if (v === 1 || v === 2 || v === 3) up = true; }
          if (!down && sy + d < sh) { const v = labels[(sy + d) * sw + sx]!; if (v === 1 || v === 2 || v === 3) down = true; }
          if (!left && sx - d >= 0) { const v = labels[sy * sw + (sx - d)]!; if (v === 1 || v === 2 || v === 3) left = true; }
          if (!right && sx + d < sw) { const v = labels[sy * sw + (sx + d)]!; if (v === 1 || v === 2 || v === 3) right = true; }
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
            if (xx >= 0 && xx < sw) {
              const nl = labels[yy * sw + xx]!;
              if (nl === 1 || nl === 2 || nl === 3) {
                nearVeg = true;
                break;
              }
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

  let lapSum = 0;
  let lapSqSum = 0;
  let lapCount = 0;
  for (let sy = 1; sy < sh - 1; sy++) {
    for (let sx = 1; sx < sw - 1; sx++) {
      const c = gray[sy * sw + sx]!;
      const lap =
        gray[(sy - 1) * sw + sx]! +
        gray[(sy + 1) * sw + sx]! +
        gray[sy * sw + (sx - 1)]! +
        gray[sy * sw + (sx + 1)]! -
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

  const blurFlag = lapVar < 90.0;
  const exposureFlag: "ok" | "dark" | "bright" =
    brightness < 42.0 ? "dark" : brightness > 225.0 ? "bright" : "ok";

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

  const qualityFlags: string[] = [];
  if (blurFlag) qualityFlags.push("blurry");
  if (exposureFlag === "dark") qualityFlags.push("too_dark");
  else if (exposureFlag === "bright") qualityFlags.push("overexposed");
  if (!isPlant) qualityFlags.push("no_plant_detected");

  const organBbox: [number, number, number, number] =
    isPlant && maxPx > minPx && maxPy > minPy
      ? [
          Number((minPx / sw).toFixed(3)),
          Number((minPy / sh).toFixed(3)),
          Number(((maxPx - minPx) / sw).toFixed(3)),
          Number(((maxPy - minPy) / sh).toFixed(3)),
        ]
      : [0, 0, 1, 1];

  return {
    width,
    height,
    vegetation_ratio: Number(vegetationRatio.toFixed(4)),
    lesion_coverage_pct: Number(lesionCoveragePct.toFixed(2)),
    necrosis_pct: Number(necrosisPct.toFixed(2)),
    chlorosis_pct: Number(chlorosisPct.toFixed(2)),
    powdery_white_pct: Number(powderyPct.toFixed(2)),
    rust_orange_pct: Number(rustPct.toFixed(2)),
    lesion_spot_count: isPlant && lesionCoveragePct >= 1.0 ? Math.max(1, Math.round(lesionCoveragePct * 0.6)) : 0,
    spatial_pattern: !isPlant ? "none" : lesionCoveragePct < 1.2 ? "clean_foliage" : "scattered_spots",
    visual_syndrome: visualSyndrome,
    organ_type: isPlant ? "leaf" : "non_plant",
    organ_bbox: organBbox,
    blur_score: Number(lapVar.toFixed(1)),
    blur_flag: blurFlag,
    brightness: Number(brightness.toFixed(1)),
    exposure_flag: exposureFlag,
    is_plant: isPlant,
    model: "KrushiVision-ClientCanvas-v1",
    route_taken: "client_canvas_prescan",
    verified_by_vlm: false,
    quality_flags: qualityFlags,
  };
}

export async function scanImageBase64InBrowser(base64: string): Promise<VisionFeaturesTelemetry | null> {
  if (typeof document === "undefined" || typeof Image === "undefined") return null;
  if (!base64 || !base64.startsWith("data:image/")) return null;
  return new Promise((resolve) => {
    const img = new Image();
    const timer = window.setTimeout(() => resolve(null), 1500);
    img.onload = () => {
      window.clearTimeout(timer);
      try {
        const maxDim = 320;
        const scale = Math.min(1, maxDim / Math.max(1, img.width, img.height));
        const w = Math.max(1, Math.round(img.width * scale));
        const h = Math.max(1, Math.round(img.height * scale));
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        if (!ctx) return resolve(null);
        ctx.drawImage(img, 0, 0, w, h);
        const imageData = ctx.getImageData(0, 0, w, h);
        resolve(scanRgbaImageData(w, h, imageData.data));
      } catch {
        resolve(null);
      }
    };
    img.onerror = () => {
      window.clearTimeout(timer);
      resolve(null);
    };
    img.src = base64;
  });
}
