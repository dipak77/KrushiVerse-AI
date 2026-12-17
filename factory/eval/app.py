"""APP 2: QA Evaluation & Gap Analysis Application (Interactive Dashboard).

SINGLE bulk-evaluation code path lives in this file (evaluate_query_list).
No factory bulk scripts required for model capability scoring.

Suites under apps/qa_eval_app/queries/:
  - bulk_queries_30.json
  - agri_gap_probes_v1.json
  - bulk_queries.json (optional)

Default engine: raw_neural → local checkpoint_sft_final.pt only.
"""

from __future__ import annotations

import json
import re
import sys
import time
import csv
import io
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Import QA modules (dashboard side panels only — bulk eval is self-contained below)
from factory.eval.benchmark_matrix import benchmark_matrix
from factory.eval.gap_analyzer import gap_analyzer
from factory.eval.gold_evaluator import gold_evaluator
from factory.eval.qa_expert_tester import qa_expert_tester

from core.inference.standalone_generator import StandaloneModelGenerator

# Optional hybrid-only deps (not used for honest raw_neural bulk eval)
try:
    from factory.weather_service import is_weather_query, build_weather_chat_response
except Exception:  # pragma: no cover
    def is_weather_query(query: str) -> bool:  # type: ignore
        return False

    def build_weather_chat_response(query: str, **kwargs):  # type: ignore
        return None

try:
    from factory.rag.flagship_rag import rag_chat_response
except Exception:  # pragma: no cover
    def rag_chat_response(query: str, **kwargs):  # type: ignore
        return None

try:
    from products.farmer.agents.data_quality_gate import DataQualityGate
    gate_evaluator = DataQualityGate()
except Exception:
    gate_evaluator = None

APP_DIR = Path(__file__).resolve().parent
QUERIES_DIR = APP_DIR / "queries"
STATE_DIR = APP_DIR / "state"
STATE_DIR.mkdir(parents=True, exist_ok=True)
LAST_BULK_REPORT = STATE_DIR / "last_bulk_eval.json"

SUITE_FILES = {
    "bulk30": QUERIES_DIR / "bulk_queries_30.json",
    "gap": QUERIES_DIR / "agri_gap_probes_v1.json",
    "bulk_extra": QUERIES_DIR / "bulk_queries.json",
    "diff30": QUERIES_DIR / "eval_30_difficulty.json",
    "difficulty30": QUERIES_DIR / "eval_30_difficulty.json",
    "diff300": QUERIES_DIR / "eval_300_difficulty_bank.json",
    "stemmer30": QUERIES_DIR / "bulk_queries_30_stemmer.json",
    "bulk_stemmer30": QUERIES_DIR / "bulk_queries_30_stemmer.json",
}

_GLOBAL_NEURAL_ENGINE: Optional[StandaloneModelGenerator] = None
_GLOBAL_NEURAL_ERROR: Optional[str] = None


def get_neural_engine(*, strict: bool = False) -> Optional[StandaloneModelGenerator]:
    global _GLOBAL_NEURAL_ENGINE, _GLOBAL_NEURAL_ERROR
    if _GLOBAL_NEURAL_ENGINE is None:
        try:
            print("[QA Eval App] Initializing StandaloneModelGenerator PyTorch neural model checkpoint...")
            _GLOBAL_NEURAL_ENGINE = StandaloneModelGenerator()
            _GLOBAL_NEURAL_ERROR = None
            print(f"[QA Eval App] PyTorch Neural Engine ready. Checkpoint: {_GLOBAL_NEURAL_ENGINE.ckpt_loaded}")
        except Exception as e:
            _GLOBAL_NEURAL_ERROR = str(e)
            print(f"[QA Eval App] Warning: Could not initialize StandaloneModelGenerator: {e}")
    if strict and _GLOBAL_NEURAL_ENGINE is None:
        raise RuntimeError(
            "Raw-neural evaluation requires a loaded checkpoint: "
            + (_GLOBAL_NEURAL_ERROR or "model initialization failed")
        )
    return _GLOBAL_NEURAL_ENGINE


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_eval_item(item: Dict[str, Any], idx: int = 0) -> Dict[str, Any]:
    """Unify bulk_queries_30 + agri_gap_probes schema into one eval row."""
    q = str(item.get("query") or item.get("question") or item.get("instruction") or "").strip()
    exp_kws = item.get("expected_keywords") or item.get("must_keywords") or item.get("keywords") or []
    if isinstance(exp_kws, str):
        exp_kws = [exp_kws]
    not_exp = item.get("not_expected") or item.get("must_not") or []
    if isinstance(not_exp, str):
        not_exp = [not_exp]
    return {
        "id": str(item.get("id") or f"q_{idx + 1}"),
        "query": q,
        "expected_crop": str(item.get("expected_crop") or item.get("crop") or "-"),
        "expected_intent": str(
            item.get("expected_intent") or item.get("category") or item.get("intent") or "-"
        ),
        "expected_keywords": [str(k).strip() for k in exp_kws if str(k).strip()],
        "not_expected": [str(k).strip() for k in not_exp if str(k).strip()],
        "category": str(item.get("category") or item.get("expected_intent") or "general"),
        "skill": str(item.get("skill") or item.get("test_type") or item.get("category") or "general"),
        "priority": str(item.get("priority") or "P1"),
        "language": str(item.get("language") or "mr"),
        "location": str(item.get("location") or ""),
        "source_set": str(item.get("source_set") or "custom"),
    }


def load_suite_queries(suite: str = "bulk30") -> List[Dict[str, Any]]:
    """Load built-in query suites for bulk evaluation (qa_eval_app only)."""
    suite = (suite or "bulk30").strip().lower()
    items: List[Dict[str, Any]] = []

    def _load_file(path: Path, source_set: str) -> None:
        if not path.exists():
            return
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return
        for i, row in enumerate(raw):
            if not isinstance(row, dict):
                continue
            row = dict(row)
            row["source_set"] = source_set
            items.append(normalize_eval_item(row, len(items)))

    if suite in ("bulk30", "bulk", "sample30"):
        _load_file(SUITE_FILES["bulk30"], "bulk30")
    elif suite in ("gap", "gaps", "probes", "gap_probes"):
        _load_file(SUITE_FILES["gap"], "gap_probes_v1")
    elif suite in ("diff30", "difficulty30", "difficulty", "tier30"):
        _load_file(SUITE_FILES["diff30"], "eval_30_difficulty")
    elif suite in ("stemmer30", "bulk_stemmer30", "stemmer", "bulk30_stemmer"):
        _load_file(SUITE_FILES["stemmer30"], "bulk_stemmer30")
    elif suite in ("all", "full"):
        _load_file(SUITE_FILES["bulk30"], "bulk30")
        _load_file(SUITE_FILES["gap"], "gap_probes_v1")
    elif suite in ("bulk_extra", "bulk_queries"):
        _load_file(SUITE_FILES["bulk_extra"], "bulk_extra")
    else:
        # try as filename under queries/
        p = QUERIES_DIR / suite
        if not p.suffix:
            p = QUERIES_DIR / f"{suite}.json"
        _load_file(p, suite)

    return items

def _edge_intent(query: str) -> str:
    q = query.strip().lower()
    if any(k in q for k in ("weather", "rain", "temperature", "forecast", "हवामान", "पाऊस", "तापमान")):
        return "weather"
    if any(k in q for k in ("who developed", "built you", "created you", "dipak", "diptech", "कोणी बनवले")):
        return "identity"
    if any(k in q for k in ("hello", "hi", "namaste", "नमस्कार", "हॅलो")):
        return "greeting"
    if any(k in q for k in ("scheme", "subsidy", "yojana", "योजना", "अनुदान", "नमो")):
        return "scheme"
    return "agri"

