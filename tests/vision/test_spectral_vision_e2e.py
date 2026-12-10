"""Real-case end-to-end unit tests for SpectralCV-v2 and FastAPI /vision/analyze."""

from __future__ import annotations

import base64
import io
import os
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from core.vision.spectral_scanner import analyze_crop_image_bytes, decode_base64_image


def _encode_rgb(img: np.ndarray, fmt: str = "WEBP") -> bytes:
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format=fmt)
    return buf.getvalue()


class TestSpectralVisionEndToEnd(unittest.TestCase):
    def test_rejects_corrupt_and_empty_inputs(self) -> None:
        r_empty = analyze_crop_image_bytes(b"")
        self.assertFalse(r_empty["ok"])
        r_junk = analyze_crop_image_bytes(b"NOT_AN_IMAGE_AT_ALL_123456")
        self.assertFalse(r_junk["ok"])
        self.assertIsNone(decode_base64_image("!!!not-base64!!!"))

    def test_detects_blurry_dark_overexposed_and_non_plant_retake(self) -> None:
        # 1. Blurry green gradient (Laplacian variance well below 90)
        blur = np.full((128, 128, 3), [35, 145, 40], dtype=np.uint8)
        r_blur = analyze_crop_image_bytes(_encode_rgb(blur, "PNG"))
        self.assertTrue(r_blur["ok"])
        self.assertTrue(r_blur["blur_flag"])
        self.assertIn("blurry", r_blur["quality_flags"])
        self.assertEqual(r_blur["advisory_level"], "retake")

        # 2. Too dark photo (mean brightness < 42)
        dark = np.full((128, 128, 3), [10, 22, 10], dtype=np.uint8)
        dark[10:120:4, 10:120] = [18, 38, 18]
        r_dark = analyze_crop_image_bytes(_encode_rgb(dark, "PNG"))
        self.assertEqual(r_dark["exposure_flag"], "dark")
        self.assertIn("too_dark", r_dark["quality_flags"])

        # 3. Overexposed washed-out photo (mean brightness > 225)
        bright = np.full((128, 128, 3), [245, 248, 245], dtype=np.uint8)
        r_bright = analyze_crop_image_bytes(_encode_rgb(bright, "PNG"))
        self.assertEqual(r_bright["exposure_flag"], "bright")
        self.assertIn("overexposed", r_bright["quality_flags"])

        # 4. Non-plant grey textured wall
        wall = np.zeros((128, 128, 3), dtype=np.uint8)
        for y in range(128):
            for x in range(128):
                t = (x * 7 + y * 13) % 36
                wall[y, x] = [130 + t, 132 + t, 136 + t]
        r_wall = analyze_crop_image_bytes(_encode_rgb(wall, "PNG"))
        self.assertFalse(r_wall["is_plant"])
        self.assertEqual(r_wall["visual_syndrome"], "non_plant")
        self.assertIn("no_plant_detected", r_wall["quality_flags"])

    def test_healthy_leaf_ignores_white_background_border(self) -> None:
        leaf = np.full((140, 140, 3), [230, 232, 230], dtype=np.uint8)
        leaf[16:124, 16:124] = [36, 158, 42]
        leaf[16:124:6, 16:124] = [58, 142, 54]
        res = analyze_crop_image_bytes(_encode_rgb(leaf, "PNG"))
        self.assertTrue(res["ok"])
        self.assertTrue(res["is_plant"])
        self.assertFalse(res["blur_flag"])
        self.assertEqual(res["powdery_white_pct"], 0.0)
        self.assertLess(res["lesion_coverage_pct"], 1.2)
        self.assertEqual(res["visual_syndrome"], "healthy_tissue")
        self.assertEqual(res["advisory_level"], "good")

    def test_powdery_mildew_interior_vs_necrotic_spots(self) -> None:
        # Interior white powdery patches strictly surrounded by green leaf
        powdery = np.full((160, 160, 3), [36, 158, 42], dtype=np.uint8)
        powdery[::6, :] = [58, 142, 54]
        cv2.circle(powdery, (80, 80), 22, (235, 235, 235), -1)
        r_pwd = analyze_crop_image_bytes(_encode_rgb(powdery, "PNG"))
        self.assertGreater(r_pwd["powdery_white_pct"], 2.2)
        self.assertEqual(r_pwd["visual_syndrome"], "powdery_mildew_like")

        # Distinct dark necrotic spots inside green leaf
        necrotic = np.full((160, 160, 3), [36, 158, 42], dtype=np.uint8)
        necrotic[::6, :] = [58, 142, 54]
        for cx, cy in [(45, 45), (105, 55), (65, 115)]:
            cv2.circle(necrotic, (cx, cy), 10, (95, 42, 30), -1)
        r_nec = analyze_crop_image_bytes(_encode_rgb(necrotic, "PNG"))
        self.assertGreater(r_nec["necrosis_pct"], 2.0)
        self.assertGreaterEqual(r_nec["lesion_spot_count"], 3)

    def test_real_asset_webp_crop_photos_decode_cleanly(self) -> None:
        assets_dir = Path(__file__).resolve().parents[2] / "products" / "chat" / "web" / "public" / "assets" / "crops_stagewise-disease"
        samples = list(assets_dir.glob("*.webp"))[:5]
        self.assertGreater(len(samples), 0)
        for sample in samples:
            res = analyze_crop_image_bytes(sample.read_bytes())
            self.assertTrue(res["ok"], f"{sample.name} failed decode")
            self.assertGreater(res["width"], 32)
            self.assertGreater(res["vegetation_ratio"], 0.1)

    def test_fastapi_vision_analyze_endpoint_auth_and_scan(self) -> None:
        from fastapi.testclient import TestClient

        os.environ.setdefault("INTERNAL_KEY", "unit-test-internal-key")
        from serve.infer.app import INTERNAL_KEY as _INFER_KEY, app as _infer_app

        client = TestClient(_infer_app)
        leaf = np.full((128, 128, 3), [225, 228, 225], dtype=np.uint8)
        leaf[14:114, 14:114] = [38, 160, 42]
        leaf[14:114:6, 14:114] = [58, 145, 54]
        leaf[50:74, 52:76] = [135, 50, 25]
        b64 = "data:image/webp;base64," + base64.b64encode(_encode_rgb(leaf, "WEBP")).decode("ascii")

        # Missing internal key must be rejected with 403
        unauth = client.post("/vision/analyze", json={"image_base64": b64})
        self.assertEqual(unauth.status_code, 403)

        # Authorized scan returns real spectral telemetry
        ok_res = client.post(
            "/vision/analyze",
            headers={"X-Internal-Key": _INFER_KEY},
            json={"image_base64": b64, "crop_id": "tomato", "language": "mr", "enable_vlm": False},
        )
        self.assertEqual(ok_res.status_code, 200)
        payload = ok_res.json()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["is_plant"])
        self.assertEqual(payload["powdery_white_pct"], 0.0)
        self.assertGreater(payload["lesion_coverage_pct"], 2.0)
        self.assertEqual(payload["route_taken"], "opencv_spectral_pathology")
        self.assertFalse(payload["neural_weights_verified"])

    def test_fastapi_rejects_path_traversal_and_invalid_crop_id(self) -> None:
        from fastapi.testclient import TestClient

        os.environ.setdefault("INTERNAL_KEY", "unit-test-internal-key")
        from serve.infer.app import INTERNAL_KEY as _INFER_KEY, app as _infer_app

        client = TestClient(_infer_app)
        bad_query = client.post(
            "/api/query",
            headers={"X-Internal-Key": _INFER_KEY},
            json={"query": "cotton spray", "image_filename": "../../etc/passwd"},
        )
        self.assertEqual(bad_query.status_code, 422)

        bad_crop = client.post(
            "/vision/analyze",
            headers={"X-Internal-Key": _INFER_KEY},
            json={"image_base64": "A" * 32, "crop_id": "../evil"},
        )
        self.assertEqual(bad_crop.status_code, 422)


if __name__ == "__main__":
    unittest.main()
