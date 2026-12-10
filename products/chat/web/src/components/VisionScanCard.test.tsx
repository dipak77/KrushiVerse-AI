import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { scanRgbaImageData } from "../lib/image_scanner";
import { performClientVisionAnalysis } from "../lib/client_vision";
import { VisionScanCard } from "./VisionScanCard";

function makeRgbaBuffer(width: number, height: number, pixelFn: (x: number, y: number) => [number, number, number]) {
  const data = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const [r, g, b] = pixelFn(x, y);
      const idx = (y * width + x) * 4;
      data[idx] = r;
      data[idx + 1] = g;
      data[idx + 2] = b;
      data[idx + 3] = 255;
    }
  }
  return data;
}

describe("image_scanner real pixel analysis", () => {
  it("flags non-plant grey surface cleanly", () => {
    const buf = makeRgbaBuffer(64, 64, (x, y) => {
      const t = ((x * 5 + y * 9) % 24) - 12;
      return [145 + t, 145 + t, 148 + t];
    });
    const scan = scanRgbaImageData(64, 64, buf);
    expect(scan).toBeTruthy();
    expect(scan?.is_plant).toBe(false);
    expect(scan?.quality_flags).toContain("no_plant_detected");
  });

  it("ignores surrounding white paper border and accurately measures healthy vs diseased foliage", () => {
    const healthyWithWhiteBg = makeRgbaBuffer(96, 96, (x, y) => {
      if (x < 10 || x >= 86 || y < 10 || y >= 86) return [225, 228, 225];
      const vein = x % 6 === 0 || y % 6 === 0 ? 22 : 0;
      return [35 + vein, 165 - (vein ? 10 : 0), 42 + vein];
    });
    const scanHealthy = scanRgbaImageData(96, 96, healthyWithWhiteBg);
    expect(scanHealthy?.is_plant).toBe(true);
    expect(scanHealthy?.visual_syndrome).toBe("healthy_tissue");
    expect((scanHealthy?.lesion_coverage_pct ?? 100)).toBeLessThan(1.5);

    const diseasedWithWhiteBg = makeRgbaBuffer(96, 96, (x, y) => {
      if (x < 10 || x >= 86 || y < 10 || y >= 86) return [225, 228, 225];
      if ((x - 48) ** 2 + (y - 48) ** 2 <= 100) return [135, 50, 25];
      const vein = x % 6 === 0 || y % 6 === 0 ? 22 : 0;
      return [35 + vein, 165 - (vein ? 10 : 0), 42 + vein];
    });
    const scanDis = scanRgbaImageData(96, 96, diseasedWithWhiteBg);
    expect(scanDis?.is_plant).toBe(true);
    expect(scanDis?.lesion_coverage_pct).toBeGreaterThan(2);
    expect(scanDis?.lesion_coverage_pct).toBeLessThan(20);
  });

  it("renders VisionScanCard telemetry metrics when vision_features exist", () => {
    const fb = performClientVisionAnalysis("data:image/png;base64,fake", "tomato leaf", "en", {
      width: 640,
      height: 480,
      vegetation_ratio: 0.72,
      lesion_coverage_pct: 8.5,
      necrosis_pct: 6.2,
      chlorosis_pct: 2.3,
      powdery_white_pct: 0,
      rust_orange_pct: 0,
      lesion_spot_count: 5,
      visual_syndrome: "necrotic_blight_spots",
      organ_type: "leaf",
      blur_score: 185,
      blur_flag: false,
      brightness: 120,
      exposure_flag: "ok",
      is_plant: true,
      quality_flags: [],
    });
    const html = renderToStaticMarkup(<VisionScanCard data={fb} language="en" />);
    expect(html).toContain("72%");
    expect(html).toContain("8.5%");
    expect(html).toContain("Photo Quality OK");
  });
});
