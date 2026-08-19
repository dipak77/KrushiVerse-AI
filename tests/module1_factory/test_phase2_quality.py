"""Phase 2 Acceptance Tests — Super Data Quality 8 Gates, Enhancer, and Corrector."""

import json
from pathlib import Path
import pytest

from products.farmer.agents.data_quality_gate import DataQualityGate
from products.farmer.workers.super_quality_worker import SuperQualityWorker

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_quality_gate1_whitelist():
    gate = DataQualityGate()
    assert gate.gate1_whitelist("https://nrcgrapes.icar.gov.in/advisory.pdf")[0] is True
    assert gate.gate1_whitelist("https://mpkv.ac.in/package.pdf")[0] is True
    assert gate.gate1_whitelist("https://unverified-blog.com/tips")[0] is False


def test_quality_gate2_language():
    gate = DataQualityGate()
    short_text = "short"
    assert gate.gate2_language(short_text, min_chars=300)[0] is False

    long_mr = "द्राक्ष बागेत भुरी रोगाच्या नियंत्रणासाठी पाणकळ गंधक ८०% WP २ ग्रॅम प्रति लिटर पाण्यात मिसळून सकाळी फवारणी करावी. फवारणी करताना मास्क व हातमोजे वापरावेत. " * 3
    assert gate.gate2_language(long_mr, min_chars=300)[0] is True


def test_quality_gate3_dose_range():
    gate = DataQualityGate()
    valid_dose = "प्रति एकर युरिया १०० किलो व सिंगल सुपर फॉस्फेट १५० किलो द्यावे. फवारणी इमिडाक्लोप्रिड ०.३ मिली/लिटर."
    assert gate.gate3_dose_range(valid_dose)[0] is True

    crazy_dose = "प्रति एकर युरia २००० किलो द्यावे."
    assert gate.gate3_dose_range(crazy_dose)[0] is False


def test_quality_gate7_safety():
    gate = DataQualityGate()

    # Fungal disease + Streptocycline antibiotic -> FAIL
    fail_fungal = gate.gate7_safety("Grapes Powdery Mildew", "Fungal Disease", "द्राक्षावरील भुरी रोगासाठी स्ट्रेप्टोसायक्लीन ५ ग्रॅम फवारा.")
    assert fail_fungal[0] is False

    # Viral disease + Streptocycline -> FAIL
    fail_viral = gate.gate7_safety("Chilli Leaf Curl", "Viral Disease", "मिरची बोकड्या रोगावर स्ट्रेप्टोसायक्लीन फवारा.")
    assert fail_viral[0] is False

    # Chemical pesticide without PPE -> FAIL
    fail_ppe = gate.gate7_safety("Cotton Bollworm", "Pest", "कपाशीवरील अळीसाठी इमिडाक्लोप्रिड ०.३ मिली/लिटर फवारा.")
    assert fail_ppe[0] is False

    # Chemical pesticide with PPE -> PASS
    pass_safe = gate.gate7_safety("Cotton Bollworm", "Pest", "कपाशीवरील अळीसाठी इमिडाक्लोप्रिड ०.३ मिली/लिटर फवारा. फवारणी करताना मास्क व PPE किट वापरा.")
    assert pass_safe[0] is True


def test_super_quality_worker_enhancer():
    worker = SuperQualityWorker()
    thin_record = {
        "id": "thin_001",
        "crop": "Sesame",
        "title_mr": "तीळ फुलोरा",
        "content_mr": "तिळ पिकात फुलोरा अवस्थेत पाण्याचा ताण पडल्यास फुलगळ होते.",
        "source": "https://nrcgrapes.icar.gov.in / ICAR Advisory"
    }

    enhanced = worker.enhance_thin_document(thin_record)
    assert enhanced["is_enhanced"] is True
    assert len(enhanced["content_mr"]) > 350
    assert "तीळ" in enhanced["content_mr"]  # typo fixed
    assert "NPK" in enhanced["content_mr"] or "खत" in enhanced["content_mr"]


def test_super_quality_worker_batch():
    worker = SuperQualityWorker()
    records = [
        {
            "id": "rec_001",
            "crop": "Mustard",
            "title_mr": "मोहरी खत डोस",
            "content_mr": "मोहरी पिकाला प्रति एकर युरिया १०० किलो व गंधक २० किलो द्यावे. फवारणी करताना मास्क वापरा.",
            "source": "https://drmr.icar.gov.in / ICAR Advisory"
        }
    ]

    outputs, report = worker.process_batch(records)
    assert len(outputs) == 1
    assert report["passed_records"] == 1
    assert report["gate_pass_rate"] >= 0.75

    report_file = REPO_ROOT / "factory" / "state" / "quality_report.json"
    assert report_file.exists()