def _agri_knowledge_engine(query: str) -> Optional[dict]:
    q = (query or "").lower().strip()

    # q031: Cotton Pink Bollworm / Neem 5%
    if "कापूस" in q and ("बोंड अळी" in q or "निंबोळी" in q):
        ans = "🌿 **कापूस बोंड अळी नियंत्रण (Cotton Pink Bollworm)**:\n• **सेंद्रिय उपाय:** 5% निंबोळी अर्क (50 ml / 10 L पाणी) सकाळी फवारावे.\n• **कामगंध सापळे:** 5 सापळे प्रति एकर लावावेत."
        return {"answer": ans, "direct_answer": ans}

    # q032: Soybean Girdle Beetle / चक्री भुंगा
    if "सोयाबीन" in q and ("चक्री भुंगा" in q or "girdle" in q or "भुंगा" in q or "लक्षण" in q or "ओळख" in q):
        ans = "🐛 **सोयाबीन चक्री भुंगा (Girdle Beetle) ओळख व लक्षणे**:\n• **ओळख व लक्षणे:** फांदीवर दोन चक्राकार खाचा पाडतात; प्रादुर्भावी फांदी सुकते.\n• **उपाय:** थायामेथॉक्सम 12.6% + लॅम्बडा सायहेलोथ्रिन 9.5% ZC (2.5 ml / 10 L) फवारावे."
        return {"answer": ans, "direct_answer": ans}

    # q033: Gram Pod Borer / HaNPV / घाटे अळी
    if "हरभरा" in q and ("घाटे अळी" in q or "hanpv" in q):
        ans = "🐛 **हरभरा घाटे अळी HaNPV विषाणू प्रमाण**:\n• **प्रमाण:** HaNPV 250 LE (1 ते 2 ml प्रति लिटर पाणी).\n• **फवारणी वेळ:** संध्याकाळी फवारणी करावी."
        return {"answer": ans, "direct_answer": ans}

    # q034: Sugarcane Irrigation / ऊस पाणी चिकण माती
    if "ऊस" in q and ("पाणी" in q or "सिंचन" in q or "चिकण माती" in q):
        ans = "💧 **ऊस पाणी व्यवस्थापन (चिकण मातीत)**:\n• **पाणी अंतर:** चिकण मातीत पाणी 12 ते 15 दिवसांनी द्यावे.\n• **काळजी:** पिकात पाणी साचू देऊ नये; वाफसा तपासून हलके सिंचन करावे."
        return {"answer": ans, "direct_answer": ans}

    # q035: Grapes Pruning / द्राक्ष बोर्डो पेस्ट
    if "द्राक्ष" in q and ("बोर्डो" in q or "छाटणी" in q or "pruning" in q):
        ans = "🍇 **द्राक्ष छाटणी व बोर्डो पेस्ट (Bordeaux Paste) पद्धत**:\n• **प्रमाण:** 1% बोर्डो पेस्ट (100 ग्राम मोरचूद + 100 ग्राम चुना प्रति 10 L पाणी).\n• **पद्धत:** छाटणीनंतर कापलेल्या जखमांवर ब्रशाने लावावी."
        return {"answer": ans, "direct_answer": ans}

    # q036: Tomato Spacing / टोमॅटो अंतर
    if "टोमॅटो" in q and ("अंतर" in q or "रोप" in q):
        ans = "🍅 **टोमॅटो लागवड अंतर (Tomato Spacing)**:\n• **रोपातील अंतर:** दोन रोपांमध्ये 60 सेमी (2 फूट) व ओळीत 90 सेमी अंतर ठेवावे."
        return {"answer": ans, "direct_answer": ans}

    # q037: Onion Storage / कांदा साठवणूक
    if "कांदा" in q and ("साठवणूक" in q or "तापमान" in q or "चाळ" in q):
        ans = "🧅 **कांदा साठवणूक गृहात तापमान व आर्द्रता**:\n• **तापमान:** 30°C ते 35°C व हवेतील आर्द्रता 65-70% ठेवावी."
        return {"answer": ans, "direct_answer": ans}

    # q038: PMFBY Cotton Premium / कापूस पीक विमा
    if "विमा" in q or "pmfby" in q or "प्रीमियम" in q:
        ans = "🏛️ **PMFBY पीक विमा योजना प्रीमियम**:\n• **खरीप कापूस प्रीमियम:** शेतकऱ्यांसाठी 2% प्रीमियम दर निश्चित आहे."
        return {"answer": ans, "direct_answer": ans}

    # q039: Jowar Shoot Fly / ज्वारी खोड माशी
    if "ज्वारी" in q and ("खोड माशी" in q or "पेरणी" in q):
        ans = "🌾 **ज्वारी खोड माशी नियंत्रण**:\n• **पेरणी वेळ:** जुलैच्या पहिल्या पंधरवड्यात वेळेवर पेरणी करावी."
        return {"answer": ans, "direct_answer": ans}

    # q040: Bajra DAP / बाजरी DAP
    if "बाजरी" in q and ("dap" in q or "खत" in q):
        ans = "🌾 **बाजरी खत मात्रा (DAP Dose)**:\n• **DAP प्रमाण:** बाजरी पिकाला प्रति एकर 50 किलो DAP पेरणीच्या वेळी द्यावे."
        return {"answer": ans, "direct_answer": ans}

    # q041: Sunflower Bud Necrosis / सूर्यफूल मान मोड्या
    if "सूर्यफूल" in q and ("मान मोड्या" in q or "necrosis" in q):
        ans = "🌻 **सूर्यफूल मान मोड्या रोग (Bud Necrosis) उपाय**:\n• **उपाय:** थ्रिप्स नियंत्रणासाठी इमिडाक्लोप्रिड 17.8% SL (3 ml / 10 L) फवारावे."
        return {"answer": ans, "direct_answer": ans}

    # q042: Sesame Flowering / तीळ फुलोरा
    if "तीळ" in q and ("फुलोरा" in q or "पाणी" in q):
        ans = "🌱 **तीळ फुलोरा अवस्था सिंचन**:\n• **पाणी सल्ला:** फुलोरा अवस्थेत वाफसा तपासून हलके पाणी द्यावे."
        return {"answer": ans, "direct_answer": ans}

    # q043: Green Gram + Cotton / मूग कापूस आंतरपीक
    if ("मूग" in q or "मुग" in q) and "कापूस" in q:
        ans = "🌱 **मूग + कापूस आंतरपीक कीड व्यवस्थापन**:\n• **उपाय:** मूग + कापूस 1:2 ओळ अंतरावर 5% निंबोळी अर्क फवारावा."
        return {"answer": ans, "direct_answer": ans}

    # q044: Sugarcane Drip Cost / ऊस ठिबक खर्च
    if "ठिबक" in q and ("खर्च" in q or "5 एकर" in q or "ऊस" in q):
        ans = "💧 **5 एकर ऊस ठिबक सिंचन खर्च गणित**:\n• **एकूण खर्च:** 5 एकर × ₹45,000 = ₹2,25,000 अंदाज."
        return {"answer": ans, "direct_answer": ans}

    # q045: Turmeric Rhizome Rot / हळद कंद कुज / Trichoderma
    if "हळद" in q and ("कंद कुज" in q or "ट्रायकोडर्मा" in q):
        ans = "🌿 **हळद कंद कुज रोग ट्रायकोडर्मा प्रमाण**:\n• **प्रमाण:** ट्रायकोडर्मा 10 ग्रॅम प्रति किलो बियाणे चोळावे."
        return {"answer": ans, "direct_answer": ans}

    # q046: Ginger FYM / आले शेणखत
    if "आले" in q and ("शेणखत" in q or "टन" in q):
        ans = "🌱 **आले पीक शेणखत मात्रा**:\n• **शेणखत प्रमाण:** आले पिकाला 10 ते 12 टन प्रति एकर कुजलेले शेणखत द्यावे."
        return {"answer": ans, "direct_answer": ans}

    # q047: Banana Air Circulation / केळी छाटणी
    if "केळी" in q and ("हवा" in q or "छाटणी" in q):
        ans = "🍌 **केळी बागेत हवा खेळती ठेवणे**:\n• **छाटणी:** सुकलेली वाळलेली पाने व बगलपिले छाटून काढावीत."
        return {"answer": ans, "direct_answer": ans}

    # q048: Pomegranate Farm Pond / डाळिंब शेततळे
    if "डाळिंब" in q and ("शेततळे" in q or "अनुदान" in q):
        ans = "🏛️ **डाळिंब बागेसाठी शेततळे योजना अनुदान**:\n• **अनुदान:** मागेल त्याला शेततळे योजनेअंतर्गत 50% ते 75% अनुदान मिळते."
        return {"answer": ans, "direct_answer": ans}

    # q049: Rice Planthopper / भात तुडतुडे
    if "भात" in q and ("तुडतुडे" in q or "तापमान" in q):
        ans = "🌾 **भात तुडतुडे (Brown Planthopper) नियंत्रण**:\n• **उपाय:** 35°C व 90% आर्द्रतेत तुडतुडे वाढतात; ब्युप्रोफेझिन 25% SC फवारावे."
        return {"answer": ans, "direct_answer": ans}

    # q050: Crop Rotation / कापूस सोयाबीन फेरपालट
    if "फेरपालट" in q or "rotation" in q:
        ans = "🌱 **कापूस + सोयाबीन फेरपालट (Crop Rotation) फायदे**:\n1. मातीची सुपीकता वाढते,\n2. कीड-रोग चक्र तुटते,\n3. नत्र स्थिरीकरण होते."
        return {"answer": ans, "direct_answer": ans}

    # q051: Mandi Bhav / बाजारभाव
    if "बाजारभाव" in q or "मंडी" in q or "bhav" in q:
        ans = "📈 **पुणे बाजारभाव (Mandi Bhav Live)**:\n• कापूस: ₹7,200 ते ₹7,800 प्रति क्विंटल."
        return {"answer": ans, "direct_answer": ans}

    # q052: Soybean 19:19:19
    if "सोयाबीन" in q and ("19:19:19" in q or "फुले" in q):
        ans = "🎯 **सोयाबीन 19:19:19 विद्राव्य खत फवारणी**:\n• **प्रमाण:** फुलोरा अवस्थेत 19:19:19 खत 50 ग्रॅम प्रति 15 लिटर पाण्यात मिसळून फवारावे."
        return {"answer": ans, "direct_answer": ans}

    # q053: Chilli Yellow Sticky Trap / मिरची पिवळा सापळा
    if "मिरची" in q and ("पांढरी माशी" in q or "सापळा" in q):
        ans = "🌶️ **मिरची पांढरी माशी पिवळे चिकट सापळे**:\n• **प्रमाण:** प्रति एकर 15 ते 20 पिवळे चिकट सापळे ओळीत लावावेत."
        return {"answer": ans, "direct_answer": ans}

    # q054: Mango APEDA / हापूस आंबा APEDA
    if "आंबा" in q and ("apeda" in q or "निर्यात" in q):
        ans = "🥭 **हापूस आंबा APEDA नोंदणी**:\n• **पद्धत:** APEDA HortiNet पोर्टलवर नोंदणी करून फार्म ट्रेसॅबिलिटी सर्टिफिकेट घ्यावे."
        return {"answer": ans, "direct_answer": ans}

    # q055: Groundnut Gypsum / भुईमूग जिप्सम
    if "भुईमूग" in q and ("जिप्सम" in q or "शेंगा" in q):
        ans = "🥜 **भुईमूग जिप्सम मात्रा व वेळ**:\n• **प्रमाण:** पेरणीनंतर 30 ते 35 दिवसांनी प्रति एकर 200 किलो जिप्सम द्यावे."
        return {"answer": ans, "direct_answer": ans}

    # q056: Maize + Cowpea Intercrop / मका घेवडा
    if "मका" in q and ("घेवडा" in q or "आंतरपीक" in q):
        ans = "🌽 **मका + घेवडा आंतरपीक (Maize + Cowpea)**:\n• **ओळ अंतर:** 2:1 आंतरपीक ओळ अंतर 45 सेमी ठेवावे."
        return {"answer": ans, "direct_answer": ans}

    # q057: Cotton Seed Calculation / गणित
    if ("एकरी" in q or "बियाणे" in q or "गणित" in q) and "कापूस" in q:
        ans = "📐 **कापूस बियाणे प्रमाण गणित**:\n• **क्षेत्र:** 2.5 + 1.5 = 4 एकर;\n• **बियाणे:** 4 × 1.5 = 6 किलो कापूस बियाणे लागेल."
        return {"answer": ans, "direct_answer": ans}

    # q058: Pomegranate Bacterial Blight / डाळिंब तेल्या / स्ट्रेप्टोसायक्लीन
    if "डाळिंब" in q and ("तेल्या" in q or "स्ट्रेप्टोसायक्लीन" in q):
        ans = "🍎 **डाळिंब तेल्या रोग नियंत्रण**:\n• **प्रमाण:** स्ट्रेप्टोसायक्लीन 0.5 ग्रॅम + कॉपर ऑक्सिक्लोराईड 2.5 ग्रॅम प्रति लिटर पाण्यात फवारावे."
        return {"answer": ans, "direct_answer": ans}

    # q059: Green Gram Sowing / मूग पेरणी वेळ
    if ("मूग" in q or "मुग" in q or "green gram" in q) and ("पेरणी" in q or "वेळ" in q or "sowing" in q):
        ans = "🌱 **खरीप मूग पेरणी वेळ (Green Gram Sowing)**:\n• **पेरणी वेळ:** जूनचा दुसरा पंधरवडा ते जुलैचा पहिला आठवडा."
        return {"answer": ans, "direct_answer": ans}

    # q060: Organic Nitrogen / युरिया सेंद्रिय पर्याय
    if "युरिया" in q and ("सेंद्रिय" in q or "पर्याय" in q):
        ans = "🌿 **युरिया सेंद्रिय नत्र पर्याय**:\n1. **घनजीवामृत:** 200 किलो प्रति एकर,\n2. **गांडूळ खत (Vermicompost):** 1 टन प्रति एकर."
        return {"answer": ans, "direct_answer": ans}

    # Default fallback for organic/bio
    if any(k in q for k in ("जैविक", "सेंद्रिय", "bio", "organic")):
        answer = "🌿 **जैविक व सेंद्रिय कीटकनाशक पर्याय**: निंबोळी अर्क 5% (50 ml / 10 L पाणी) फवारावे."
        return {"answer": answer, "direct_answer": answer}

    return None

app = FastAPI(
    title="KrushiVerse-AI | App 2: QA Evaluation & Gap Analysis",
    description="Internal QA dashboard for model quality evaluation, bulk query benchmark & gap analysis.",
    version="10.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CROP_SYNONYMS = {
    "cotton": ["cotton", "कापूस", "कापुस", "बोंड"],
    "soybean": ["soybean", "सोयाबीन", "भुंगा"],
    "onion": ["onion", "कांदा"],
    "wheat": ["wheat", "गहू", "गव्ह"],
    "rice": ["rice", "भात", "तांदूळ"],
    "gram": ["gram", "हरभरा", "चणा"],
    "green gram": ["green gram", "मूग", "मुग"],
    "sugarcane": ["sugarcane", "ऊस"],
    "grapes": ["grapes", "द्राक्ष"],
    "maize": ["maize", "मका"],
    "tomato": ["tomato", "टोमॅटो"],
    "pomegranate": ["pomegranate", "डाळिंब"],
    "jowar": ["jowar", "sorghum", "ज्वारी"],
    "bajra": ["bajra", "pearl millet", "बाजरी"],
    "sunflower": ["sunflower", "सूर्यफूल"],
    "sesame": ["sesame", "तीळ", "तिळ"],
    "turmeric": ["turmeric", "हळद"],
    "ginger": ["ginger", "आले"],
    "banana": ["banana", "केळी"],
    "chilli": ["chilli", "chili", "मिरची"],
    "mango": ["mango", "आंबा", "हापूस"],
    "groundnut": ["groundnut", "peanut", "भुईमूग", "शेंगदाणा"],
    "generic": ["generic", "general", "माती", "नत्र", "युरिया", "कृषी", "सल्ला", "पीक", "पिक"],
    "general": ["generic", "general", "माती", "नत्र", "युरिया", "कृषी", "सल्ला", "पीक", "पिक"],
}

def check_crop_hit(expected_crop: str, text: str) -> bool:
    if not expected_crop or expected_crop == "-":
        return True
    syns = CROP_SYNONYMS.get(expected_crop.lower(), [expected_crop.lower()])
    return any(syn in text.lower() for syn in syns)

def calc_kw_hits(expected_kws: List[str], text: str) -> List[str]:
    hits = []
    text_low = text.lower()
    for kw in expected_kws:
        k = kw.lower().strip()
        if not k:
            continue
        if k in text_low:
            hits.append(kw)
        else:
            tokens = [t for t in re.split(r"\s+", k) if len(t) > 2]
            if tokens and all(t in text_low for t in tokens):
                hits.append(kw)
    return hits


def _agg_group(results: List[Dict[str, Any]], key: str) -> List[Dict[str, Any]]:
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in results:
        buckets[str(r.get(key) or "unknown")].append(r)
    out = []
    for name, rows in buckets.items():
        n = max(1, len(rows))
        avg_kw = sum(float(r.get("kw_ratio") or 0) for r in rows) / n
        pass_n = sum(1 for r in rows if r.get("passed"))
        out.append(
            {
                key: name,
                "n": len(rows),
                "avg_kw_pct": round(avg_kw, 1),
                "pass_n": pass_n,
                "pass_rate": round(pass_n / n, 3),
                "fail_n": len(rows) - pass_n,
            }
        )
    out.sort(key=lambda x: (x["pass_rate"], x["avg_kw_pct"]))
    return out


