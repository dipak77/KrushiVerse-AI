"""Knowledge Base Audit Script for KrushiVerse-AI.

Audits crop-disease coverage across all 22 target crops in data/crops_and_diseases.json
and data/agri_advisories.json.
Generates data/knowledge_gap_report.json.
"""

import json
import os
import sys

# Ensure root in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data"))
CROPS_FILE = os.path.join(DATA_DIR, "crops_and_diseases.json")
ADVISORIES_FILE = os.path.join(DATA_DIR, "agri_advisories.json")
GAP_REPORT_FILE = os.path.join(DATA_DIR, "knowledge_gap_report.json")

# Target crops & required major diseases
TARGET_CROP_REQUIREMENTS = {
    "Grapes": ["Powdery Mildew (भुरी)", "Downy Mildew (केवडा)", "Anthracnose (करपा)", "Bacterial Leaf Spot"],
    "Pomegranate": ["Bacterial Blight (तेल्या)", "Wilt (मर रोग)", "Anthracnose (काळा करपा)", "Fruit Rot (फळ सड)"],
    "Chilli": ["Leaf Curl Virus (बोकड्या)", "Thrips (फुलकिडे)", "Anthracnose (फळ सड)", "Powdery Mildew (भुरी)"],
    "Cotton": ["Pink Bollworm (गुलाबी बोंड अळी)", "Spotted Bollworm", "Whitefly (पांढरी माशी)", "Leaf Curl Virus"],
    "Tomato": ["Late Blight (उशिरा करपा)", "Early Blight (लवकर करपा)", "Leaf Curl Virus (चुरडा)", "Bacterial Wilt"],
    "Soybean": ["Yellow Mosaic Virus (पिवळा मोझॅक)", "Rust (तांबेरा)", "Girdle Beetle (चक्री भुंगा)", "Tobacco Caterpillar"],
    "Mustard": ["Mustard Aphid (मावा)", "Alternaria Blight (अल्टरनेरिया करपा)", "White Rust (पांढरा तांबेरा)"],
    "Banana": ["Sigatoka Leaf Spot (सिगाटोका)", "Bunchy Top Virus (बंची टॉप)", "Panama Wilt (पनामा मर)"],
    "Groundnut": ["Tikka Leaf Spot (टिका)", "Rust (तांबेरा)", "Stem Rot (खोडकुज)"],
    "Pigeonpea (Tur)": ["Pod Borer (घाटे अळी)", "Wilt (मर रोग)", "Sterility Mosaic Virus (वांझपणा)"],
    "Onion": ["Purple Blotch (जांभळा करपा)", "Stemphylium Blight", "Thrips (फुलकिडे)", "Downy Mildew"],
    "Wheat": ["Rust (तांबेरा)", "Loose Smut (काजळी)", "Karnal Bunt"],
    "Rice": ["Bacterial Leaf Blight (जिवाणू करपा)", "Rice Blast (करपा)", "Brown Plant Hopper (तुडतुडे)"],
    "Maize": ["Fall Armyworm (लष्करी अळी)", "Maydis Leaf Blight", "Downy Mildew"],
    "Chickpea": ["Pod Borer (घाटे अळी)", "Wilt (मर रोग)", "Dry Root Rot"],
    "Sugarcane": ["Red Rot (तांबोरा)", "Smut (चाबूक काणी)", "Grassy Shoot Disease"],
    "Turmeric": ["Rhizome Rot (गड्डा कुज)", "Leaf Blotch (पानावरील ठिपके)"],
    "Mango": ["Powdery Mildew (भुरी)", "Anthracnose (करपा)", "Mango Hopper (तुडतुडे)"],
    "Papaya": ["Papaya Ring Spot Virus", "Foot Rot (खोड कुज)"],
    "Potato": ["Late Blight (उशिरा करपा)", "Early Blight (लवकर करपा)", "Black Scurf"],
    "Citrus": ["Citrus Canker (कॅंकर)", "Citrus Greening", "Dieback (डायबॅक)"],
    "Ginger": ["Rhizome Rot / Soft Rot (मऊ कुज)", "Leaf Spot (पानावरील ठिपके)"],
}


def run_audit() -> dict:
    with open(CROPS_FILE, "r", encoding="utf-8") as f:
        crops_data = json.load(f)

    with open(ADVISORIES_FILE, "r", encoding="utf-8") as f:
        advisories_data = json.load(f)

    crops_list = crops_data.get("crops", [])
    existing_diseases = crops_data.get("diseases_and_pests", [])
    advisories = advisories_data.get("advisories", [])

    # Index existing diseases by crop
    disease_map_by_crop = {}
    for d in existing_diseases:
        crop_en = d.get("crop_en", "Unknown")
        if crop_en not in disease_map_by_crop:
            disease_map_by_crop[crop_en] = []
        disease_map_by_crop[crop_en].append(d.get("name_en", ""))

    # Count checklists & advisory types
    checklist_count = sum(1 for a in advisories if "checklist" in a.get("title_en", "").lower() or "checklist" in a.get("title_mr", "").lower())
    disease_advisories_count = sum(1 for a in advisories if a.get("category") == "Disease" or "disease" in a.get("id", "").lower())

    gap_report = {
        "total_crops": len(crops_list),
        "total_existing_disease_records": len(existing_diseases),
        "total_advisories": len(advisories),
        "checklist_count": checklist_count,
        "disease_advisories_count": disease_advisories_count,
        "crop_coverage": {},
        "missing_diseases": {},
        "summary": {}
    }

    covered_count = 0
    total_required_diseases = 0
    total_found_diseases = 0

    for crop_name, req_diseases in TARGET_CROP_REQUIREMENTS.items():
        total_required_diseases += len(req_diseases)
        found = disease_map_by_crop.get(crop_name, [])

        # Match req diseases against found titles
        missing = []
        for req in req_diseases:
            req_clean = req.split("(")[0].strip().lower()
            match = any(req_clean in f.lower() for f in found)
            if not match:
                missing.append(req)

        found_cnt = len(req_diseases) - len(missing)
        total_found_diseases += found_cnt

        if len(missing) == 0:
            covered_count += 1

        gap_report["crop_coverage"][crop_name] = {
            "required": len(req_diseases),
            "found_count": found_cnt,
            "missing_count": len(missing),
            "coverage_pct": round((found_cnt / len(req_diseases)) * 100, 1),
            "found": found
        }
        if missing:
            gap_report["missing_diseases"][crop_name] = missing

    gap_report["summary"] = {
        "overall_disease_coverage_pct": round((total_found_diseases / total_required_diseases) * 100, 1),
        "fully_covered_crops": covered_count,
        "total_crops_audited": len(TARGET_CROP_REQUIREMENTS),
        "total_required_diseases": total_required_diseases,
        "total_found_diseases": total_found_diseases
    }

    with open(GAP_REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(gap_report, f, ensure_ascii=False, indent=2)

    print(f"Audit complete! Overall Coverage: {gap_report['summary']['overall_disease_coverage_pct']}%")
    print(f"Report saved to: {GAP_REPORT_FILE}")
    return gap_report


if __name__ == "__main__":
    run_audit()
