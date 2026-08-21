#!/usr/bin/env python3
"""
Real Image-API generator for KrushiVerse disease/healthy visuals.

POLICY (2026-08-21): NO polygon / synthetic / PIL-drawn images are ever produced.
This script ONLY emits images by calling a REAL image-generation API. If the API
is unavailable (no key, no network, call fails) it FAILS and produces NOTHING —
it never falls back to drawing placeholders.

Supported providers (set IMAGE_PROVIDER):
  - "openai"  -> OpenAI gpt-image-1 / dall-e-3  (env: OPENAI_API_KEY)
  - "vertex"  -> Google Vertex AI Imagen         (env: GOOGLE_API_KEY + GOOGLE_PROJECT)

Usage:
  OPENAI_API_KEY=sk-... python scripts/generate_images_api.py --all
  OPENAI_API_KEY=sk-... python scripts/generate_images_api.py --only cotton soybean
  IMAGE_PROVIDER=vertex GOOGLE_API_KEY=... python scripts/generate_images_api.py --all

Each generated file is saved to web/public/assets/<provider>/<crop>_<slug>_<stage>.webp
and a companion .json sidecar records the prompt + model (provenance for the manifest).
"""
import argparse
import base64
import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "web" / "public" / "assets"

CROPS = [
    ("cotton", "bollworm", "Cotton Bollworm (Pink Bollworm) — rosette flowers, small holes, damaged lint"),
    ("soybean", "mosaic", "Soybean Yellow Mosaic — yellow-green mottling, stunted growth"),
    ("tomato", "blight", "Tomato Early Blight — circular brown target spots on leaves and fruit"),
    ("chilli", "curl", "Chilli Leaf Curl — upward curling leaves, thrips/mite damage"),
    ("onion", "purple", "Onion Purple Blotch — elongated purple-brown lesions"),
    ("sugarcane", "borer", "Sugarcane Borer — dead heart, bore holes in stalk"),
    ("rice", "blast", "Rice Blast — eye-shaped lesions, white earhead"),
    ("wheat", "rust", "Wheat Rust — orange-brown powdery pustules on leaves"),
    ("maize", "faw", "Maize Fall Armyworm — window-pane holes, frass in whorl"),
    ("brinjal", "borer", "Brinjal Shoot Borer — wilted shoots, fruit holes"),
    ("pomegranate", "blight", "Pomegranate Bacterial Blight — oily black spots"),
    ("grape", "mildew", "Grape Downy Mildew — yellow oil spots above, white fungus below"),
    ("banana", "sigatoka", "Banana Sigatoka — elongated black streaks on leaves"),
    ("gram", "borer", "Gram Pod Borer — round holes in pods"),
    ("tur", "wilt", "Tur Wilt — sudden yellowing, vascular browning"),
    ("groundnut", "tikka", "Groundnut Tikka — dark circular leaf spots"),
    ("ginger", "rot", "Ginger Rhizome Rot — yellowing shoots, soft rot"),
    ("turmeric", "spot", "Turmeric Leaf Spot — brown leaf spots, rhizome rot"),
    ("garlic", "blotch", "Garlic Purple Blotch — purple lesions"),
    ("mango", "anthracnose", "Mango Anthracnose — black spots on blossoms and fruit"),
    ("custard_apple", "mealybug", "Custard Apple Mealybug — white waxy colonies, sooty mould"),
    ("citrus", "canker", "Citrus Canker — raised corky lesions on fruit and leaves"),
]

STAGES = [
    ("initial", "Initial stage 5-10% leaf area affected"),
    ("moderate", "Moderate stage 20-40% leaf area affected"),
    ("severe", "Severe stage >60% leaf area affected"),
    ("healthy", "Healthy plant, no symptoms, vigorous green foliage"),
]

def build_prompt(crop, desc, stage, stage_desc):
    return (
        f"Photorealistic field photograph of {crop} plant showing {desc}. "
        f"{stage_desc}. Natural daylight, Maharashtra/Indian farm, soil and sky visible, "
        f"sharp focus, 4k, documentary agriculture photography, no text, no watermark."
    )

def call_openai(prompt, api_key, model="gpt-image-1"):
    body = json.dumps({"model": model, "prompt": prompt, "n": 1, "size": "1024x1024"}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/images/generations",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    item = data["data"][0]
    if "b64_json" in item:
        return base64.b64decode(item["b64_json"])
    # dall-e-3 returns a url
    if "url" in item:
        with urllib.request.urlopen(item["url"], timeout=120) as r:
            return r.read()
    raise RuntimeError("OpenAI response missing image data")

def call_vertex(prompt, api_key, project):
    # Vertex Imagen predict endpoint (text-to-image)
    url = (
        "https://us-central1-aiplatform.googleapis.com/v1/projects/"
        f"{project}/locations/us-central1/publishers/google/models/imagegeneration:predict"
        if False else
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent"
    )
    # Gemini image generation path (API key, simpler)
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"]},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent?key={api_key}",
        data=body, headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    return base64.b64decode(b64)

def generate_one(provider, prompt, out_path, meta_path):
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("No API key set (OPENAI_API_KEY / GOOGLE_API_KEY). Refusing to generate.")
    if provider == "openai":
        img_bytes = call_openai(prompt, api_key)
    elif provider == "vertex":
        project = os.environ.get("GOOGLE_PROJECT")
        if not project:
            raise RuntimeError("GOOGLE_PROJECT required for vertex provider.")
        img_bytes = call_vertex(prompt, api_key, project)
    else:
        raise RuntimeError(f"Unknown provider {provider}")
    out_path.write_bytes(img_bytes)
    meta_path.write_text(json.dumps({"prompt": prompt, "provider": provider}, indent=2))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--provider", default=os.environ.get("IMAGE_PROVIDER", "openai"))
    args = ap.parse_args()

    if not (args.all or args.only):
        ap.error("pass --all or --only crop1 crop2 ...")

    provider = args.provider
    out_dir = BASE / provider
    out_dir.mkdir(parents=True, exist_ok=True)

    targets = CROPS if (args.all or not args.only) else [c for c in CROPS if c[0] in args.only]
    failures = 0
    for crop, slug, desc in targets:
        for stage, stage_desc in STAGES:
            prompt = build_prompt(crop, desc, stage, stage_desc)
            fname = f"{crop}_{slug}_{stage}_{provider}.webp"
            out_path = out_dir / fname
            meta_path = out_dir / f"{crop}_{slug}_{stage}_{provider}.json"
            try:
                generate_one(provider, prompt, out_path, meta_path)
                print(f"OK {fname} ({out_path.stat().st_size//1024}KB)")
            except Exception as e:
                failures += 1
                print(f"FAIL {fname}: {e}", file=sys.stderr)
    if failures:
        print(f"\n{failures} image(s) failed. No placeholders drawn. Fix API access and rerun.", file=sys.stderr)
        sys.exit(1)
    print(f"\nAll images generated via {provider} into {out_dir}")

if __name__ == "__main__":
    main()
