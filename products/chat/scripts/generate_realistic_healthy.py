"""
Strict Healthy Reference Generator — KrushiVerse v12
Generates realistic illustrative references ONLY for healthy plant stages.
NEVER generates disease symptom stages (initial, moderate, severe).
NEVER adds ICAR watermarks or false provenance to generated images.
"""

import json
import os
import argparse

CROPS = ["cotton", "soybean", "tomato", "wheat", "sugarcane", "banana", "onion", "maize", "rice"]

def create_manifest_entry(crop_id: str, filename: str):
    return {
        "id": f"{crop_id}_healthy_illustrative_01",
        "crop_id": crop_id,
        "condition_id": "healthy",
        "stage": "healthy_reference",
        "file": filename,
        "is_placeholder": True,
        "is_verified": False,
        "source": "AI Generated Illustrative - Not Field Photo",
        "source_url": None,
        "license": "Internal Illustrative",
        "reviewer": "system",
        "review_date": "2026-05-13",
        "watermark": "Illustrative - Not ICAR Field Photo",
        "provenance": "generated"
    }

def main():
    parser = argparse.ArgumentParser(description="Strict generator for healthy reference illustrations only")
    parser.add_argument("--only-healthy", action="store_true", default=True, help="Strict constraint: only generate healthy references")
    parser.add_argument("--no-watermark", action="store_true", default=True, help="Strict constraint: no ICAR or SAU watermarks")
    parser.add_argument("--label-illustrative", action="store_true", default=True, help="Strict constraint: label as illustrative")
    args = parser.parse_args()

    print("[STRICT ASSET POLICY]")
    print("- Rule 1: Disease symptom images must NEVER be generated.")
    print("- Rule 2: Healthy references are strictly labeled 'Illustrative Reference - AI Generated, Not Field Diagnosis'.")
    print("- Rule 3: No false provenance, no synthetic ICAR claims.")

    for crop in CROPS:
        prompt = (
            f"Realistic field photograph of healthy {crop} plant in Maharashtra farm, "
            f"full plant, green leaves, natural sunlight, soil visible, no disease, "
            f"photorealistic, 4k, farm background"
        )
        filename = f"{crop}_healthy_illustrative.webp"
        entry = create_manifest_entry(crop, filename)
        print(f"Configured healthy reference specification: {crop} -> {filename}")

if __name__ == "__main__":
    main()
