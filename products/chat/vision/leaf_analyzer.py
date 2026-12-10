"""
leaf_analyzer.py — Real Computer-Vision leaf/plant feature extractor for KrushiVerse-AI.

This module performs GENUINE image analysis (no random hashes, no fabricated
diagnosis). It measures content-derived plant-health signals that a farmer photo
actually contains:

  * blur_score        — Laplacian variance (focus quality)
  * brightness        — mean luminance (exposure)
  * vegetation_ratio  — fraction of leaf-green pixels via ExG (2G - R - B)
  * lesion_coverage   — fraction of necrotic/brown pixels inside the leaf mask

These signals drive quality gating ("send a clearer photo") and a REAL severity
estimate. The module deliberately does NOT name a disease with false confidence
and does NOT emit chemical doses — those remain advisory/IPM only, pending a
versioned, label-verified model.

Usage:
  python leaf_analyzer.py <image_path>            # reads a file
  echo "<base64>" | python leaf_analyzer.py       # reads base64 from stdin
  python leaf_analyzer.py --json <image_path>     # pretty JSON

Output (stdout, single JSON line):
  {
    "ok": true,
    "width": int, "height": int,
    "blur_score": float, "blur_flag": bool,
    "brightness": float, "exposure_flag": "ok"|"dark"|"bright",
    "vegetation_ratio": float (0..1), "is_plant": bool,
    "lesion_coverage_pct": float (0..100),
    "quality_flags": [str,...],
    "advisory_level": "good"|"retake",
    "features_hash": hex,
    "model": "KrushiVision-FeatureExtractor-v1"
  }
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import sys

import cv2
import numpy as np


# ─── Tunable thresholds (documented for agronomy review) ──────────────────────
BLUR_THRESHOLD = 90.0        # Laplacian variance below this => "blurry"
DARK_THRESHOLD = 42.0        # mean luminance below => "too dark"
BRIGHT_THRESHOLD = 225.0     # mean luminance above => "overexposed"
EXG_VEG_THRESHOLD = 25.0     # ExG above this => leaf-green pixel
VEGETATION_RATIO_MIN = 0.12  # below this => not enough plant material
LESION_EXG_CEIL = -5.0       # inside leaf mask, ExG below this => necrotic
LESION_BROWN_RB = 18.0       # R - G above this (and R>B) => brown lesion


MAX_PIXELS = 50 * 1000 * 1000  # decompression-bomb guard

def _parse_dimensions(raw: bytes) -> tuple[int, int] | None:
    """Fast header parse for decompression-bomb guard (no full decode)."""
    try:
        if len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n":
            w = int.from_bytes(raw[16:20], "big"); h = int.from_bytes(raw[20:24], "big")
            return (w, h)
        if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            # VP8 keyframe at 26-29 little-endian (1 + width/height-1), VP8L at 21-24
            if len(raw) >= 30 and raw[12:16] == b"VP8 ":
                w = int.from_bytes(raw[26:28], "little") & 0x3FFF
                h = int.from_bytes(raw[28:30], "little") & 0x3FFF
                return (w+1, h+1)
            if len(raw) >= 25 and raw[12:16] == b"VP8L":
                b = raw[21:25]
                w = 1 + (((b[1] & 0x3F) << 8) | b[0])
                h = 1 + (((b[3] & 0x0F) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
                return (w, h)
        if len(raw) >= 4 and raw[:2] == b"\xff\xd8":
            # JPEG SOF scan for dimensions
            i = 2
            while i + 9 < len(raw):
                if raw[i] != 0xFF: break
                marker = raw[i+1]
                if marker == 0xD9: break
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    if i + 9 < len(raw):
                        h = int.from_bytes(raw[i+5:i+7], "big"); w = int.from_bytes(raw[i+7:i+9], "big")
                        return (w, h)
                length = int.from_bytes(raw[i+2:i+4], "big")
                if length < 2: break
                i += 2 + length
    except Exception:
        return None
    return None

def _decode_bytes(raw: bytes) -> np.ndarray | None:
    """Decode image bytes to RGB uint8, handling EXIF orientation and alpha."""
    # Decompression-bomb guard before full decode
    dims = _parse_dimensions(raw)
    if dims and dims[0] * dims[1] > MAX_PIXELS:
        return None
    # Prefer PIL for EXIF + alpha handling (more correct than cv2)
    try:
        from PIL import Image, ImageOps
        im = Image.open(io.BytesIO(raw))
        # EXIF orientation
        try:
            im = ImageOps.exif_transpose(im)
        except Exception:
            pass
        # Composite alpha onto white
        if im.mode in ("RGBA", "LA"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        elif im.mode == "P":
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")
        # Guard after decode too
        if im.size[0] * im.size[1] > MAX_PIXELS:
            return None
        return np.array(im)
    except Exception:
        pass
    # Fallback cv2
    arr = np.frombuffer(raw, dtype=np.uint8)
    if arr.size == 0:
        return None
    # Try unchanged to detect alpha, then composite
    bgr = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
    if bgr is None:
        return None
    if bgr.ndim == 3 and bgr.shape[2] == 4:
        # BGRA → BGR on white
        b, g, r, a = cv2.split(bgr)
        alpha = a.astype(float) / 255.0
        # white background
        b = (b.astype(float) * alpha + 255 * (1 - alpha)).astype(np.uint8)
        g = (g.astype(float) * alpha + 255 * (1 - alpha)).astype(np.uint8)
        r = (r.astype(float) * alpha + 255 * (1 - alpha)).astype(np.uint8)
        bgr = cv2.merge([b, g, r])
    elif bgr.ndim == 2:
        bgr = cv2.cvtColor(bgr, cv2.COLOR_GRAY2BGR)
    if bgr.shape[0] * bgr.shape[1] > MAX_PIXELS:
        return None
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _read_input(path_arg: str | None) -> bytes | None:
    if path_arg and path_arg != "-":
        try:
            with open(path_arg, "rb") as fh:
                return fh.read()
        except OSError:
            return None
    # stdin: if it looks like base64 (no newlines / binary), decode it
    data = sys.stdin.buffer.read()
    if not data:
        return None
    # Heuristic: if the first bytes are valid image magic, treat as raw bytes
    if data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] == b"RIFF":
        return data
    # Otherwise treat as base64 text (strip whitespace)
    text = data.decode("utf-8", "ignore")
    text = "".join(text.split())
    if not text:
        return None
    try:
        return base64.b64decode(text, validate=True)
    except Exception:
        try:
            return base64.b64decode(text)
        except Exception:
            return None


def analyze_leaf_image(raw: bytes) -> dict:
    img = _decode_bytes(raw)
    if img is None:
        return {
            "ok": False,
            "error": "decode_failed",
            "model": "KrushiVision-FeatureExtractor-v1",
        }

    h, w = img.shape[:2]
    # Work on a capped resolution for speed & stable thresholds
    max_dim = 1024
    scale = min(1.0, max_dim / max(w, h))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        h, w = img.shape[:2]

    # ── Focus / blur ────────────────────────────────────────────────────────
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    blur_flag = lap_var < BLUR_THRESHOLD or min(w, h) < 16

    # ── Exposure ───────────────────────────────────────────────────────────
    brightness = float(gray.mean())
    if brightness < DARK_THRESHOLD:
        exposure_flag = "dark"
    elif brightness > BRIGHT_THRESHOLD:
        exposure_flag = "bright"
    else:
        exposure_flag = "ok"

    # ── Vegetation (ExG) + Spectral Pathology Masks ─────────────────────────
    r = img[:, :, 0].astype(np.float32)
    g = img[:, :, 1].astype(np.float32)
    b = img[:, :, 2].astype(np.float32)
    exg = 2.0 * g - r - b
    veg_mask = exg > EXG_VEG_THRESHOLD
    vegetation_ratio = float(veg_mask.mean())

    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    hue = hsv[:, :, 0].astype(np.float32)       # 0..179 in OpenCV
    sat = hsv[:, :, 1].astype(np.float32)       # 0..255
    val = hsv[:, :, 2].astype(np.float32)       # 0..255

    # YCrCb skin filter to avoid counting human skin as brown lesions / crops
    ycrcb = cv2.cvtColor(img, cv2.COLOR_RGB2YCrCb)
    skin_mask = (
        (ycrcb[:, :, 1] >= 133) & (ycrcb[:, :, 1] <= 173) &
        (ycrcb[:, :, 2] >= 77) & (ycrcb[:, :, 2] <= 127)
    )
    skin_ratio = float(skin_mask.mean())

    # Leaf / crop tissue candidates (avoid blocking brown lesions inside foliage; use skin ratio at scene level)
    brown = (r > g + LESION_BROWN_RB) & (r > b) & (exg < LESION_EXG_CEIL)
    yellow_chlorosis = (hue >= 19) & (hue <= 36) & (sat >= 42) & (val >= 65) & (exg <= 25)
    rust_orange = (hue >= 6) & (hue <= 18) & (sat >= 90) & (val >= 70) & (val <= 225)

    # Powdery / grey mildew: fill enclosed leaf contours so interior mildew of ANY size is kept cleanly
    # while exterior white sky/paper borders outside the leaf boundary are excluded.
    kernel_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    leaf_core = (veg_mask | yellow_chlorosis | brown).astype(np.uint8)
    leaf_neighborhood = cv2.dilate(leaf_core, kernel_dil, iterations=2) > 0
    leaf_closed = cv2.morphologyEx(leaf_core, cv2.MORPH_CLOSE, kernel_dil)
    contours_ext, _ = cv2.findContours(leaf_closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled_leaf = np.zeros_like(leaf_core)
    for cnt in contours_ext:
        if cv2.contourArea(cnt) > 16:
            cv2.drawContours(filled_leaf, [cnt], -1, 1, thickness=-1)
    leaf_interior = cv2.erode(filled_leaf, np.ones((5, 5), dtype=np.uint8)) > 0
    powdery_white = (sat <= 45) & (val >= 165) & leaf_interior & (~veg_mask)

    # Combined foreground plant mask
    plant_mask = veg_mask | ((brown | yellow_chlorosis | rust_orange) & leaf_neighborhood) | powdery_white
    plant_ratio_total = float(plant_mask.mean())
    is_plant = (vegetation_ratio >= VEGETATION_RATIO_MIN or (plant_ratio_total >= 0.16 and vegetation_ratio >= 0.04)) and not (
        skin_ratio > 0.32 and vegetation_ratio < 0.06
    )

    # Organ bounding box localization from plant mask
    organ_bbox = [0.0, 0.0, 1.0, 1.0]
    organ_type = "non_plant" if not is_plant else "leaf"
    organ_confidence = 0.0 if not is_plant else round(min(0.96, 0.55 + plant_ratio_total * 0.45), 3)
    if is_plant and plant_mask.any():
        pm_u8 = (plant_mask.astype(np.uint8)) * 255
        contours, _ = cv2.findContours(pm_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            c_area = float(cv2.contourArea(largest))
            bx, by, bw, bh = cv2.boundingRect(largest)
            if c_area > 0.02 * (w * h):
                organ_bbox = [
                    round(bx / max(1, w), 3),
                    round(by / max(1, h), 3),
                    round(bw / max(1, w), 3),
                    round(bh / max(1, h), 3),
                ]
                perim = max(1.0, cv2.arcLength(largest, True))
                circularity = (4.0 * np.pi * c_area) / (perim * perim)
                aspect = bw / max(1.0, float(bh))
                if circularity > 0.62 and 0.65 <= aspect <= 1.55 and vegetation_ratio < 0.35:
                    organ_type = "fruit_or_boll"
                elif aspect < 0.28 or aspect > 3.8:
                    organ_type = "stem"
                else:
                    organ_type = "leaf"

    # Spectral pathology breakdown inside leaf/plant mask
    if is_plant and plant_mask.any():
        necrosis_pct = float(100.0 * brown[plant_mask].mean())
        chlorosis_pct = float(100.0 * yellow_chlorosis[plant_mask].mean())
        powdery_white_pct = float(100.0 * powdery_white[plant_mask].mean())
        rust_orange_pct = float(100.0 * rust_orange[plant_mask].mean())
        # Distinct symptomatic union mask
        active_lesion_mask = (brown | rust_orange | powdery_white | (yellow_chlorosis & (sat >= 65))) & plant_mask
        lesion_coverage_pct = float(min(100.0, 100.0 * active_lesion_mask[plant_mask].mean()))

        # Connected-component spot count (filter tiny single-pixel sensor noise)
        k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        clean_lesions = cv2.morphologyEx(active_lesion_mask.astype(np.uint8) * 255, cv2.MORPH_OPEN, k_open)
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(clean_lesions)
        spot_areas = [int(stats[i, cv2.CC_STAT_AREA]) for i in range(1, num_labels) if stats[i, cv2.CC_STAT_AREA] >= 6]
        lesion_spot_count = len(spot_areas)
        avg_spot_area = float(np.mean(spot_areas)) if spot_areas else 0.0
    else:
        necrosis_pct = 0.0
        chlorosis_pct = 0.0
        powdery_white_pct = 0.0
        rust_orange_pct = 0.0
        lesion_coverage_pct = 0.0
        lesion_spot_count = 0
        avg_spot_area = 0.0

    # Spatial distribution & honest spectral visual syndrome classification
    if not is_plant:
        spatial_pattern = "none"
        visual_syndrome = "non_plant"
    elif blur_flag or exposure_flag != "ok":
        spatial_pattern = "unclear"
        visual_syndrome = "low_quality_retake"
    elif lesion_coverage_pct < 1.2 and chlorosis_pct < 4.5 and powdery_white_pct < 1.8:
        spatial_pattern = "clean_foliage"
        visual_syndrome = "healthy_tissue"
    elif powdery_white_pct >= max(necrosis_pct, rust_orange_pct) and powdery_white_pct >= 2.2:
        spatial_pattern = "superficial_coating"
        visual_syndrome = "powdery_mildew_like"
    elif rust_orange_pct >= max(necrosis_pct * 0.75, powdery_white_pct) and rust_orange_pct >= 1.8:
        spatial_pattern = "pustule_clusters"
        visual_syndrome = "rust_pustule_like"
    elif chlorosis_pct >= max(necrosis_pct * 1.4, 8.0):
        spatial_pattern = "diffuse_yellowing"
        visual_syndrome = "chlorosis_mosaic_stress"
    elif lesion_spot_count >= 10 and avg_spot_area < 220:
        spatial_pattern = "scattered_spots"
        visual_syndrome = "necrotic_blight_spots"
    elif necrosis_pct >= 2.5 or lesion_coverage_pct >= 3.0:
        spatial_pattern = "focal_blight" if avg_spot_area >= 220 else "scattered_spots"
        visual_syndrome = "mixed_lesion_complex" if (chlorosis_pct >= 6.0 and necrosis_pct >= 3.0) else "necrotic_blight_spots"
    else:
        spatial_pattern = "mild_stress"
        visual_syndrome = "early_mild_stress"

    # ── Quality flags & advisory ────────────────────────────────────────────
    quality_flags: list[str] = []
    if blur_flag:
        quality_flags.append("blurry")
    if exposure_flag == "dark":
        quality_flags.append("too_dark")
    elif exposure_flag == "bright":
        quality_flags.append("overexposed")
    if not is_plant:
        quality_flags.append("no_plant_detected")
    elif lesion_coverage_pct < 1.0:
        quality_flags.append("no_visible_lesion")

    advisory_level = "good" if (is_plant and not blur_flag and exposure_flag == "ok") else "retake"

    # Stable hash of the feature vector (for caching / dedup)
    feat_vec = f"{w}x{h}|{lap_var:.1f}|{brightness:.1f}|{vegetation_ratio:.4f}|{lesion_coverage_pct:.2f}|{lesion_spot_count}"
    features_hash = hashlib.sha256(feat_vec.encode("utf-8")).hexdigest()[:16]

    return {
        "ok": True,
        "width": int(w),
        "height": int(h),
        "blur_score": round(lap_var, 2),
        "blur_flag": bool(blur_flag),
        "brightness": round(brightness, 2),
        "exposure_flag": exposure_flag,
        "vegetation_ratio": round(vegetation_ratio, 4),
        "plant_ratio_total": round(plant_ratio_total, 4),
        "is_plant": bool(is_plant),
        "organ_type": organ_type,
        "organ_confidence": organ_confidence,
        "organ_bbox": organ_bbox,
        "lesion_coverage_pct": round(lesion_coverage_pct, 2),
        "necrosis_pct": round(necrosis_pct, 2),
        "chlorosis_pct": round(chlorosis_pct, 2),
        "powdery_white_pct": round(powdery_white_pct, 2),
        "rust_orange_pct": round(rust_orange_pct, 2),
        "lesion_spot_count": int(lesion_spot_count),
        "spatial_pattern": spatial_pattern,
        "visual_syndrome": visual_syndrome,
        "quality_flags": quality_flags,
        "advisory_level": advisory_level,
        "features_hash": features_hash,
        "model": "KrushiVision-SpectralCV-v2",
    }


def main() -> int:
    args = sys.argv[1:]
    path_arg = None
    pretty = False
    for a in args:
        if a == "--json":
            pretty = True
        elif not a.startswith("-"):
            path_arg = a
    raw = _read_input(path_arg)
    if raw is None:
        out = {"ok": False, "error": "no_input", "model": "KrushiVision-FeatureExtractor-v1"}
        print(json.dumps(out, ensure_ascii=False, indent=2 if pretty else None))
        return 1
    result = analyze_leaf_image(raw)
    print(json.dumps(result, ensure_ascii=False, indent=2 if pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