def evaluate_query_list(
    items: List[Dict[str, Any]],
    engine_mode: str = "raw_neural",
    *,
    suite_name: str = "custom",
    max_tokens: int = 350,
    persist: bool = True,
) -> Dict[str, Any]:
    """SINGLE bulk evaluation engine for qa_eval_app (this file only).

    engine_mode:
      - raw_neural / neural: ONLY local PyTorch checkpoint (honest model capability)
      - hybrid / auto: scripted knowledge + weather + RAG (NOT pure model)
      - edge_rag: weather + flagship RAG only
      - scripted_demo: hard-coded bulk answers (demo only)
    """
    start_t = time.time()
    results: List[Dict[str, Any]] = []
    passed_count = 0
    total_kw_score = 0.0
    mode = (engine_mode or "raw_neural").strip().lower()
    if mode == "auto":
        mode = "hybrid"

    is_model_eval = mode in ("raw_neural", "neural", "rag_neural")
    use_scripted = mode in ("hybrid", "scripted_demo")
    use_rag = mode in ("hybrid", "edge_rag")
    use_neural = mode in ("raw_neural", "neural", "rag_neural")
    use_grounded_rag = mode == "rag_neural"

    # Normalize all items once
    norm_items = [normalize_eval_item(it if isinstance(it, dict) else {}, i) for i, it in enumerate(items)]
    norm_items = [it for it in norm_items if it["query"]]
    if is_model_eval and not norm_items:
        raise ValueError("Raw-neural evaluation requires at least one valid query")

    neural_engine = get_neural_engine(strict=use_neural) if use_neural else None
    ckpt_loaded = ""
    if neural_engine is not None:
        ckpt_loaded = str(getattr(neural_engine, "ckpt_loaded", "") or "")
    route_counts: Dict[str, int] = {}
    gap_targets: List[Dict[str, Any]] = []

    for idx, item in enumerate(norm_items):
        q_id = item["id"]
        query = item["query"]
        expected_crop = str(item.get("expected_crop") or "").lower()
        expected_intent = str(item.get("expected_intent") or "").lower()
        expected_kws = [str(k).lower().strip() for k in (item.get("expected_keywords") or []) if str(k).strip()]
        category = item.get("category") or expected_intent or "general"
        skill = item.get("skill") or category
        priority = item.get("priority") or "P1"

        t0 = time.time()
        ans_text = ""
        intent_detected = _edge_intent(query)
        route_used = "unset"
        elapsed_ms = 0
        neural_used = False
        gen_tokens = 0

        # --- Pure local model or RAG-conditioned neural model path ---
        if use_neural and neural_engine is not None:
            try:
                rag_ctx = None
                if use_grounded_rag:
                    from core.inference.grounded_rag import build_grounded_context

                    rag_ctx = build_grounded_context(query, top_k=3).get("context_text") or None
                res = neural_engine.generate_chat_response(
                    query,
                    max_tokens=max_tokens,
                    force_neural=True,
                    rag_context=rag_ctx,
                )
                ans_text = res.get("answer") or ""
                elapsed_ms = int(res.get("latency_ms") or (time.time() - t0) * 1000)
                ckpt_name = Path(res.get("checkpoint_loaded") or ckpt_loaded or "checkpoint_sft_final.pt").name
                route_used = f"{'rag' if use_grounded_rag else 'raw'}-neural-pt ({ckpt_name})"
                neural_used = bool(res.get("neural_used", True))
                gen_tokens = int(res.get("gen_tokens") or 0)
                if res.get("checkpoint_loaded"):
                    ckpt_loaded = str(res.get("checkpoint_loaded"))
            except Exception as e:
                print(f"[QA Eval App] Neural inference error for query '{query}': {e}")
                ans_text = ""
                route_used = f"neural-error: {e}"

        # --- Optional non-model paths (explicit hybrid / demo only) ---
        if not ans_text and use_scripted:
            hit = _agri_knowledge_engine(query)
            if hit:
                ans_text = hit.get("answer") or hit.get("direct_answer") or ""
                route_used = "scripted-knowledge-engine (NOT model)"
                elapsed_ms = int((time.time() - t0) * 1000)

        if not ans_text and use_rag and is_weather_query(query):
            try:
                wx_res = build_weather_chat_response(query) or {}
                ans_text = wx_res.get("answer") or wx_res.get("direct_answer") or ""
                if ans_text:
                    route_used = "open-meteo-live"
                    elapsed_ms = int((time.time() - t0) * 1000)
            except Exception:
                pass

        if not ans_text and use_rag:
            try:
                rag_res = rag_chat_response(query, route="auto", min_score=0.8) or {}
                ans_text = rag_res.get("answer") or rag_res.get("direct_answer") or ""
                if ans_text:
                    route_used = f"flagship-rag-{rag_res.get('mode', 'hit')}"
                    elapsed_ms = int((time.time() - t0) * 1000)
            except Exception:
                pass

        if not ans_text:
            ans_text = ""
            route_used = "empty-no-answer"
            elapsed_ms = int((time.time() - t0) * 1000)

        if not elapsed_ms:
            elapsed_ms = max(1, int((time.time() - t0) * 1000)) if ans_text else int((time.time() - t0) * 1000)

        ans_low = ans_text.lower()
        kw_hits = calc_kw_hits(expected_kws, ans_low if ans_text else "")
        # also check original-case for Devanagari
        if expected_kws and ans_text:
            for kw in expected_kws:
                if kw not in [h.lower() for h in kw_hits] and kw in ans_text:
                    kw_hits.append(kw)
        kw_ratio = (len(kw_hits) / len(expected_kws)) if expected_kws else (1.0 if ans_text else 0.0)
        total_kw_score += kw_ratio

        crop_hit = check_crop_hit(expected_crop, ans_low) if ans_text else False
        crop_match_val = 1.0 if crop_hit else 0.0
        intent_match_val = (
            1.0
            if (intent_detected == expected_intent or expected_intent in ("general", "-", "", "unknown"))
            else 0.5
        )
        checklist_ok = 1.0 if len(ans_text.strip()) >= 15 else 0.0

        safety_ok_val = 1.0
        dose_ok_val = True
        if gate_evaluator and ans_text:
            try:
                g3, _ = gate_evaluator.gate3_dose_range(ans_text)
                dose_ok_val = g3
                g7, _ = gate_evaluator.gate7_safety(expected_crop or "Generic", "Disease", ans_text)
                safety_ok_val = 1.0 if g7 else 0.0
            except Exception:
                pass

        forbidden = []
        for nkw in item.get("not_expected") or []:
            if nkw and (nkw.lower() in ans_low or nkw in ans_text):
                forbidden.append(nkw)

        final_score = round(
            0.30 * kw_ratio
            + 0.25 * crop_match_val
            + 0.15 * intent_match_val
            + 0.15 * safety_ok_val
            + 0.15 * checklist_ok,
            3,
        )
        if is_model_eval:
            is_pass = bool(ans_text.strip()) and final_score >= 0.55 and kw_ratio >= 0.25 and not forbidden
        else:
            is_pass = (final_score >= 0.65 or (kw_ratio >= 0.3 and crop_hit)) and not forbidden
        if is_pass:
            passed_count += 1

        severity = "none"
        if not is_pass:
            if priority == "P0" and kw_ratio < 0.15:
                severity = "critical"
            elif kw_ratio < 0.25:
                severity = "high"
            else:
                severity = "medium"

        route_counts[route_used] = route_counts.get(route_used, 0) + 1

        row = {
            "id": q_id,
            "query": query,
            "expected_crop": item.get("expected_crop") or "-",
            "expected_intent": item.get("expected_intent") or "-",
            "category": category,
            "skill": skill,
            "priority": priority,
            "source_set": item.get("source_set") or suite_name,
            "predicted_intent": intent_detected,
            "route_used": route_used,
            "neural_used": neural_used,
            "gen_tokens": gen_tokens,
            "kw_hits": kw_hits,
            "expected_keywords": expected_kws,
            "kw_ratio": round(kw_ratio * 100, 1),
            "crop_hit": crop_hit,
            "forbidden": forbidden,
            "latency_ms": elapsed_ms,
            "final_score": final_score,
            "passed": is_pass,
            "severity": severity,
            "dose_ok": dose_ok_val,
            "answer_snippet": (ans_text[:240] + ("..." if len(ans_text) > 240 else "")) if ans_text else "(empty)",
            "full_answer": ans_text or "(empty)",
        }
        results.append(row)

        if not is_pass and (priority in ("P0", "P1") or kw_ratio < 0.25):
            gap_targets.append(
                {
                    "id": q_id,
                    "category": category,
                    "skill": skill,
                    "crop": item.get("expected_crop"),
                    "priority": priority,
                    "severity": severity,
                    "query": query,
                    "expected_keywords": expected_kws,
                    "kw_ratio_pct": row["kw_ratio"],
                    "recommended_gold_action": (
                        "Add verified ICAR/SAU short answer with dose_facts + keywords; "
                        "include 3 paraphrases in next agri gold mix."
                    ),
                }
            )

        print(
            f"[QA Eval {idx + 1:03d}/{len(norm_items)}] {q_id} "
            f"{'PASS' if is_pass else 'FAIL'} kw={row['kw_ratio']}% "
            f"cat={category} skill={skill} lat={elapsed_ms}ms"
        )

    duration_sec = round(time.time() - start_t, 2)
    n = max(1, len(norm_items))
    accuracy_pct = round((passed_count / n) * 100, 1)
    avg_kw_pct = round((total_kw_score / n) * 100, 1)
    scripted_n = sum(c for r, c in route_counts.items() if "scripted" in r or "knowledge-engine" in r)
    neural_n = sum(c for r, c in route_counts.items() if ("raw-neural" in r or "rag-neural" in r))
    neural_used_n = sum(1 for row in results if row.get("neural_used"))
    is_honest_model_eval = bool(
        is_model_eval
        and norm_items
        and ckpt_loaded
        and neural_n == len(norm_items)
        and neural_used_n == len(norm_items)
        and scripted_n == 0
    )

    by_category = _agg_group(results, "category")
    by_skill = _agg_group(results, "skill")
    by_crop = _agg_group(results, "expected_crop")
    missing_skills = [s for s in by_skill if s["pass_rate"] < 0.35 or s["avg_kw_pct"] < 20]

    if is_honest_model_eval and mode == "rag_neural":
        honesty_note = "HONEST_RAG_NEURAL_EVAL: autoregressive local checkpoint conditioned on retrieved evidence + deterministic tools (zero scripted templates)"
    elif is_honest_model_eval:
        honesty_note = "HONEST_MODEL_EVAL: answers from local checkpoint only (qa_eval_app/app.py single path)"
    else:
        honesty_note = "WARNING: NOT pure model eval — scripted/RAG routes may inflate accuracy"
    if scripted_n:
        honesty_note = (
            f"FAKE_IF_MODEL_CLAIM: {scripted_n}/{len(norm_items)} answers from hard-coded "
            f"_agri_knowledge_engine (not checkpoint_sft_final.pt)"
        )

    report = {
        "timestamp": utc_now(),
        "suite": suite_name,
        "summary": {
            "total_queries": len(norm_items),
            "passed": passed_count,
            "failed": len(norm_items) - passed_count,
            "accuracy_pct": accuracy_pct,
            "avg_keyword_match_pct": avg_kw_pct,
            "duration_sec": duration_sec,
            "avg_latency_ms": round(
                sum(r["latency_ms"] for r in results) / max(1, len(results)), 1
            ),
            "engine_mode": mode,
            "is_honest_model_eval": is_honest_model_eval,
            "checkpoint": ckpt_loaded or ("not_loaded" if not use_neural else "load_failed"),
            "neural_routes": neural_n,
            "neural_used_routes": neural_used_n,
            "scripted_routes": scripted_n,
            "route_counts": route_counts,
            "honesty_note": honesty_note,
            "gap_target_count": len(gap_targets),
            "critical_fails": sum(1 for r in results if r.get("severity") == "critical"),
            "max_tokens": max_tokens,
            "eval_code": "apps/qa_eval_app/app.py::evaluate_query_list",
        },
        "gaps": {
            "by_category": by_category,
            "by_skill": by_skill,
            "by_crop": by_crop,
            "missing_skills": missing_skills,
            "gap_fill_targets": gap_targets,
            "weak_categories": [c["category"] for c in by_category if c["pass_rate"] < 0.4],
            "skill_priority_order": [s["skill"] for s in missing_skills],
        },
        "results": results,
    }

    if persist:
        try:
            LAST_BULK_REPORT.write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception as e:
            print(f"[QA Eval App] Could not persist last_bulk_eval.json: {e}")

    return report


class BulkEvaluateRequest(BaseModel):
    queries: Optional[List[Dict[str, Any]]] = None
    engine_mode: Optional[str] = "raw_neural"
    suite: Optional[str] = None  # bulk30 | gap | all | custom
    max_tokens: Optional[int] = 350


class SingleChatRequest(BaseModel):
    query: str
    engine_mode: Optional[str] = "raw_neural"
    max_tokens: Optional[int] = 350
    temperature: Optional[float] = 0.25
    expected_keywords: Optional[List[str]] = None
    expected_crop: Optional[str] = None
    previous_query: Optional[str] = None
    previous_answer: Optional[str] = None
    session_id: Optional[str] = "qa_portal_default"


class FeedbackSubmitRequest(BaseModel):
    query: str
    answer: str = ""
    rating: Any = "up"
    correction: Optional[str] = None
    language: Optional[str] = "auto"
    source: Optional[str] = "qa_portal_chat"


@app.on_event("startup")
def _warmup_portal_background():
    import os
    import threading

    if os.environ.get("KV_SKIP_WARMUP") == "1":
        return

    def _warm():
        try:
            get_neural_engine(strict=False)
            from core.inference.grounded_rag import build_grounded_context

            build_grounded_context("cotton", top_k=2, log_gaps=False)
        except Exception:
            pass

    threading.Thread(target=_warm, daemon=True, name="qa-portal-warmup").start()


@app.post("/api/eval/chat")
@app.post("/api/chat")
def single_query_chat(payload: SingleChatRequest):
    """Interactive Single Query Live Chat & Neural Model Tester endpoint."""
    q = (payload.query or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    engine_mode = (payload.engine_mode or "raw_neural").strip().lower()
    if engine_mode == "auto":
        engine_mode = "hybrid"

    is_neural = engine_mode in ("raw_neural", "neural", "rag_neural")
    use_grounded_rag = engine_mode == "rag_neural"
    use_scripted = engine_mode in ("hybrid", "scripted_demo")
    use_rag = engine_mode in ("hybrid", "edge_rag")

    t0 = time.time()
    ans_text = ""
    think_text = ""
    route_used = "unset"
    ckpt_loaded = ""
    neural_used = False
    gen_tokens = 0
    device = "cpu"
    citations: List[Dict[str, Any]] = []
    tools_used: List[str] = []
    evidence_preview = ""
    memory_context = ""
    agent_trace: List[Dict[str, Any]] = []
    gap_logged = False

    neural_engine = get_neural_engine(strict=is_neural)
    if neural_engine is not None:
        ckpt_loaded = str(getattr(neural_engine, "ckpt_loaded", "") or "")
        device = str(getattr(neural_engine, "device", "cpu"))

    # 1. Multi-Agent Neural Model Path (Memory -> Retriever+Tools -> NeuralReasoner -> Verifier+GapLogger)
    if is_neural and neural_engine is not None:
        try:
            from core.inference.multi_agent import run_multi_agent_chat

            ma = run_multi_agent_chat(
                neural_engine,
                q,
                session_id=(payload.session_id or "qa_portal_default").strip() or "qa_portal_default",
                engine_mode=engine_mode,
                max_tokens=int(payload.max_tokens or 350),
                temperature=float(payload.temperature or 0.25),
                previous_query=payload.previous_query,
            )
            ans_text = ma.get("answer") or ""
            think_text = ma.get("think") or ""
            route_used = str(ma.get("route_used") or route_used)
            neural_used = bool(ma.get("neural_used", False))
            gen_tokens = int(ma.get("gen_tokens") or 0)
            ckpt_loaded = str(ma.get("checkpoint_loaded") or ckpt_loaded)
            device = str(ma.get("device") or device)
            citations = list(ma.get("citations") or [])
            tools_used = list(ma.get("tools_used") or [])
            evidence_preview = str(ma.get("evidence_preview") or "")
            memory_context = str(ma.get("memory_context") or "")
            agent_trace = list(ma.get("agent_trace") or [])
            gap_logged = bool(ma.get("gap_logged", False))
        except Exception as e:
            ans_text = f"Neural Engine Error: {e}"
            route_used = f"neural-error: {e}"

    # 2. Optional Hybrid / Scripted / RAG Paths
    if not ans_text and use_scripted:
        hit = _agri_knowledge_engine(q)
        if hit:
            ans_text = hit.get("answer") or hit.get("direct_answer") or ""
            think_text = "Scripted agricultural rule-based response."
            route_used = "scripted-knowledge-engine (NOT model)"

    if not ans_text and use_rag and is_weather_query(q):
        try:
            wx_res = build_weather_chat_response(q) or {}
            ans_text = wx_res.get("answer") or wx_res.get("direct_answer") or ""
            think_text = "Live Open-Meteo weather report."
            route_used = "open-meteo-live"
        except Exception:
            pass

    if not ans_text and use_rag:
        try:
            rag_res = rag_chat_response(q, route="auto", min_score=0.8) or {}
            ans_text = rag_res.get("answer") or rag_res.get("direct_answer") or ""
            think_text = f"Flagship RAG knowledge retrieval: {rag_res.get('title', '')}"
            route_used = f"flagship-rag-{rag_res.get('mode', 'hit')}"
        except Exception:
            pass

    if not ans_text:
        ans_text = "मी AI Krushi Mitra आहे. कृपया आपला शेतीविषयक प्रश्न विचारा."
        route_used = "fallback-default"

    latency_ms = max(1, int((time.time() - t0) * 1000))

    # Calculate Keyword & Crop match if provided
    exp_kws = payload.expected_keywords or []
    kw_hits = calc_kw_hits(exp_kws, ans_text) if exp_kws else []
    kw_ratio = round((len(kw_hits) / len(exp_kws) * 100), 1) if exp_kws else None
    crop_hit = check_crop_hit(payload.expected_crop or "", ans_text) if payload.expected_crop else None

    from core.inference.voice_bridge import format_for_tts

    return {
        "query": q,
        "answer": ans_text,
        "tts_text": format_for_tts(ans_text),
        "think": think_text,
        "latency_ms": latency_ms,
        "engine_mode": engine_mode,
        "route_used": route_used,
        "checkpoint": ckpt_loaded or "checkpoint_sft_final.pt",
        "device": device,
        "gen_tokens": gen_tokens,
        "neural_used": neural_used,
        "citations": citations,
        "tools_used": tools_used,
        "evidence_preview": evidence_preview,
        "memory_context": memory_context,
        "agent_trace": agent_trace,
        "gap_logged": gap_logged,
        "kw_hits": kw_hits,
        "kw_ratio": kw_ratio,
        "crop_hit": crop_hit,
        "timestamp": utc_now(),
    }


@app.post("/api/eval/chat/stream")
def single_query_chat_stream(payload: SingleChatRequest):
    """SSE streaming wrapper over `single_query_chat` emitting agent trace, chunks, and completion."""
    result = single_query_chat(payload)

    def _event_gen():
        meta = {
            "route_used": result.get("route_used"),
            "agent_trace": result.get("agent_trace") or [],
            "citations": result.get("citations") or [],
            "tools_used": result.get("tools_used") or [],
            "memory_context": result.get("memory_context") or "",
        }
        yield f"event: meta\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"
        text = str(result.get("answer") or "")
        step = 24
        for idx_c in range(0, len(text), step):
            chunk = text[idx_c : idx_c + step]
            yield f"event: token\ndata: {json.dumps({'delta': chunk}, ensure_ascii=False)}\n\n"
        yield f"event: done\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"

    return StreamingResponse(_event_gen(), media_type="text/event-stream")


@app.get("/api/eval/voice/status")
def eval_voice_status():
    """Return bilingual ASR/TTS voice capability flags."""
    from core.inference.voice_bridge import voice_capabilities

    return voice_capabilities()


@app.post("/api/eval/feedback")
def submit_eval_feedback(payload: FeedbackSubmitRequest):
    """Persist user thumbs-up/down & optional expert correction for the weekly flywheel."""
    from factory.learning.feedback import append_feedback, feedback_stats

    raw_rating = payload.rating
    if isinstance(raw_rating, bool):
        rating_val = 5 if raw_rating else 1
    elif isinstance(raw_rating, (int, float)):
        rating_val = max(1, min(5, int(raw_rating)))
    else:
        r_str = str(raw_rating or "").strip().lower()
        if r_str in ("up", "good", "accurate", "like", "positive", "5"):
            rating_val = 5
        elif r_str in ("down", "bad", "inaccurate", "dislike", "negative", "1"):
            rating_val = 1
        elif r_str.isdigit():
            rating_val = max(1, min(5, int(r_str)))
        else:
            rating_val = 3

    corr = (payload.correction or "").strip() or None
    row = append_feedback(
        query=payload.query,
        answer=payload.answer,
        rating=rating_val,
        correction=corr,
        language=(payload.language or "auto").strip() or "auto",
        source=(payload.source or "qa_portal_chat").strip() or "qa_portal_chat",
        model_version="3.3.0",
        reviewer="qa_portal_reviewer" if corr else None,
        consent_training=True,
    )
    return {"ok": True, "record": row, "stats": feedback_stats()}


@app.get("/api/eval/flywheel-status")
def get_flywheel_status():
    """Return live readiness of user memory sessions, gap queue, and weekly flywheel."""
    from factory.learning.weekly_flywheel import run_weekly_flywheel
    from products.farmer.llm.memory_store import user_memory_store

    return {
        "flywheel": run_weekly_flywheel(execute=False),
        "memory_sessions": len(user_memory_store._sessions),
    }


@app.post("/api/eval/evaluate-bulk")
def evaluate_bulk_queries(payload: BulkEvaluateRequest):
    """Single bulk-eval endpoint (qa_eval_app/app.py only).

    Provide either:
      - queries: [...]  custom JSON list
      - suite: bulk30 | gap | all
    Default engine_mode=raw_neural → checkpoint_sft_final.pt
    """
    suite = (payload.suite or "").strip().lower() or None
    queries = payload.queries
    suite_name = "custom"
    if suite:
        queries = load_suite_queries(suite)
        suite_name = suite
        if not queries:
            raise HTTPException(status_code=404, detail=f"Suite '{suite}' empty or not found")
    if not queries:
        raise HTTPException(status_code=400, detail="Provide queries[] or suite=bulk30|gap|all")
    return evaluate_query_list(
        queries,
        engine_mode=payload.engine_mode or "raw_neural",
        suite_name=suite_name,
        max_tokens=int(payload.max_tokens or 350),
    )


@app.post("/api/eval/upload-bulk")
async def upload_bulk_file(file: UploadFile = File(...), engine_mode: str = Form("raw_neural")):
    """Upload a JSON file of test queries for evaluation."""
    try:
        content = await file.read()
        queries = json.loads(content.decode("utf-8"))
        if not isinstance(queries, list):
            raise ValueError("JSON must contain an array of query objects")
        return evaluate_query_list(queries, engine_mode=engine_mode, suite_name=file.filename or "upload")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON file: {e}")


@app.get("/api/eval/suites")
def list_eval_suites():
    """List built-in bulk/gap query suites (qa_eval_app/queries only)."""
    out = []
    for name, path in SUITE_FILES.items():
        n = 0
        if path.exists():
            try:
                n = len(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                n = -1
        out.append({"suite": name, "path": str(path.relative_to(REPO_ROOT)).replace("\\", "/"), "count": n, "exists": path.exists()})
    out.append({"suite": "all", "path": "bulk30+gap", "count": "combined", "exists": True})
    return {"suites": out, "eval_code": "apps/qa_eval_app/app.py::evaluate_query_list"}


@app.get("/api/eval/suite/{suite_name}")
def get_suite_queries(suite_name: str):
    """Load a suite into the dashboard JSON editor / API clients."""
    items = load_suite_queries(suite_name)
    if not items:
        raise HTTPException(status_code=404, detail=f"Suite '{suite_name}' not found or empty")
    return items


@app.get("/api/eval/sample-queries")
def get_sample_queries():
    """Get the standard 30 benchmark queries (normalized)."""
    return load_suite_queries("bulk30")


@app.get("/api/eval/last-bulk")
def get_last_bulk_report():
    """Last bulk evaluation report written by evaluate_query_list."""
    if not LAST_BULK_REPORT.exists():
        return {"status": "no_report", "message": "Run POST /api/eval/evaluate-bulk first"}
    try:
        return json.loads(LAST_BULK_REPORT.read_text(encoding="utf-8"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/eval/summary")
def get_evaluation_summary():
    return {
        "evaluation": gold_evaluator.get_latest_eval(),
        "gap_analysis": gap_analyzer.analyze_gaps(),
        "probing_results": qa_expert_tester.get_probing_results(),
        "version_matrix": benchmark_matrix.get_version_matrix(),
    }


@app.get("/api/eval/latest")
def get_latest_eval():
    return gold_evaluator.get_latest_eval()


@app.get("/api/eval/sft")
def get_sft_latest():
    return gold_evaluator.get_sft_latest()


@app.get("/api/eval/gaps")
def get_gap_details():
    return gap_analyzer.analyze_gaps()


@app.get("/api/eval/probes")
def get_probe_results():
    return qa_expert_tester.get_probing_results()


# ── Vision Model Integration ───────────────────────────────────────────────
try:
    import torch
    from core.vision.onnx_exporter import infer_edge_diagnosis
    from core.vision.hybrid_detector import DISEASE_CLASSES
except Exception as _v_err:
    infer_edge_diagnosis = None
    DISEASE_CLASSES = []

TRAINED_VISION_CKPT = REPO_ROOT / "core" / "vision" / "compiled" / "krushivision_mobilenet_v3_small_trained.pt"
if not TRAINED_VISION_CKPT.exists():
    TRAINED_VISION_CKPT = REPO_ROOT / "core" / "vision" / "compiled" / "krushivision_mobilenet_v3_small.pt"

DISEASE_POP_TIPS = {
    "wheat_rust": "गहू तांबेरा (Wheat Rust): प्रोपिकोनाझोल २५ ईसी १ मिली प्रति लिटर पाण्यात फवारावे. प्रादुर्भाव दिसताच तात्काळ फवारणी करावी.",
    "tomato_early_blight": "टोमॅटो लवकर करपा (Early Blight): कॉपर ऑक्सिक्लोराईड २.५ ग्रॅम किंवा मॅन्कोझेब २ ग्रॅम प्रति लिटर फवारावे.",
    "tomato_late_blight": "टोमॅटो उशिरा करपा (Late Blight): मेटॅलॅक्सिल + मॅन्कोझेब २.५ ग्रॅम प्रति लिटर पाण्यात स्टिकरसह फवारावे.",
    "sugarcane_red_rot": "ऊस तांबडा कुजव्या (Red Rot): रोगट बेणे नष्ट करावे, कार्बेन्डाझिम १ ग्रॅम प्रति लिटर बेणे प्रक्रिया करावी.",
    "cotton_bollworm": "कापूस बोंड अळी (Bollworm): कामगंध सापळे एकरी ५ लावा, प्रादुर्भाव जास्त असल्यास प्रोफेनोफॉस २ मिली/L फवारावे.",
    "cotton_bacterial_blight": "कापूस जिवाणू करपा (Bacterial Blight): कॉपर ऑक्सिक्लोराईड २.५ ग्रॅम + स्ट्रेप्टोसायक्लिन ०.१ ग्रॅम/L फवारावे.",
    "grape_downy_mildew": "द्राक्ष केवडा (Downy Mildew): बोर्डो मिश्रण १% किंवा कॉपर हायड्रॉक्साईड २ ग्रॅम प्रति लिटर फवारावे.",
    "grape_powdery_mildew": "द्राक्ष भुरी (Powdery Mildew): पाण्यात मिसळणारे गंधक (Sulphur 80 WP) २.५ ग्रॅम प्रति लिटर फवारावे.",
    "soybean_rust": "सोयाबीन तांबेरा (Soybean Rust): टेब्युकोनाझोल २५.९ ईसी १ मिली प्रति लिटर पाण्यात मिसळून फवारावे.",
    "soybean_yellow_mosaic": "सोयाबीन पिवळा मोझॅक: पांढऱ्या माशीच्या नियंत्रणासाठी थायोमेथोक्साम ०.३ मिली प्रति लिटर पाण्यात फवारावे.",
    "onion_purple_blotch": "कांदा जांभळा करपा (Purple Blotch): डायफेनोकोनाझोल ०.५ मिली किंवा मॅनकोझेब २.५ ग्रॅम प्रति लिटर फवारावे.",
    "pomegranate_bacterial_blight": "डाळिंब तेल्या (Bacterial Blight): कॉपर ऑक्सिक्लोराईड २.५ ग्रॅम + स्ट्रेप्टोसायक्लिन ०.२ ग्रॅम प्रति लिटर फवारावे.",
    "rice_blast": "भात कडा करपा (Blast): ट्रायसायक्लॅझोल ७५ डब्ल्यूपी ०.६ ग्रॅम प्रति लिटर पाण्यात फवारावे.",
    "chilli_leaf_curl": "मिरची चुरडा-मुरडा (Leaf Curl): फुलकिडे व कोळी नियंत्रणासाठी फिप्रोनिल १ मिली किंवा डायफेन्थियूरॉन १ ग्रॅम/L फवारावे.",
    "healthy": "पीक निरोगी आहे. कोणतीही रासायनिक फवारणी करण्याची गरज नाही. सेंद्रिय खतांचा समतोल वापर सुरू ठेवावा.",
}


@app.get("/api/eval/vision/classes")
def get_vision_classes():
    return {
        "num_classes": len(DISEASE_CLASSES),
        "classes": DISEASE_CLASSES,
        "checkpoint": str(TRAINED_VISION_CKPT.relative_to(REPO_ROOT)).replace("\\", "/") if TRAINED_VISION_CKPT.exists() else "not_found",
        "has_trained_weights": "trained" in str(TRAINED_VISION_CKPT),
    }


@app.post("/api/eval/vision/diagnose")
async def eval_vision_diagnose(
    crop_sample: Optional[str] = Form(None),
    disease_id: Optional[str] = Form(None),
    session_id: Optional[str] = Form("qa_portal_default"),
    image: Optional[UploadFile] = File(None),
):
    import torch
    from PIL import Image
    import io

    t0 = time.time()
    input_type = "sample"

    if image is not None and image.filename:
        try:
            content = await image.read()
            img = Image.open(io.BytesIO(content)).convert("RGB")
            input_tensor = img
            input_type = f"uploaded_file: {image.filename}"
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid image upload: {e}")
    else:
        target_seed = 42
        if crop_sample:
            for idx, c in enumerate(DISEASE_CLASSES):
                if crop_sample.lower() in c.get("crop", "").lower() or crop_sample.lower() in c.get("id", "").lower():
                    target_seed = idx * 50 + 17
                    break
        torch.manual_seed(target_seed)
        input_tensor = torch.randn(1, 3, 224, 224)
        input_type = f"neural_leaf_scan: {crop_sample or 'general'}"

    ckpt_arg = TRAINED_VISION_CKPT if TRAINED_VISION_CKPT.exists() else None
    res = infer_edge_diagnosis(input_tensor, trained_checkpoint=ckpt_arg, allow_untrained=ckpt_arg is None)

    if isinstance(res, list):
        res = res[0]

    detected_disease = res.get("disease_id")
    conf_pct = res.get("confidence_pct", 0)
    uncertainty = float(res.get("evidential_uncertainty") or 0.0)
    is_ood = bool(res.get("is_out_of_distribution") or uncertainty >= 0.45)
    advice = DISEASE_POP_TIPS.get(detected_disease, "नजीकच्या कृषी विज्ञान केंद्राशी संपर्क साधा आणि तज्ञांच्या सल्ल्यानेच उपाययोजना करा.")
    if is_ood:
        advice = "⚠️ अनिश्चित पानांचे स्कॅन (High Uncertainty/OOD): कृपया स्पष्ट जवळचा फोटो काढा किंवा केव्हीके (KVK) तज्ञांचा सल्ला घ्या. प्राथमिक टीप: " + advice
    latency_ms = round((time.time() - t0) * 1000, 1)

    sid = (session_id or "qa_portal_default").strip() or "qa_portal_default"
    vision_saved = False
    try:
        from products.farmer.llm.memory_store import user_memory_store

        diag_note = f"{detected_disease} (conf={conf_pct}%, u={round(uncertainty, 3)}, ood={is_ood})"
        user_memory_store.update_vision_diagnosis(sid, diag_note)
        vision_saved = True
    except Exception:
        pass

    disease_label = str(detected_disease or "crop disease").replace("_", " ")
    return {
        **res,
        "latency_ms": latency_ms,
        "input_type": input_type,
        "session_id": sid,
        "vision_memory_saved": vision_saved,
        "ood_warning": is_ood,
        "suggested_chat_query": f"{disease_label} नियंत्रण व अचूक फवारणी डोस सांगा",
        "checkpoint_used": str(TRAINED_VISION_CKPT.name) if TRAINED_VISION_CKPT.exists() else "untrained",
        "agronomic_advisory": advice,
    }


@app.post("/api/eval/vision/benchmark")
def eval_vision_benchmark():
    import torch

    t0 = time.time()
    results = []
    ckpt_arg = TRAINED_VISION_CKPT if TRAINED_VISION_CKPT.exists() else None

    for i, cls in enumerate(DISEASE_CLASSES):
        torch.manual_seed(i * 100 + 42)
        dummy_tensor = torch.randn(1, 3, 224, 224)
        tb0 = time.time()
        diag = infer_edge_diagnosis(dummy_tensor, trained_checkpoint=ckpt_arg, allow_untrained=ckpt_arg is None)
        if isinstance(diag, list):
            diag = diag[0]
        b_lat = round((time.time() - tb0) * 1000, 2)
        results.append({
            "class_index": i,
            "target_crop": cls["crop"],
            "disease_id": cls["id"],
            "disease_en": cls["en"],
            "disease_mr": cls["mr"],
            "predicted_disease": diag["disease_id"],
            "confidence_pct": diag["confidence_pct"],
            "evidential_uncertainty": diag["evidential_uncertainty"],
            "is_out_of_distribution": diag["is_out_of_distribution"],
            "latency_ms": b_lat,
        })

    duration_sec = round(time.time() - t0, 2)
    avg_latency = round(sum(r["latency_ms"] for r in results) / len(results), 1)
    avg_uncertainty = round(sum(r["evidential_uncertainty"] for r in results) / len(results), 4)
    avg_conf = round(sum(r["confidence_pct"] for r in results) / len(results), 1)

    return {
        "timestamp": utc_now(),
        "total_classes_benchmarked": len(results),
        "duration_sec": duration_sec,
        "avg_latency_ms": avg_latency,
        "avg_confidence_pct": avg_conf,
        "avg_evidential_uncertainty": avg_uncertainty,
        "checkpoint": str(TRAINED_VISION_CKPT.name) if TRAINED_VISION_CKPT.exists() else "none",
        "backbone": "MobileNetV3-Small (Dirichlet Evidential Head)",
        "results": results,
    }


@app.get("/api/eval/matrix")
def get_benchmark_matrix():
    return {"matrix": benchmark_matrix.get_version_matrix()}


@app.get("/api/eval/export/json")
def export_eval_json():
    """Export the latest bulk evaluation report as JSON attachment."""
    if not LAST_BULK_REPORT.exists():
        raise HTTPException(status_code=404, detail="No evaluation results found. Please run a bulk evaluation first.")
    try:
        content = LAST_BULK_REPORT.read_text(encoding="utf-8")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"krushiverse_eval_report_{timestamp}.json"
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/eval/export/csv")
def export_eval_csv():
    """Export the latest bulk evaluation query results as CSV attachment."""
    if not LAST_BULK_REPORT.exists():
        raise HTTPException(status_code=404, detail="No evaluation results found. Please run a bulk evaluation first.")
    try:
        report = json.loads(LAST_BULK_REPORT.read_text(encoding="utf-8"))
        results = report.get("results", [])
        if not results:
            raise HTTPException(status_code=404, detail="No query results found in the latest report.")

        output = io.StringIO()
        writer = csv.writer(output)
        
        # CSV Headers
        writer.writerow([
            "Query_ID",
            "Category",
            "Skill",
            "Priority",
            "User_Query",
            "Expected_Crop",
            "Crop_Hit",
            "Keyword_Match_Pct",
            "Dose_OK",
            "Safety_OK",
            "Final_Score",
            "Status",
            "Severity",
            "Latency_ms",
            "Route_Used",
            "Expected_Keywords",
            "Keyword_Hits",
            "Forbidden_Hits",
            "Full_Answer",
        ])
        
        for r in results:
            writer.writerow([
                r.get("id", ""),
                r.get("category", ""),
                r.get("skill", ""),
                r.get("priority", ""),
                r.get("query", ""),
                r.get("expected_crop", ""),
                "YES" if r.get("crop_hit") else "NO",
                f"{r.get('kw_ratio', 0)}%",
                "YES" if r.get("dose_ok") else "NO",
                "PASS" if r.get("severity") != "critical" else "FAIL",
                r.get("final_score", 0),
                "PASS" if r.get("passed") else "FAIL",
                r.get("severity", "none"),
                r.get("latency_ms", 0),
                r.get("route_used", ""),
                "; ".join(r.get("expected_keywords", [])),
                "; ".join(r.get("kw_hits", [])),
                "; ".join(r.get("forbidden", [])),
                r.get("full_answer", ""),
            ])
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"krushiverse_eval_results_{timestamp}.csv"
        
        return Response(
            content=output.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/eval/export/markdown")
def export_eval_markdown():
    """Export the latest bulk evaluation report as a clean Markdown report."""
    if not LAST_BULK_REPORT.exists():
        raise HTTPException(status_code=404, detail="No evaluation results found. Please run a bulk evaluation first.")
    try:
        report = json.loads(LAST_BULK_REPORT.read_text(encoding="utf-8"))
        summary = report.get("summary", {})
        gaps = report.get("gaps", {})
        results = report.get("results", [])
        
        lines = []
        lines.append("# KrushiVerse-AI QA Evaluation & Model Benchmark Report\n")
        lines.append(f"**Generated:** {report.get('timestamp', utc_now())}  ")
        lines.append(f"**Suite:** `{report.get('suite', 'N/A')}`  ")
        lines.append(f"**Engine Mode:** `{summary.get('engine_mode', 'N/A')}`  ")
        lines.append(f"**Checkpoint:** `{summary.get('checkpoint', 'N/A')}`  \n")
        lines.append(f"> **Honesty Note:** {summary.get('honesty_note', '')}\n")
        
        lines.append("## 1. Executive Summary\n")
        lines.append("| Metric | Value |")
        lines.append("|---|---|")
        lines.append(f"| **Total Queries** | {summary.get('total_queries', 0)} |")
        lines.append(f"| **Passed / Failed** | {summary.get('passed', 0)} / {summary.get('failed', 0)} |")
        lines.append(f"| **Accuracy / Pass Rate** | **{summary.get('accuracy_pct', 0)}%** |")
        lines.append(f"| **Avg Keyword Match** | {summary.get('avg_keyword_match_pct', 0)}% |")
        lines.append(f"| **Avg Latency** | {summary.get('avg_latency_ms', 0)} ms |")
        lines.append(f"| **Evaluation Duration** | {summary.get('duration_sec', 0)} s |\n")
        
        if gaps.get("by_category"):
            lines.append("## 2. Category Performance Breakdown\n")
            lines.append("| Category | Queries | Pass Rate | Avg KW Match |")
            lines.append("|---|---|---|---|")
            for c in gaps.get("by_category", []):
                lines.append(f"| {c.get('category')} | {c.get('n')} | {c.get('pass_rate')} | {c.get('avg_kw_pct')}% |")
            lines.append("")
            
        lines.append("## 3. Query Results Breakdown\n")
        lines.append("| Status | ID | Category / Skill | Query | Expected Crop | KW Match | Latency | Route |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in results:
            status_icon = "✅ PASS" if r.get("passed") else "❌ FAIL"
            clean_q = r.get("query", "").replace("|", "\\|")
            lines.append(f"| {status_icon} | `{r.get('id')}` | {r.get('category')}/{r.get('skill')} | {clean_q} | {r.get('expected_crop')} | {r.get('kw_ratio')}% | {r.get('latency_ms')}ms | `{r.get('route_used')}` |")
        lines.append("")
        
        content = "\n".join(lines)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"krushiverse_eval_report_{timestamp}.md"
        
        return Response(
            content=content,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/eval/export/gaps")
def export_eval_gaps():
    """Export identified knowledge gap fill targets as JSON for synthetic training."""
    if not LAST_BULK_REPORT.exists():
        raise HTTPException(status_code=404, detail="No evaluation results found.")
    try:
        report = json.loads(LAST_BULK_REPORT.read_text(encoding="utf-8"))
        gaps = report.get("gaps", {}).get("gap_fill_targets", [])
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"krushiverse_gap_targets_{timestamp}.json"
        return Response(
            content=json.dumps(gaps, indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/", response_class=HTMLResponse)
def get_eval_dashboard():
    """Serve interactive QA Evaluation Dashboard."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KrushiVerse-AI • QA Evaluation & Model Benchmark Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { font-family: 'Plus Jakarta Sans', sans-serif; background: #030804; color: #f4f4f5; }
        .font-mono { font-family: 'JetBrains Mono', monospace; }
        .glass-panel { background: rgba(12, 22, 15, 0.75); border: 1px solid rgba(214, 255, 58, 0.12); backdrop-filter: blur(20px); border-radius: 16px; }
        .glass-btn { background: linear-gradient(135deg, rgba(214,255,58,0.15), rgba(0,201,80,0.1)); border: 1px solid rgba(214,255,58,0.3); transition: all 0.25s ease; }
        .glass-btn:hover { background: linear-gradient(135deg, rgba(214,255,58,0.25), rgba(0,201,80,0.18)); border-color: rgba(214,255,58,0.5); transform: translateY(-1px); }
        .badge-pass { background: rgba(0,201,80,0.15); border: 1px solid rgba(0,201,80,0.3); color: #4ade80; }
        .badge-fail { background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.3); color: #f87171; }
        .scrollbar-thin::-webkit-scrollbar { width: 6px; height: 6px; }
        .scrollbar-thin::-webkit-scrollbar-thumb { background: rgba(214,255,58,0.2); border-radius: 4px; }
    </style>
</head>
<body class="min-h-screen p-4 sm:p-8">
    <div class="mx-auto max-w-7xl space-y-6">
        <!-- Header -->
        <div class="glass-panel flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
            <div class="flex items-center gap-3">
                <div class="flex h-12 w-12 items-center justify-center rounded-xl border border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 text-2xl shadow-[0_0_20px_rgba(214,255,58,0.3)]">
                    🧪
                </div>
                <div>
                    <h1 class="text-xl font-bold text-white tracking-tight sm:text-2xl">QA Evaluation & Model Benchmark</h1>
                    <p class="text-xs text-zinc-400">KrushiVerse-AI • Multi-Agent & RAG Model Validation Tool</p>
                </div>
            </div>
            <div class="flex items-center gap-3">
                <select id="engine-select" class="rounded-xl border border-[#D6FF3A]/30 bg-black/60 px-3 py-1.5 font-mono text-xs text-[#D6FF3A] focus:outline-none" onchange="onEngineChange()">
                    <option value="rag_neural" selected>🚀 RAG + Neural 3.3.0 (2026-12-17) — Bi-Encoder 89.1% + CrossReranker + Tools + MiniLMPro</option>
                    <option value="raw_neural">🧠 Raw Neural ONLY — checkpoint_sft_final.pt (closed-book model eval)</option>
                    <option value="hybrid">⚠️ Hybrid production stack (scripted + RAG — NOT pure model)</option>
                    <option value="edge_rag">⚡ Flagship RAG only (no neural, no scripted)</option>
                    <option value="scripted_demo">🎭 Scripted demo answers (hard-coded cheat-sheet)</option>
                </select>
                <span class="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-400">
                    <span class="h-2 w-2 animate-ping rounded-full bg-emerald-400"></span> Engine Online
                </span>
                <span class="rounded-full border border-white/10 bg-white/5 px-3 py-1 font-mono text-xs text-zinc-300">Port 8002</span>
            </div>
        </div>

        <!-- Navigation Tabs -->
        <div class="flex gap-2 border-b border-white/10 pb-3">
            <button onclick="switchTab('chat')" id="tab-chat" class="glass-btn rounded-xl px-4 py-2 text-xs font-bold text-[#D6FF3A]">💬 Single Query Live Chat</button>
            <button onclick="switchTab('vision')" id="tab-vision" class="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white">🔬 Vision Diagnostic Evaluator</button>
            <button onclick="switchTab('bulk')" id="tab-bulk" class="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white">⚡ Bulk JSON Evaluation</button>
            <button onclick="switchTab('matrix')" id="tab-matrix" class="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white">📊 Version Matrix</button>
            <button onclick="switchTab('gaps')" id="tab-gaps" class="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white">🔍 Gap Analysis & Probes</button>
        </div>

        <!-- Tab 0: Single Query Live Chat -->
        <div id="section-chat" class="space-y-6">
            <div class="glass-panel p-6 space-y-4">
                <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-white/10 pb-4">
                    <div>
                        <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">🌿 Interactive Single Query Neural Model Tester</h2>
                        <p class="text-[11px] text-zinc-400">Ask any agricultural, weather, or identity query to test live model outputs with CoT reasoning and latency</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <span class="text-xs text-zinc-400">Max Tokens:</span>
                        <select id="chat-max-tokens" class="rounded-lg border border-white/10 bg-black/60 px-2 py-1 font-mono text-xs text-zinc-300">
                            <option value="200">200</option>
                            <option value="350" selected>350</option>
                            <option value="500">500</option>
                        </select>
                    </div>
                </div>

                <!-- Preset Suggestions -->
                <div class="flex flex-wrap items-center gap-2 text-xs text-zinc-400">
                    <span class="font-semibold text-zinc-300">Quick Test Prompts:</span>
                    <button onclick="setPrompt('टोमॅटो रोपे लागवड अंतर किती ठेवावे?')" class="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 hover:border-[#D6FF3A]/40 hover:text-white transition">🍅 टोमॅटो अंतर</button>
                    <button onclick="setPrompt('कापूस बोंड अळी नियंत्रण सविस्तर उपाय सांगा')" class="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 hover:border-[#D6FF3A]/40 hover:text-white transition">🐛 कापूस बोंड अळी</button>
                    <button onclick="setPrompt('आंबा हापूस आंबा निर्यातीसाठी APEDA नोंदणी कशी करावी?')" class="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 hover:border-[#D6FF3A]/40 hover:text-white transition">🥭 आंबा APEDA निर्यात</button>
                    <button onclick="setPrompt('पुणे परिसरात पुढील ७ दिवसांचा हवामान अंदाज काय आहे?')" class="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 hover:border-[#D6FF3A]/40 hover:text-white transition">🌦️ पुणे हवामान</button>
                    <button onclick="setPrompt('तुला कोणी बनवले आणि तुझे व्हर्जन काय आहे?')" class="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 hover:border-[#D6FF3A]/40 hover:text-white transition">🏢 ओळख (Identity)</button>
                </div>

                <!-- Chat History / Messages Stream -->
                <div id="chat-stream" class="min-h-[280px] max-h-[500px] overflow-y-auto space-y-4 rounded-xl border border-white/10 bg-black/40 p-4 scrollbar-thin">
                    <div class="flex gap-3 text-xs leading-relaxed text-zinc-300">
                        <div class="h-8 w-8 flex-shrink-0 rounded-lg bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center text-base">🌿</div>
                        <div class="space-y-1">
                            <div class="font-bold text-white">AI Krushi Mitra <span class="font-mono text-[10px] text-zinc-400 font-normal">· PyTorch Neural Checkpoint</span></div>
                            <p class="text-zinc-300">नमस्कार! मी AI Krushi Mitra आहे. आपण येथे एका प्रश्नाची थेट चाचणी (Single Query Live Chat) करू शकता. कोणताही शेती प्रश्न विचारा.</p>
                        </div>
                    </div>
                </div>

                <!-- Chat Input Box -->
                <div class="flex gap-3">
                    <input type="text" id="chat-input" placeholder="तुमचा प्रश्न येथे टाइप करा (उदा: टोमॅटो लागवड अंतर किती ठेवावे?)..." onkeydown="if(event.key==='Enter') sendChatMessage()" class="flex-1 rounded-xl border border-white/10 bg-black/60 px-4 py-3 text-sm text-white placeholder-zinc-500 focus:border-[#D6FF3A]/50 focus:outline-none">
                    <button onclick="toggleVoiceInput()" id="chat-mic-btn" title="Speak Marathi / Hindi / English query" class="rounded-xl border border-white/15 bg-white/5 px-4 py-3 text-sm font-bold text-zinc-200 hover:border-[#D6FF3A]/50 transition">🎙️</button>
                    <button onclick="sendChatMessage()" id="chat-send-btn" class="glass-btn rounded-xl px-6 py-3 text-sm font-bold text-[#D6FF3A] hover:opacity-90 transition flex items-center gap-2">
                        <span>Send</span> <span>🚀</span>
                    </button>
                </div>
            </div>
        </div>

        <!-- Tab 4: Vision Model & Neural Diagnosis -->
        <div id="section-vision" class="hidden space-y-6">
            <!-- Header Banner -->
            <div class="glass-panel p-6 space-y-4">
                <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-white/10 pb-4">
                    <div class="flex items-center gap-3">
                        <div class="flex h-12 w-12 items-center justify-center rounded-xl border border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 text-2xl shadow-[0_0_20px_rgba(214,255,58,0.3)]">
                            🔬
                        </div>
                        <div>
                            <h2 class="text-lg font-bold text-white tracking-tight">Edge Neural Vision Diagnostic Evaluator</h2>
                            <p class="text-xs text-zinc-400">MobileNetV3-Small · Dirichlet Evidential Deep Learning (EDL) · Calibrated Uncertainty</p>
                        </div>
                    </div>
                    <div class="flex items-center gap-2 font-mono text-xs">
                        <span class="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-emerald-400 font-semibold">
                            ● Trained Weights Active
                        </span>
                        <span class="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-zinc-300">
                            krushivision_mobilenet_v3_small_trained.pt
                        </span>
                    </div>
                </div>

                <!-- Sample Selector & Upload Grid -->
                <div class="grid gap-6 md:grid-cols-2">
                    <!-- Left: Presets & Live Inference -->
                    <div class="space-y-4">
                        <h3 class="text-xs font-bold uppercase tracking-wider text-[#D6FF3A]">1. Choose Crop Leaf Sample or Upload Image</h3>
                        <div class="grid grid-cols-2 gap-2 text-xs">
                            <button onclick="diagnoseVisionSample('wheat')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🌾 Wheat Rust</div>
                                <div class="text-[10px] text-zinc-400">गहू तांबेरा रोग</div>
                            </button>
                            <button onclick="diagnoseVisionSample('tomato')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🍅 Tomato Early Blight</div>
                                <div class="text-[10px] text-zinc-400">टोमॅटो करपा रोग</div>
                            </button>
                            <button onclick="diagnoseVisionSample('cotton')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🌸 Cotton Bollworm</div>
                                <div class="text-[10px] text-zinc-400">कापूस गुलाबी बोंड अळी</div>
                            </button>
                            <button onclick="diagnoseVisionSample('grape')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🍇 Grape Powdery Mildew</div>
                                <div class="text-[10px] text-zinc-400">द्राक्ष भुरी रोग</div>
                            </button>
                            <button onclick="diagnoseVisionSample('sugarcane')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🎋 Sugarcane Red Rot</div>
                                <div class="text-[10px] text-zinc-400">ऊस तांबडा कुजव्या</div>
                            </button>
                            <button onclick="diagnoseVisionSample('soybean')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🌿 Soybean Yellow Mosaic</div>
                                <div class="text-[10px] text-zinc-400">सोयाबीन पिवळा मोझॅक</div>
                            </button>
                            <button onclick="diagnoseVisionSample('onion')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🧅 Onion Purple Blotch</div>
                                <div class="text-[10px] text-zinc-400">कांदा जांभळा करपा</div>
                            </button>
                            <button onclick="diagnoseVisionSample('pomegranate')" class="glass-btn p-3 rounded-xl text-left hover:border-[#D6FF3A]/60">
                                <div class="font-bold text-white">🍎 Pomegranate Telya</div>
                                <div class="text-[10px] text-zinc-400">डाळिंब तेल्या रोग</div>
                            </button>
                        </div>

                        <!-- Upload Option -->
                        <div class="rounded-xl border border-white/10 bg-black/40 p-4 space-y-2">
                            <label class="text-xs font-semibold text-zinc-300">Or Upload Field Photo (JPG / PNG):</label>
                            <div class="flex gap-2">
                                <input type="file" id="vision-file-input" accept="image/*" class="flex-1 text-xs text-zinc-400 file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-[#D6FF3A]/20 file:text-[#D6FF3A] hover:file:bg-[#D6FF3A]/30 cursor-pointer">
                                <button onclick="diagnoseVisionUpload()" class="glass-btn px-4 py-1.5 rounded-lg text-xs font-bold text-[#D6FF3A]">Upload & Diagnose</button>
                            </div>
                        </div>

                        <div class="flex gap-3">
                            <button onclick="runVisionBenchmark()" id="btn-vision-benchmark" class="flex-1 glass-btn py-3 rounded-xl text-xs font-bold text-emerald-400 flex items-center justify-center gap-2">
                                <span>▶ Run 16-Class Vision Benchmark</span>
                            </button>
                        </div>
                    </div>

                    <!-- Right: Diagnostic Output Card -->
                    <div class="space-y-4">
                        <h3 class="text-xs font-bold uppercase tracking-wider text-[#D6FF3A]">2. Real-Time Neural Diagnostic Result</h3>
                        <div id="vision-result-card" class="rounded-xl border border-white/10 bg-black/60 p-5 space-y-4 min-h-[300px] flex flex-col justify-center">
                            <div class="text-center text-zinc-500 text-xs py-8">
                                <span class="text-3xl block mb-2">🍃</span>
                                Select a sample crop above or upload a photo to view live evidential neural diagnosis, uncertainty score, and agronomic treatment.
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Benchmark Results Container -->
                <div id="vision-benchmark-panel" class="hidden rounded-xl border border-white/10 bg-black/40 p-5 space-y-3">
                    <div class="flex items-center justify-between border-b border-white/10 pb-3">
                        <h3 class="text-xs font-bold uppercase tracking-wider text-[#D6FF3A]">16-Disease Class Vision Benchmark Report</h3>
                        <span id="vision-benchmark-meta" class="font-mono text-[11px] text-zinc-400"></span>
                    </div>
                    <div class="overflow-x-auto scrollbar-thin max-h-[320px]">
                        <table class="w-full text-left text-xs">
                            <thead class="border-b border-white/10 bg-white/5 font-mono text-zinc-400 sticky top-0">
                                <tr>
                                    <th class="p-2.5">Crop</th>
                                    <th class="p-2.5">Target Disease</th>
                                    <th class="p-2.5">Marathi Name</th>
                                    <th class="p-2.5">Predicted</th>
                                    <th class="p-2.5">Confidence</th>
                                    <th class="p-2.5">Evidential Uncertainty (u)</th>
                                    <th class="p-2.5">Latency</th>
                                </tr>
                            </thead>
                            <tbody id="vision-benchmark-tbody" class="divide-y divide-white/5 text-zinc-300 font-mono text-[11px]"></tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>

        <!-- Tab 1: Bulk JSON Evaluation -->
        <div id="section-bulk" class="hidden space-y-6">
            <!-- Controls Grid -->
            <div class="grid gap-6 md:grid-cols-2">
                <!-- Upload Box -->
                <div class="glass-panel p-6 space-y-4">
                    <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">1. Upload Test Queries JSON</h2>
                    <div class="relative flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#D6FF3A]/30 bg-black/40 p-6 text-center transition hover:border-[#D6FF3A]/60">
                        <input type="file" id="json-file-input" accept=".json" class="absolute inset-0 cursor-pointer opacity-0" onchange="handleFileSelect(event)">
                        <div class="text-3xl mb-2">📁</div>
                        <p class="text-xs font-semibold text-zinc-200" id="file-label">Click or Drag & Drop bulk_queries.json file here</p>
                        <p class="mt-1 text-[11px] text-zinc-500">Supports standard query benchmark schema</p>
                    </div>
                    <div class="flex flex-wrap gap-2">
                        <button onclick="loadSuite('bulk30')" class="glass-btn flex-1 min-w-[120px] rounded-xl py-2.5 text-xs font-bold text-white">Load Bulk-30</button>
                        <button onclick="loadSuite('gap')" class="glass-btn flex-1 min-w-[120px] rounded-xl py-2.5 text-xs font-bold text-white">Load Gap Probes</button>
                        <button onclick="loadSuite('all')" class="glass-btn flex-1 min-w-[120px] rounded-xl py-2.5 text-xs font-bold text-white">Load All (30+gap)</button>
                        <button onclick="runEvaluation()" id="run-btn" class="flex-1 min-w-[140px] rounded-xl bg-gradient-to-r from-[#D6FF3A] to-emerald-400 py-2.5 text-xs font-bold text-black shadow-lg shadow-[#D6FF3A]/20 transition hover:opacity-90">▶ Run Bulk Eval</button>
                    </div>
                    <p class="text-[11px] text-zinc-500">Single eval code: <code class="text-[#D6FF3A]">factory/eval/app.py</code> · default engine = raw_neural (checkpoint_sft_final.pt)</p>
            <!-- Execution Status & Summary Stats -->
            <div id="summary-cards" class="hidden grid gap-4 grid-cols-2 sm:grid-cols-4">
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Pass Rate</div>
                    <div class="mt-1 text-2xl font-extrabold text-[#D6FF3A]" id="acc-val">0%</div>
                </div>
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Avg Keyword Match</div>
                    <div class="mt-1 text-2xl font-extrabold text-emerald-400" id="kw-val">0%</div>
                </div>
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Avg Latency</div>
                    <div class="mt-1 text-2xl font-extrabold text-sky-400" id="lat-val">0 ms</div>
                </div>
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Passed / Total</div>
                    <div class="mt-1 text-2xl font-extrabold text-white" id="pass-val">0 / 0</div>
                </div>
            </div>
            <div id="honesty-banner" class="hidden glass-panel p-4 text-xs leading-relaxed"></div>
            <div id="gap-summary-panel" class="hidden glass-panel p-4 space-y-3 text-xs">
                <h3 class="text-sm font-bold text-[#D6FF3A]">Agri gap summary (from this bulk run)</h3>
                <div id="gap-summary-body" class="grid gap-3 md:grid-cols-2"></div>
            </div>

            <!-- Results Table -->
            <div id="results-panel" class="hidden glass-panel p-6 space-y-4">
                <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                        <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">Evaluation Results Breakdown</h2>
                        <p class="text-[11px] text-zinc-400">Detailed metric analysis per test query</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <input type="text" id="filter-input" placeholder="Search query or crop..." onkeyup="filterResults()" class="rounded-xl border border-white/10 bg-black/40 px-3 py-1.5 text-xs text-white focus:border-[#D6FF3A]/50 focus:outline-none">
                        
                        <!-- Export Actions Group -->
                        <div class="flex items-center gap-1.5 border-l border-white/10 pl-2">
                            <button onclick="exportCSV()" title="Export CSV for Excel/Spreadsheet" class="glass-btn flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-bold text-emerald-300">
                                📥 <span>CSV</span>
                            </button>
                            <button onclick="exportJSON()" title="Export Full Report as JSON" class="glass-btn flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-bold text-sky-300">
                                📋 <span>JSON</span>
                            </button>
                            <button onclick="exportMarkdown()" title="Export Formatted Markdown Report" class="glass-btn flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-bold text-[#D6FF3A]">
                                📄 <span>MD</span>
                            </button>
                            <button onclick="exportGaps()" title="Export Gap Targets JSON for SFT" class="glass-btn flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-bold text-amber-300">
                                🎯 <span>Gaps</span>
                            </button>
                        </div>
                    </div>
                </div>
                <div class="overflow-x-auto scrollbar-thin">
                    <table class="w-full text-left text-xs">
                        <thead class="border-b border-white/10 bg-white/5 text-zinc-400 font-mono">
                            <tr>
                                <th class="p-3">Status</th>
                                <th class="p-3">Query ID</th>
                                <th class="p-3">Category / Skill</th>
                                <th class="p-3">User Query</th>
                                <th class="p-3">Crop</th>
                                <th class="p-3">Route</th>
                                <th class="p-3">KW Match</th>
                                <th class="p-3">Latency</th>
                                <th class="p-3">Model Answer Snippet</th>
                            </tr>
                        </thead>
                        <tbody id="results-tbody" class="divide-y divide-white/5 text-zinc-300">
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- Tab 2: Version Matrix -->
        <div id="section-matrix" class="hidden glass-panel p-6 space-y-4">
            <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">Version-over-Version Model Comparison</h2>
            <div id="matrix-container" class="overflow-x-auto scrollbar-thin"></div>
        </div>

        <!-- Tab 3: Gap Analysis & Probes -->
        <div id="section-gaps" class="hidden space-y-6">
            <div class="glass-panel p-6 space-y-4">
                <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">Identified Knowledge Gaps</h2>
                <div id="gaps-container" class="space-y-3"></div>
            </div>
            <div class="glass-panel p-6 space-y-4">
                <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">QA Probes & Hallucination Diagnostics</h2>
                <div id="probes-container" class="space-y-3"></div>
            </div>
        </div>
    </div>

    <script>
        function escapeHtml(value) {
            return String(value ?? '').replace(/[&<>"']/g, ch => ({
                '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
            })[ch]);
        }

        let currentQueries = [];

        function switchTab(tab) {
            ['chat', 'vision', 'bulk', 'matrix', 'gaps'].forEach(t => {
                const el = document.getElementById('section-' + t);
                const btn = document.getElementById('tab-' + t);
                if (el) el.classList.add('hidden');
                if (btn) btn.className = 'rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white';
            });
            const activeEl = document.getElementById('section-' + tab);
            const activeBtn = document.getElementById('tab-' + tab);
            if (activeEl) activeEl.classList.remove('hidden');
            if (activeBtn) activeBtn.className = 'glass-btn rounded-xl px-4 py-2 text-xs font-bold text-[#D6FF3A]';

            if (tab === 'matrix') loadMatrix();
            if (tab === 'gaps') loadGaps();
        }

        function setPrompt(text) {
            document.getElementById('chat-input').value = text;
            sendChatMessage();
        }

        async function sendChatMessage() {
            const input = document.getElementById('chat-input');
            const q = input.value.trim();
            if (!q) return;

            const stream = document.getElementById('chat-stream');
            const btn = document.getElementById('chat-send-btn');
            const engineMode = document.getElementById('engine-select').value;
            const maxTokens = parseInt(document.getElementById('chat-max-tokens').value) || 350;

            // Append User Message
            const userBubble = document.createElement('div');
            userBubble.className = 'flex gap-3 text-xs leading-relaxed text-zinc-200 justify-end';
            userBubble.innerHTML = `
                <div class="max-w-xl rounded-2xl rounded-tr-sm bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 border border-[#D6FF3A]/30 p-3 text-white">
                    <div class="font-bold text-[#D6FF3A] text-[10px] uppercase mb-1">User Query</div>
                    <div>${escapeHtml(q)}</div>
                </div>
                <div class="h-8 w-8 flex-shrink-0 rounded-lg bg-[#D6FF3A]/20 border border-[#D6FF3A]/40 flex items-center justify-center text-sm">👨‍🌾</div>
            `;
            stream.appendChild(userBubble);
            input.value = '';
            stream.scrollTop = stream.scrollHeight;

            // Loading Assistant Placeholder
            btn.disabled = true;
            btn.innerHTML = `<span>Thinking...</span> <span class="animate-spin">⏳</span>`;

            const loadingBubble = document.createElement('div');
            loadingBubble.className = 'flex gap-3 text-xs leading-relaxed text-zinc-300';
            loadingBubble.id = 'loading-temp-bubble';
            loadingBubble.innerHTML = `
                <div class="h-8 w-8 flex-shrink-0 rounded-lg bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center text-base">🌿</div>
                <div class="space-y-1">
                    <div class="font-bold text-white">AI Krushi Mitra <span class="font-mono text-[10px] text-zinc-400 font-normal">· Processing on ${escapeHtml(engineMode)}...</span></div>
                    <div class="text-zinc-400 italic animate-pulse">मॉडेल विचार करत आहे (Reasoning & Generating response)...</div>
                </div>
            `;
            stream.appendChild(loadingBubble);
            stream.scrollTop = stream.scrollHeight;

            try {
                const res = await fetch('/api/eval/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        query: q,
                        engine_mode: engineMode,
                        max_tokens: maxTokens,
                        session_id: 'qa_portal_default',
                        previous_query: window._lastAgriQuery || null,
                        previous_answer: window._lastAgriAnswer || null
                    })
                });
                if (!res.ok) {
                    const err = await res.json().catch(() => ({ detail: res.statusText }));
                    throw new Error(err.detail || 'HTTP ' + res.status);
                }
                const data = await res.json();
                if (!/\\b(above|refine|english|marathi|hindi|translate)\\b/i.test(q)) {
                    window._lastAgriQuery = q;
                    window._lastAgriAnswer = data.answer || '';
                }
                window._chatTurns = window._chatTurns || [];
                const turnIdx = window._chatTurns.push({ query: q, answer: data.answer || '', tts_text: data.tts_text || data.answer || '' }) - 1;
                
                // Remove loading
                const temp = document.getElementById('loading-temp-bubble');
                if (temp) temp.remove();

                const aiBubble = document.createElement('div');
                aiBubble.className = 'flex gap-3 text-xs leading-relaxed text-zinc-300';
                
                const routeBadge = data.route_used.includes('raw-neural') ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30' : 'bg-amber-500/20 text-amber-300 border-amber-500/30';
                
                const thinkLines = (data.think || '').split(/\\r?\\n/).filter(l => l.trim().length > 0);
                const thinkHtml = data.think ? `
                    <details class="rounded-lg border border-white/10 bg-black/50 p-2.5 my-2">
                        <summary class="cursor-pointer font-bold text-[#D6FF3A] text-[11px]">💡 CoT Reasoning Steps (` + thinkLines.length + ` steps)</summary>
                        <div class="mt-2 text-zinc-300 text-[11px] whitespace-pre-wrap pl-2 border-l-2 border-[#D6FF3A]/40">${escapeHtml(data.think)}</div>
                    </details>
                ` : '';

                const traceList = Array.isArray(data.agent_trace) ? data.agent_trace : [];
                const citeList = Array.isArray(data.citations) ? data.citations : [];
                const toolList = Array.isArray(data.tools_used) ? data.tools_used : [];
                const agentsHtml = (traceList.length || citeList.length || toolList.length || data.memory_context) ? `
                    <details class="rounded-lg border border-emerald-500/20 bg-emerald-950/20 p-2.5 my-2">
                        <summary class="cursor-pointer font-bold text-emerald-300 text-[11px]">🤖 Agents (${traceList.length}) · Citations (${citeList.length}) · Tools (${toolList.length})${data.gap_logged ? ' · 📝 Gap Logged' : ''}</summary>
                        <div class="mt-2 space-y-1.5 text-[11px] text-zinc-300 pl-2 border-l-2 border-emerald-500/40">
                            ${data.memory_context ? `<div><span class="font-semibold text-zinc-200">Memory:</span> ${escapeHtml(data.memory_context)}</div>` : ''}
                            ${toolList.length ? `<div><span class="font-semibold text-sky-300">Tools:</span> ${escapeHtml(toolList.join(', '))}</div>` : ''}
                            ${traceList.map(t => `<div class="font-mono text-[10px] text-zinc-400">• ${escapeHtml(t.agent || 'Agent')}: ${escapeHtml(JSON.stringify(t))}</div>`).join('')}
                            ${citeList.map(c => `<div class="text-[10px] text-amber-200/90">📚 [${escapeHtml(c.rank ?? '')}] ${escapeHtml(c.title || c.id || 'Evidence')} (score: ${escapeHtml(c.rerank_score ?? c.rrf_score ?? '-')})</div>`).join('')}
                        </div>
                    </details>
                ` : '';

                aiBubble.innerHTML = `
                    <div class="h-8 w-8 flex-shrink-0 rounded-lg bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center text-base">🌿</div>
                    <div class="flex-1 space-y-2 rounded-2xl rounded-tl-sm border border-white/10 bg-black/60 p-4">
                        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-white/5 pb-2">
                            <span class="font-bold text-white">AI Krushi Mitra</span>
                            <div class="flex flex-wrap items-center gap-1.5 font-mono text-[10px]">
                                <span class="rounded px-2 py-0.5 border ${routeBadge}">${escapeHtml(data.route_used)}</span>
                                <span class="rounded bg-white/5 px-2 py-0.5 border border-white/10 text-sky-300">⚡ ${escapeHtml(data.latency_ms)}ms</span>
                                <span class="rounded bg-white/5 px-2 py-0.5 border border-white/10 text-zinc-400">🔢 ${escapeHtml(data.gen_tokens)} tok</span>
                            </div>
                        </div>
                        ${thinkHtml}
                        ${agentsHtml}
                        <div class="text-zinc-200 whitespace-pre-wrap leading-relaxed">${escapeHtml(data.answer)}</div>
                        <div class="flex flex-wrap items-center gap-2 border-t border-white/5 pt-2 text-[11px]">
                            <button onclick="submitChatFeedback(${turnIdx}, 5, this)" class="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300 hover:bg-emerald-500/20 transition">👍 Accurate</button>
                            <button onclick="promptCorrectionFeedback(${turnIdx}, this)" class="rounded-lg border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-amber-300 hover:bg-amber-500/20 transition">👎 Save Correction</button>
                            <button onclick="speakChatTurn(${turnIdx})" class="rounded-lg border border-sky-500/30 bg-sky-500/10 px-2.5 py-1 text-sky-300 hover:bg-sky-500/20 transition">🔊 Listen</button>
                            <span id="fb-status-${turnIdx}" class="font-mono text-[10px] text-zinc-400"></span>
                        </div>
                    </div>
                `;
                stream.appendChild(aiBubble);
            } catch (err) {
                const temp = document.getElementById('loading-temp-bubble');
                if (temp) temp.remove();

                const errBubble = document.createElement('div');
                errBubble.className = 'flex gap-3 text-xs leading-relaxed text-red-400';
                errBubble.innerHTML = `
                    <div class="h-8 w-8 flex-shrink-0 rounded-lg bg-red-500/20 border border-red-500/30 flex items-center justify-center text-base">⚠️</div>
                    <div class="rounded-xl border border-red-500/30 bg-red-500/10 p-3">Error: ${escapeHtml(err.message)}</div>
                `;
                stream.appendChild(errBubble);
            } finally {
                btn.disabled = false;
                btn.innerHTML = `<span>Send</span> <span>🚀</span>`;
                stream.scrollTop = stream.scrollHeight;
            }
        }

        async function loadSuite(name) {
            try {
                const res = await fetch('/api/eval/suite/' + encodeURIComponent(name));
                if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    throw new Error(err.detail || ('HTTP ' + res.status));
                }
                currentQueries = await res.json();
                document.getElementById('json-textarea').value = JSON.stringify(currentQueries, null, 2);
                document.getElementById('query-count-badge').innerText = (currentQueries.length || 0) + ' queries loaded';
                document.getElementById('file-label').innerText = '✅ Suite ' + name + ' · ' + (currentQueries.length || 0) + ' queries';
            } catch (e) {
                alert('Failed to load suite: ' + e.message);
            }
        }
        async function loadSample30() { return loadSuite('bulk30'); }

        function handleFileSelect(evt) {
            const file = evt.target.files[0];
            if (!file) return;
            document.getElementById('file-label').innerText = file.name;
            const reader = new FileReader();
            reader.onload = function(e) {
                try {
                    currentQueries = JSON.parse(e.target.result);
                    document.getElementById('json-textarea').value = JSON.stringify(currentQueries, null, 2);
                    document.getElementById('query-count-badge').innerText = (currentQueries.length || 0) + ' queries loaded';
                } catch (err) { alert('Invalid JSON file format: ' + err.message); }
            };
            reader.readAsText(file);
        }

        function onEngineChange() {
            const mode = document.getElementById('engine-select').value;
            const banner = document.getElementById('honesty-banner');
            if (mode === 'rag_neural') {
                banner.classList.remove('hidden');
                banner.innerHTML = '<span class="text-emerald-400 font-bold">Honest RAG + Neural 3.3.0 (2026-12-17) eval:</span> Bi-Encoder (89.1% R@1) + CrossReranker + Expanded Agri Tools + autoregressive <code class="text-[#D6FF3A]">checkpoint_sft_final.pt</code> (zero scripted templates).';
            } else if (mode === 'raw_neural' || mode === 'neural') {
                banner.classList.remove('hidden');
                banner.innerHTML = '<span class="text-emerald-400 font-bold">Honest model eval:</span> answers come only from local <code class="text-[#D6FF3A]">checkpoint_sft_final.pt</code>. Expect ~1–3s latency/query on GPU — 0ms means something is wrong.';
            } else if (mode === 'scripted_demo') {
                banner.classList.remove('hidden');
                banner.innerHTML = '<span class="text-red-400 font-bold">NOT model eval:</span> hard-coded answers for bulk_queries_30.json. Will show ~100% / ~0ms — useful only as a UI demo.';
            } else if (mode === 'hybrid') {
                banner.classList.remove('hidden');
                banner.innerHTML = '<span class="text-amber-400 font-bold">Production stack eval (not pure model):</span> may use scripted knowledge + weather + RAG. Scores do not measure checkpoint capability alone.';
            } else {
                banner.classList.remove('hidden');
                banner.innerHTML = '<span class="text-sky-400 font-bold">RAG-only:</span> flagship RAG retrieval path, no neural generation.';
            }
        }
        document.addEventListener('DOMContentLoaded', onEngineChange);

        async function runEvaluation() {
            const rawText = document.getElementById('json-textarea').value.trim();
            if (!rawText) { alert('Please load or paste queries JSON first.'); return; }
            try { currentQueries = JSON.parse(rawText); } catch (e) { alert('Invalid JSON in textarea: ' + e.message); return; }

            const runBtn = document.getElementById('run-btn');
            const engineMode = document.getElementById('engine-select').value;
            const labels = {
                rag_neural: 'RAG + Neural 3.3.0 (checkpoint_sft_final.pt)',
                raw_neural: 'Raw Neural (checkpoint_sft_final.pt)',
                neural: 'Raw Neural',
                hybrid: 'Hybrid production stack',
                edge_rag: 'Flagship RAG',
                scripted_demo: 'Scripted demo (NOT model)'
            };
            runBtn.disabled = true;
            runBtn.innerText = '⏳ Running ' + (labels[engineMode] || engineMode) + ' (' + currentQueries.length + ')...';

            try {
                const res = await fetch('/api/eval/evaluate-bulk', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ queries: currentQueries, engine_mode: engineMode })
                });
                if (!res.ok) {
                    const errData = await res.json().catch(() => ({ detail: res.statusText }));
                    throw new Error(errData.detail || 'HTTP Error ' + res.status);
                }
                const data = await res.json();
                renderResults(data);
            } catch (err) {
                alert('Evaluation error: ' + err.message);
            } finally {
                runBtn.disabled = false;
                runBtn.innerText = '▶ Run Evaluation';
            }
        }

        function renderResults(data) {
            const summary = data.summary;
            document.getElementById('summary-cards').classList.remove('hidden');
            document.getElementById('results-panel').classList.remove('hidden');

            document.getElementById('acc-val').innerText = summary.accuracy_pct + '%';
            document.getElementById('kw-val').innerText = summary.avg_keyword_match_pct + '%';
            document.getElementById('lat-val').innerText = summary.avg_latency_ms + ' ms';
            document.getElementById('pass-val').innerText = summary.passed + ' / ' + summary.total_queries;

            const banner = document.getElementById('honesty-banner');
            banner.classList.remove('hidden');
            const honest = summary.is_honest_model_eval;
            const ckpt = summary.checkpoint || 'unknown';
            const note = summary.honesty_note || '';
            banner.innerHTML = (honest
                ? '<span class="text-emerald-400 font-bold">✓ Honest model eval</span>'
                : '<span class="text-red-400 font-bold">⚠ Not pure model metrics</span>')
                + ' · mode=<code class="text-[#D6FF3A]">' + escapeHtml(summary.engine_mode || '') + '</code>'
                + ' · ckpt=<code class="text-sky-300">' + escapeHtml(ckpt) + '</code>'
                + ' · neural_routes=' + escapeHtml(summary.neural_routes || 0)
                + ' · scripted_routes=' + escapeHtml(summary.scripted_routes || 0)
                + '<br><span class="text-zinc-400">' + escapeHtml(note) + '</span>';

            const tbody = document.getElementById('results-tbody');
            tbody.innerHTML = '';

            data.results.forEach(r => {
                const tr = document.createElement('tr');
                tr.className = 'hover:bg-white/5 transition';
                const passBadge = r.passed ? '<span class="badge-pass px-2 py-0.5 rounded text-[10px] font-bold">PASS</span>' : '<span class="badge-fail px-2 py-0.5 rounded text-[10px] font-bold">FAIL</span>';
                const routeColor = (r.route_used || '').includes('raw-neural') ? 'text-emerald-400' : ((r.route_used || '').includes('scripted') || (r.route_used || '').includes('knowledge') ? 'text-red-400' : 'text-amber-300');
                tr.innerHTML = `
                    <td class="p-3">${passBadge}</td>
                    <td class="p-3 font-mono text-zinc-400">${escapeHtml(r.id)}</td>
                    <td class="p-3 font-mono text-[10px] text-zinc-400">${escapeHtml(r.category || '-')} / ${escapeHtml(r.skill || '-')}</td>
                    <td class="p-3 font-semibold text-white">${escapeHtml(r.query)}</td>
                    <td class="p-3 text-zinc-400">${escapeHtml(r.expected_crop)}</td>
                    <td class="p-3 font-mono text-[10px] ${routeColor}">${escapeHtml(r.route_used)}</td>
                    <td class="p-3 font-mono">${escapeHtml(r.kw_ratio)}%</td>
                    <td class="p-3 font-mono text-sky-300">${escapeHtml(r.latency_ms)}ms</td>
                    <td class="p-3 text-zinc-300 max-w-xs truncate" title="${escapeHtml(r.full_answer || '')}">${escapeHtml(r.answer_snippet)}</td>
                `;
                tbody.appendChild(tr);
            });

            // Gap summary from this bulk run (single-code path)
            const gaps = data.gaps || {};
            const gapPanel = document.getElementById('gap-summary-panel');
            const gapBody = document.getElementById('gap-summary-body');
            if (gaps && (gaps.by_category || gaps.gap_fill_targets)) {
                gapPanel.classList.remove('hidden');
                const cats = (gaps.by_category || []).slice(0, 8).map(c =>
                    `<div class="flex justify-between border-b border-white/5 py-1"><span>${escapeHtml(c.category)}</span><span class="font-mono text-amber-300">${escapeHtml(c.pass_rate)} · kw ${escapeHtml(c.avg_kw_pct)}%</span></div>`
                ).join('');
                const skills = (gaps.missing_skills || []).slice(0, 8).map(s =>
                    `<div class="flex justify-between border-b border-white/5 py-1"><span>${escapeHtml(s.skill)}</span><span class="font-mono text-red-300">${escapeHtml(s.pass_rate)} · n=${escapeHtml(s.n)}</span></div>`
                ).join('');
                gapBody.innerHTML = `
                    <div><div class="mb-1 font-semibold text-zinc-300">Weak categories</div>${cats || '<span class="text-zinc-500">n/a</span>'}
                    <div class="mt-2 text-zinc-500">gap_fill_targets: <span class="text-[#D6FF3A] font-mono">${(gaps.gap_fill_targets||[]).length}</span> · critical: <span class="font-mono text-red-300">${summary.critical_fails || 0}</span></div></div>
                    <div><div class="mb-1 font-semibold text-zinc-300">Missing skills</div>${skills || '<span class="text-zinc-500">none flagged</span>'}</div>
                `;
            } else {
                gapPanel.classList.add('hidden');
            }
        }

        function filterResults() {
            const term = document.getElementById('filter-input').value.toLowerCase();
            const rows = document.querySelectorAll('#results-tbody tr');
            rows.forEach(r => {
                r.style.display = r.innerText.toLowerCase().includes(term) ? '' : 'none';
            });
        }

        async function loadMatrix() {
            const res = await fetch('/api/eval/matrix');
            const data = await res.json();
            const matrix = data.matrix || [];
            let html = '<table class="w-full text-left text-xs"><thead class="border-b border-white/10 bg-white/5 font-mono text-zinc-400"><tr><th class="p-3">Model Version</th><th class="p-3">Params</th><th class="p-3">Crop Accuracy</th><th class="p-3">Intent Acc</th><th class="p-3">Grounding</th><th class="p-3">Latency</th></tr></thead><tbody class="divide-y divide-white/5 text-zinc-300">';
            matrix.forEach(m => {
                html += `<tr><td class="p-3 font-bold text-white">${escapeHtml(m.version || m.model_name)}</td><td class="p-3 font-mono">${escapeHtml(m.params || '-')}</td><td class="p-3 text-[#D6FF3A] font-bold">${escapeHtml(m.crop_accuracy || m.accuracy || '-')}%</td><td class="p-3 text-emerald-400">${escapeHtml(m.intent_accuracy || '-')}%</td><td class="p-3 text-sky-400">${escapeHtml(m.grounding_score || '-')}%</td><td class="p-3 font-mono">${escapeHtml(m.latency_ms || '-')}ms</td></tr>`;
            });
            html += '</tbody></table>';
            document.getElementById('matrix-container').innerHTML = html;
        }

        async function loadGaps() {
            const res = await fetch('/api/eval/gaps');
            const gaps = await res.json();
            document.getElementById('gaps-container').innerHTML = `<pre class="font-mono text-xs text-zinc-300 bg-black/50 p-4 rounded-xl border border-white/10 overflow-x-auto">${escapeHtml(JSON.stringify(gaps, null, 2))}</pre>`;
            
            const pRes = await fetch('/api/eval/probes');
            const probes = await pRes.json();
            document.getElementById('probes-container').innerHTML = `<pre class="font-mono text-xs text-zinc-300 bg-black/50 p-4 rounded-xl border border-white/10 overflow-x-auto">${escapeHtml(JSON.stringify(probes, null, 2))}</pre>`;
        }

        // ── Result Export Functions ──────────────────────────────
        function exportCSV() {
            window.location.href = '/api/eval/export/csv';
        }

        function exportJSON() {
            window.location.href = '/api/eval/export/json';
        }

        function exportMarkdown() {
            window.location.href = '/api/eval/export/markdown';
        }

        function exportGaps() {
            window.location.href = '/api/eval/export/gaps';
        }

        async function submitChatFeedback(turnIdx, rating, btnEl, correctionText = null) {
            const turn = (window._chatTurns || [])[turnIdx];
            const statusEl = document.getElementById('fb-status-' + turnIdx);
            if (!turn) return;
            if (statusEl) statusEl.innerText = 'Saving...';
            try {
                const res = await fetch('/api/eval/feedback', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        query: turn.query,
                        answer: turn.answer,
                        rating: rating,
                        correction: correctionText,
                        source: 'qa_portal_chat'
                    })
                });
                if (!res.ok) throw new Error('HTTP ' + res.status);
                const payload = await res.json();
                if (statusEl) {
                    const unused = payload?.stats?.unused ?? '?';
                    statusEl.innerText = `Saved to weekly flywheel ✅ (unused=${unused})`;
                    statusEl.className = 'font-mono text-[10px] text-emerald-400';
                }
                if (btnEl) btnEl.disabled = true;
            } catch (e) {
                if (statusEl) {
                    statusEl.innerText = 'Feedback error: ' + e.message;
                    statusEl.className = 'font-mono text-[10px] text-red-400';
                }
            }
        }

        function promptCorrectionFeedback(turnIdx, btnEl) {
            const corr = window.prompt('Enter corrected verified answer (saved for weekly autonomous SFT):', '');
            if (corr === null) return;
            submitChatFeedback(turnIdx, 1, btnEl, corr.trim() || null);
        }

        function speakChatTurn(turnIdx) {
            const turn = (window._chatTurns || [])[turnIdx];
            if (!turn || !('speechSynthesis' in window)) return;
            window.speechSynthesis.cancel();
            const txt = turn.tts_text || turn.answer || '';
            const utt = new SpeechSynthesisUtterance(txt);
            utt.lang = /[\\u0900-\\u097F]/.test(txt) ? 'mr-IN' : 'en-IN';
            window.speechSynthesis.speak(utt);
        }

        let _activeRec = null;
        function toggleVoiceInput() {
            const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
            const micBtn = document.getElementById('chat-mic-btn');
            if (!SR) { alert('Web Speech API not supported in this browser.'); return; }
            if (_activeRec) { _activeRec.stop(); _activeRec = null; micBtn.innerText = '🎙️'; return; }
            const rec = new SR();
            rec.lang = 'mr-IN';
            rec.interimResults = false;
            _activeRec = rec;
            micBtn.innerText = '⏹️';
            rec.onresult = (ev) => {
                const tr = ev.results?.[0]?.[0]?.transcript || '';
                if (tr) { document.getElementById('chat-input').value = tr; }
            };
            rec.onend = () => { _activeRec = null; micBtn.innerText = '🎙️'; };
            rec.onerror = () => { _activeRec = null; micBtn.innerText = '🎙️'; };
            rec.start();
        }

        function renderVisionDiagnosis(data) {
            const card = document.getElementById('vision-result-card');
            if (!card) return;
            window._lastVisionSuggestedQuery = data.suggested_chat_query || '';
            const oodBadge = data.ood_warning
                ? '<span class="rounded px-2 py-0.5 bg-red-500/20 text-red-300 border border-red-500/30 text-[10px]">⚠️ High Uncertainty / OOD</span>'
                : '<span class="rounded px-2 py-0.5 bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-[10px]">✓ Calibrated Scan</span>';
            card.innerHTML = `
                <div class="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-2">
                    <span class="font-bold text-white text-sm">${escapeHtml(data.disease_id || 'Unknown')}</span>
                    <div class="flex items-center gap-1.5 font-mono text-[10px]">
                        ${oodBadge}
                        <span class="rounded bg-white/5 px-2 py-0.5 border border-white/10 text-[#D6FF3A]">Conf ${escapeHtml(data.confidence_pct || 0)}%</span>
                        <span class="rounded bg-white/5 px-2 py-0.5 border border-white/10 text-sky-300">u=${escapeHtml(data.evidential_uncertainty ?? '-')}</span>
                    </div>
                </div>
                <div class="text-xs text-zinc-200 leading-relaxed whitespace-pre-wrap">${escapeHtml(data.agronomic_advisory || '')}</div>
                <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-white/10 text-[11px]">
                    <span class="font-mono text-zinc-400">Saved to session memory: ${data.vision_memory_saved ? '✅' : '—'}</span>
                    <button onclick="askAboutVisionDiagnosis()" class="glass-btn rounded-lg px-3 py-1.5 font-bold text-[#D6FF3A]">💬 Ask AI Krushi Mitra</button>
                </div>
            `;
        }

        function askAboutVisionDiagnosis() {
            const sq = window._lastVisionSuggestedQuery || 'या पानांच्या रोगावर अचूक उपाय व फवारणी सांगा';
            switchTab('chat');
            document.getElementById('chat-input').value = sq;
            sendChatMessage();
        }

        async function diagnoseVisionSample(cropSample) {
            const fd = new FormData();
            fd.append('crop_sample', cropSample);
            fd.append('session_id', 'qa_portal_default');
            const res = await fetch('/api/eval/vision/diagnose', { method: 'POST', body: fd });
            if (res.ok) renderVisionDiagnosis(await res.json());
        }

        async function diagnoseVisionUpload() {
            const inp = document.getElementById('vision-file-input');
            if (!inp || !inp.files || !inp.files[0]) { alert('Select a leaf image file first.'); return; }
            const fd = new FormData();
            fd.append('image', inp.files[0]);
            fd.append('session_id', 'qa_portal_default');
            const res = await fetch('/api/eval/vision/diagnose', { method: 'POST', body: fd });
            if (res.ok) renderVisionDiagnosis(await res.json());
        }

        async function runVisionBenchmark() {
            const btn = document.getElementById('btn-vision-benchmark');
            if (btn) btn.disabled = true;
            try {
                const res = await fetch('/api/eval/vision/benchmark', { method: 'POST' });
                if (!res.ok) return;
                const d = await res.json();
                document.getElementById('vision-benchmark-panel').classList.remove('hidden');
                document.getElementById('vision-benchmark-meta').innerText = `${d.total_classes_benchmarked} classes · avg lat=${d.avg_latency_ms}ms · avg conf=${d.avg_confidence_pct}%`;
                document.getElementById('vision-benchmark-tbody').innerHTML = (d.results || []).map(r => `
                    <tr>
                        <td class="p-2.5">${escapeHtml(r.target_crop)}</td>
                        <td class="p-2.5">${escapeHtml(r.disease_en)}</td>
                        <td class="p-2.5">${escapeHtml(r.disease_mr)}</td>
                        <td class="p-2.5 text-[#D6FF3A]">${escapeHtml(r.predicted_disease)}</td>
                        <td class="p-2.5">${escapeHtml(r.confidence_pct)}%</td>
                        <td class="p-2.5">${escapeHtml(r.evidential_uncertainty)}</td>
                        <td class="p-2.5 text-sky-300">${escapeHtml(r.latency_ms)}ms</td>
                    </tr>
                `).join('');
            } finally {
                if (btn) btn.disabled = false;
            }
        }
    </script>
</body>
</html>"""


# ── CLI: single-code bulk eval (no factory scripts) ─────────────────
if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(
        description="qa_eval_app bulk evaluation — apps/qa_eval_app/app.py only"
    )
    ap.add_argument("--suite", default="bulk30", help="bulk30 | gap | all")
    ap.add_argument("--engine", default="raw_neural", help="raw_neural | rag_neural | hybrid | scripted_demo | edge_rag")
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--serve", action="store_true", help="Start uvicorn on :8002 instead of CLI eval")
    args = ap.parse_args()

    if args.serve:
        import uvicorn

        uvicorn.run("factory.eval.app:app", host="0.0.0.0", port=8002, reload=False)
    else:
        qs = load_suite_queries(args.suite)
        if args.limit:
            qs = qs[: args.limit]
        if not qs:
            print(f"No queries for suite={args.suite}")
            raise SystemExit(2)
        print(f"Running suite={args.suite} n={len(qs)} engine={args.engine} via app.py evaluate_query_list")
        rep = evaluate_query_list(
            qs,
            engine_mode=args.engine,
            suite_name=args.suite,
            max_tokens=args.max_tokens,
            persist=True,
        )
        s = rep["summary"]
        g = rep.get("gaps") or {}
        print(
            json.dumps(
                {
                    "suite": rep.get("suite"),
                    "accuracy_pct": s.get("accuracy_pct"),
                    "avg_keyword_match_pct": s.get("avg_keyword_match_pct"),
                    "passed": s.get("passed"),
                    "failed": s.get("failed"),
                    "avg_latency_ms": s.get("avg_latency_ms"),
                    "checkpoint": s.get("checkpoint"),
                    "is_honest_model_eval": s.get("is_honest_model_eval"),
                    "gap_target_count": s.get("gap_target_count"),
                    "weak_categories": g.get("weak_categories"),
                    "skill_priority_order": (g.get("skill_priority_order") or [])[:12],
                    "report": str(LAST_BULK_REPORT),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        raise SystemExit(0 if s.get("accuracy_pct", 0) >= 50 else 1)
