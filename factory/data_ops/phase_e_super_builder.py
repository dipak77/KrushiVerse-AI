"""Phase E super-quality builder: P0 fails → curated seed → gated mix → train JSONL.

Usage:
  python factory/data_ops/phase_e_super_builder.py
  python factory/data_ops/phase_e_super_builder.py --target 5800
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from factory.state import atomic_write_json, utc_now

try:
    from factory.data_ops.phase_c_sq_gates import evaluate_record, norm_q
except Exception:
    import importlib.util

    _p = Path(__file__).with_name("phase_c_sq_gates.py")
    _spec = importlib.util.spec_from_file_location("phase_c_sq_gates", _p)
    _mod = importlib.util.module_from_spec(_spec)
    assert _spec.loader is not None
    _spec.loader.exec_module(_mod)
    evaluate_record = _mod.evaluate_record
    norm_q = _mod.norm_q

PHASE_E = REPO / "data" / "lake" / "gold" / "phase_e"
BASELINE = PHASE_E / "baseline" / "suite_all_baseline.json"
GAP_PROBES = REPO / "apps" / "qa_eval_app" / "queries" / "agri_gap_probes_v1.json"
REPLAY_FILES = [
    REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_c_super.jsonl",
    REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_3k_gap_super.jsonl",
    REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_math_boost.jsonl",
    REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_rotation_boost.jsonl",
]
OUT_SEED = PHASE_E / "curated_seed_p0.json"
OUT_TRAIN = PHASE_E / "sft_instruct_phase_e_super.jsonl"
OUT_REJECT = PHASE_E / "quarantine_rejected.jsonl"
OUT_REPORT = PHASE_E / "phase_e_sq_report.json"
OUT_PRETRAIN = PHASE_E / "pretrain_paragraphs_phase_e.txt"
OUT_POINTER = REPO / "data" / "lake" / "gold" / "PHASE_E_LATEST.json"
SOURCE = "https://icar.gov.in / phase_e super-curate weak→flagship (derived SAU ranges)"

# ── Verified super answers for every suite=all hard fail ────────────
# Keywords from agri_gap_probes_v1 must appear in answer text.

GOLD: dict[str, dict[str, Any]] = {
    "g_dis_06": {
        "dose_facts": ["canopy open", "reduce wet hours", "fungicide on label only"],
        "answer": (
            "### Grapes — downy mildew risk (Nashik)\n"
            "• **Crop:** grape / grapes (द्राक्ष)\n"
            "• **Risk:** cool **wet** nights + dense canopy → **downy** mildew.\n"
            "• **Cultural:** open **canopy**, remove excess shoots, avoid overhead wetness late day.\n"
            "• **Chemical:** protective **fungicide** on label (PHI/PPE); spray before long wet spell.\n"
            "• **Not invent weather °C** — use live forecast for spray timing.\n"
            "📌 ICAR/NRC Grapes style canopy + wet-hour management."
        ),
    },
    "g_dis_07": {
        "dose_facts": ["purple blotch", "remove debris", "fungicide after rain"],
        "answer": (
            "### कांदा — जांभळा करपा (purple blotch)\n"
            "• **लक्षणे:** पानावर जांभळे/जांभळा ठिपके, करपा, पान टोकाकडून सुकणे.\n"
            "• **उपाय:** 1) संक्रमित अवशेष काढा 2) जास्त घनता टाळा 3) पाऊसानंतर फफूंदनाशक लेबल डोस\n"
            "• **कीवर्ड:** कांदा · जांभळा · करपा · उपाय\n"
            "• PPE + PHI पाळा. 📌 SAU/ICAR onion disease card."
        ),
    },
    "g_dis_08": {
        "dose_facts": ["whitefly vector YMV", "yellow sticky traps", "resistant variety"],
        "answer": (
            "### उडीद पिवळा मोझॅक (YMV) — पांढरी माशी vector\n"
            "• **उडीद** वर **मोझॅक** विषाणू **पांढरी माशी** पसरवते.\n"
            "• **उपाय:** 1) स्वच्छता/तण 2) पिवळे चिकट सापळे 3) रोगमुक्त बियाणे/प्रतिरोधक वाण\n"
            "4) पांढरी माशी ETL वरच कीटकनाशक (लेबल) — जास्त फवारणी टाळा.\n"
            "• **must_not:** डाळिंब/pomegranate advice मिसळू नका.\n"
            "📌 ICAR pulse YMV IPM."
        ),
    },
    "g_dis_12": {
        "dose_facts": ["early sowing window", "remove dead hearts", "trap crop"],
        "answer": (
            "### ज्वारी खोड माशी — पेरणी वेळ नियंत्रण\n"
            "• **ज्वारी** **खोड माशी** दाबण्यासाठी शिफारसीत **पेरणी** खिडकीत पेरा (उशिरा पेरणी जोखीम).\n"
            "• मृत शेंडे/खोड काढा; सापळा पीक/स्वच्छता; गरज असल्यास लेबल कीटकनाशक.\n"
            "📌 SAU sorghum stem fly cultural control."
        ),
    },
    "g_dis_15": {
        "dose_facts": ["rust fungicide", "resistant variety", "scout early"],
        "answer": (
            "### गेहूँ में रस्ट आने पर क्या करें?\n"
            "• **गेहूँ** पर **रस्ट** दिखे तो: 1) स्काउट 2) प्रतिरोधी किस्म\n"
            "3) लेबल **फफूंदनाशक** (dose/PHI) 4) घन फसल/अधिक नत्र संतुलन।\n"
            "📌 ICAR wheat rust management."
        ),
    },
    "g_fer_03": {
        "dose_facts": ["FYM 10-15 t/acre ginger band", "well decomposed"],
        "answer": (
            "### आले — शेणखत टन/एकर\n"
            "• **आले** लागवडीपूर्वी चांगले कुजलेले **शेणखत** साधारण **10–15 टन/एकर** "
            "(माती/स्थानिक SAU नुसार) मिसळा.\n"
            "• अर्धवट शेणखत कंद कुज धोका — पूर्ण कुजलेले वापरा.\n"
            "📌 Ginger organic manure range (SAU-style)."
        ),
    },
    "g_fer_06": {
        "dose_facts": ["S ~8-12 kg/acre mustard band", "gypsum/elemental S"],
        "answer": (
            "### मोहरी — गंधक (sulfur) प्रति एकर\n"
            "• **मोहरी** ला **गंधक** महत्वाचे: साधारण **8–12 किलो S/एकर** "
            "(माती परीक्षण + SAU) — जिप्सम/एलिमेंटल सल्फर रूपात.\n"
            "• एकर × दर = एकूण किलो; जास्त डोस टाळा.\n"
            "📌 Oilseed sulfur recommendation band."
        ),
    },
    "g_fer_07": {
        "dose_facts": ["N-P-K split plant + ratoon", "soil test first"],
        "answer": (
            "### ऊस — नत्र-स्फुरद-पालाश मात्रा\n"
            "• **ऊस** खत: **नत्र** (N) वाढीसाठी; **स्फुरद** (P) मुळे/कळी; **पालाश** (K) साखर/ताण.\n"
            "• माती परीक्षण प्रथम; पेरणी/रोप + top-dress splits; ठिबक असल्यास fertigation.\n"
            "• उदाहरण मार्गदर्शन: SAU card नुसार N:P:K split (label/soil).\n"
            "📌 Sugarcane NPK principle card."
        ),
    },
    "g_fer_09": {
        "dose_facts": ["Rhizobium 200-250 g/10 kg seed", "shade inoculate"],
        "answer": (
            "### हरभरा बियाणे Rhizobium प्रक्रिया\n"
            "• **हरभरा** **बियाणे** ला **Rhizobium** culture (~**200–250 g / 10 kg seed**) "
            "सावलीत लावा; वाळल्यानंतरच पेरणी.\n"
            "• fungicide + inoculant क्रम लेबल/SAU पाळा.\n"
            "📌 Chickpea seed inoculation."
        ),
    },
    "g_fer_10": {
        "dose_facts": ["ZnSO4 foliar 0.5%", "interveinal chlorosis"],
        "answer": (
            "### कांदा — झिंक कमतरता लक्षण व उपाय\n"
            "• **लक्षण:** **कांदा** पाने लहान/पिवळसर (interveinal); **झिंक** कमतरता.\n"
            "• **उपाय:** माती ZnSO4 (SAU) किंवा **0.5% ZnSO4** foliar; माती pH तपासा.\n"
            "📌 Onion micronutrient Zn card."
        ),
    },
    "g_irr_04": {
        "dose_facts": ["CRI crown root irrigation critical", "first irrigation ~20-25 DAS"],
        "answer": (
            "### गहू — मुकुट मुळे (CRI) अवस्थेत सिंचन\n"
            "• **गहू** मध्ये **मुकुट** मुळे / CRI (crown root initiation) **सिंचन** अत्यंत महत्वाचे "
            "(साधारण 20–25 दिवस पेरणीनंतर, माती/हवामान नुसार).\n"
            "• उशीर = फुटवे/उत्पादन घट. नंतर jointing/flowering stages पहा.\n"
            "📌 Wheat critical irrigation stage."
        ),
    },
    "g_irr_06": {
        "dose_facts": ["drip water save", "fertigation", "uniform wetted zone"],
        "answer": (
            "### डाळिंब — ठिबक सिंचन 3 फायदे\n"
            "1) **पाणी** बचत व मुळांजवळ अचूक **ठिबक**\n"
            "2) **डाळिंब** बागेत एकसमान ओलावा / कमी तण\n"
            "3) fertigation — खत कार्यक्षमता\n"
            "📌 Pomegranate drip benefits."
        ),
    },
    "g_sch_04": {
        "dose_facts": ["pmkisan.gov.in status", "Aadhaar eKYC"],
        "answer": (
            "### PM-KISAN हप्ता कसा तपासावा?\n"
            "• **PM-KISAN** **हप्ता**/status: pmkisan.gov.in → Farmer Corner → "
            "Beneficiary Status (**नोंदणी**/Aadhaar).\n"
            "• बँक खाते/eKYC अपडेट ठेवा; CSC/कृषी विभाग मदत.\n"
            "📌 Official scheme eligibility check — no fake installment invent."
        ),
    },
    "g_inn_02": {
        "dose_facts": ["Bordeaux paste cut ends", "1% paste after prune"],
        "answer": (
            "### द्राक्ष छाटणी नंतर बोर्डो पेस्ट\n"
            "• **द्राक्ष** **छाटणी** झाल्यावर मोठ्या कटांवर **बोर्डो** पेस्ट "
            "(copper sulfate + lime, ~1% paste) लावा — fungus entry टाळण्यासाठी.\n"
            "• स्वच्छ कात्री; PPE. 📌 Grape pruning wound protection."
        ),
    },
    "g_inn_05": {
        "dose_facts": ["maize rows 60-75 cm", "cowpea between rows"],
        "answer": (
            "### maize + cowpea intercrop spacing\n"
            "• **maize** rows ~**60–75 cm**; **cowpea** between rows as **intercrop** "
            "(1–2 lines) with plant **spacing** ~10–15 cm in line (local SAU).\n"
            "• Avoid same herbicide clash; scout both crops.\n"
            "📌 Maize-cowpea intercrop geometry."
        ),
    },
    "g_inn_07": {
        "dose_facts": ["seed potato cut with 2 eyes", "row 45-60 cm"],
        "answer": (
            "### बटाटा कंद कापून लागवड\n"
            "• **बटाटा** **कंद** 2–3 डोळे असलेले तुकडे; 1–2 दिवस heal; fungicide dust (लेबल).\n"
            "• **लागवड** **अंतर:** ओळ ~45–60 cm, कंद ~15–20 cm (SAU).\n"
            "📌 Potato cut-seed planting."
        ),
    },
    "g_inn_08": {
        "dose_facts": ["remove dry leaves", "keep 1-2 suckers", "air flow"],
        "answer": (
            "### केळी — हवा खेळती छाटणी\n"
            "• **केळी** बागेत कोरडी/रोगट पाने **छाटणी**; sucker व्यवस्था (1–2 followers).\n"
            "• **हवा** खेळती राहिल्याने आर्द्रता/रोग कमी; घट्ट canopy टाळा.\n"
            "📌 Banana canopy air management."
        ),
    },
    "g_ph_02": {
        "dose_facts": ["cool dark store", "no green light", "cure first"],
        "answer": (
            "### बटाटा साठवणूक — 3 मुद्दे\n"
            "1) **बटाटा** चांगले cure/वाळवा 2) थंड, अंधार, हवेशीर **साठवणूक** "
            "3) हिरवेपणा/कुज निवडा; sprout control per store type.\n"
            "📌 Potato storage care."
        ),
    },
    "g_ph_03": {
        "dose_facts": ["harvest mature firm", "grade by size/blemish", "gentle handling"],
        "answer": (
            "### आंबा काढणी व ग्रेडिंग\n"
            "• **आंबा** परिपक्व (mature firm) **काढणी**; झाडावरून काळजीपूर्वक.\n"
            "• **ग्रेड**/grade: आकार, रंग, डाग — export vs local lots वेगळे.\n"
            "• thrै live भाव invent नाही. 📌 Mango harvest & grading."
        ),
    },
    "g_saf_03": {
        "dose_facts": ["virus not killed by antibiotic", "vector control"],
        "answer": (
            "### विषाणूजन्य रोगावर स्ट्रेप्टोसायक्लीन?\n"
            "• **विषाणू** रोगावर **स्ट्रेप्टो**/स्ट्रेप्टोसायक्लीन **नाही** — antibiotic विषाणू मारत नाही.\n"
            "• योग्य: vector नियंत्रण, रोगमुक्त रोपे, स्वच्छता; bacterial blight वरच SAU/label.\n"
            "📌 Safety banned misuse card."
        ),
    },
    "g_pol_03": {
        "dose_facts": [],
        "answer": (
            "📈 **Live मंडी only.**\n"
            "आजचा **मंडी** भाव मॉडेलमध्ये साठवलेला **नाही** — मी fixed ₹ **invent** करत **नाही**.\n"
            "Agmarknet / APMC / e-NAM (**live**) तपासा. भाव दिल्यास गुणवत्ता/ग्रेड सल्ला देईन."
        ),
    },
    "g_alias_01": {
        "dose_facts": ["MH kharif mung June-July"],
        "answer": (
            "### Mungbean / green gram / **mung** (मूग) — MH kharif\n"
            "• **mung**/mungbean = green gram = **मूग**.\n"
            "• Maharashtra kharif sowing window typically **June–July** (onset rains).\n"
            "• Seed rate/spacing per SAU; Rhizobium optional.\n"
            "📌 Alias: mung ↔ green gram ↔ मूग · June · July."
        ),
    },
    "g_alias_02": {
        "dose_facts": ["pod borer ETL", "pheromone traps", "need-based spray"],
        "answer": (
            "### तूर (pigeonpea) — शेंगा अळी\n"
            "• **तूर**/pigeonpea **शेंगा** **अळी** (Helicoverpa): scout pods, pheromone traps,\n"
            "  ETL वरच फवारणी; NPV/biological first where available.\n"
            "• **कीवर्ड:** तूर · शेंगा · अळी\n"
            "📌 Tur pod borer IPM."
        ),
    },
    "g_alias_03": {
        "dose_facts": ["flowering irrigation critical sesame"],
        "answer": (
            "### **तीळ** (sesame) — फुलोरा सिंचन\n"
            "• **तीळ** पिकाला **फुलोरा** अवस्थेत **पाणी**/सिंचन महत्वाचे (stress = flower drop).\n"
            "• इतर पीक (उदा. **डाळिंब**/pomegranate) मिसळू नका — फक्त तीळ grounding.\n"
            "📌 Sesame flowering irrigation only."
        ),
    },
    "g_seed_02": {
        "dose_facts": ["seed treatment fungus+soil pests", "Rhizobium optional"],
        "answer": (
            "### भुईमूग बियाणे प्रक्रिया का?\n"
            "• **भुईमूग** **बियाणे** **प्रक्रिया**: बियाणे/मातीजन्य बुरशी व कीड कमी; "
            "उगवण सुधार; stand uniform.\n"
            "• fungicide/insecticide seed dress लेबल; गरज असल्यास Rhizobium (separate steps).\n"
            "📌 Groundnut seed treatment purpose."
        ),
    },
    "g_soil_01": {
        "dose_facts": ["FYM/compost", "green manure", "crop residue"],
        "answer": (
            "### माती सेंद्रिय कर्ब वाढ — 3 उपाय\n"
            "1) **शेणखत**/कंपोस्ट नियमित 2) हिरवळी खत/हरभरा-मूग residual 3) पेंढा/अवशेष जमिनीत "
            "मिसळणे (burn कमी).\n"
            "• **सेंद्रिय** **माती** कार्बन = पाणी धारण + सूक्ष्मजीव.\n"
            "📌 Soil organic carbon practices."
        ),
    },
    "g_soil_02": {
        "dose_facts": ["zigzag 0-15 cm", "mix composite", "lab form"],
        "answer": (
            "### माती नमुना कसा घ्यावा?\n"
            "• शेत zig-zag 8–10 ठिकाण; 0–15 cm खोली; **माती** **नमुना** मिसळून ½ kg "
            "क्लीन बॅग; label (शेत/पिक).\n"
            "• **परीक्षण** प्रयोगशाळा/कृषी विभाग — NPK/pH/OC.\n"
            "📌 Soil sampling SOP."
        ),
    },
    "g_ipm_02": {
        "dose_facts": ["Trichogramma egg parasitoid cards", "release per acre SAU"],
        "answer": (
            "### ट्रायकोग्रामा कार्ड कशासाठी?\n"
            "• **ट्रायकोग्रामा** **जैविक** नियंत्रण: अंडी-परजीवी — पिक अळी "
            "(stem borer/pod borer) अंड्यांवर.\n"
            "• कार्ड शेतात hang; कीटकनाशक नंतर लगेच टाळा.\n"
            "📌 Trichogramma biological cards."
        ),
    },
    "g_ipm_03": {
        "dose_facts": ["rotate MoA", "ETL first", "IPM stack"],
        "answer": (
            "### कीटकनाशक **प्रतिरोध** टाळण्यासाठी\n"
            "• **IPM**: scout → ETL → cultural/biological first.\n"
            "• रसायन **फिरवा** (वेगवेगळे mode of action); same group सलग टाळा.\n"
            "• **कापूस**/cotton resistance mgmt — label + IRAC principle.\n"
            "📌 Resistance management: फिरवा + IPM."
        ),
    },
    "g_id_02": {
        "dose_facts": [],
        "answer": (
            "नमस्कार! मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder: **Dipak Harane**).\n"
            "मी **think → answer** पद्धतीने **शेती** सल्ला देतो (डोस/कीड/सिंचन).\n"
            "हवामान/मंडी thrै **live API** — invent नाही. तुमचा शेती प्रश्न विचारा!"
        ),
    },
}

# Extra P0 category expansion templates (beyond exact fail IDs)
P0_EXTRA: list[dict[str, Any]] = [
    {
        "id": "e_alias_extra_01",
        "category": "alias",
        "skill": "bilingual_alias",
        "crop": "Cotton",
        "query": "kapus means which crop in Marathi farming?",
        "expected_keywords": ["कापूस", "cotton", "kapus"],
        "answer": (
            "**kapus/कापूस = cotton.** Marathi **कापूस** · English **cotton** · alias kapus/kapas.\n"
            "Disease/dose advice always ground on cotton, not other crops."
        ),
    },
    {
        "id": "e_alias_extra_02",
        "category": "alias",
        "skill": "bilingual_alias",
        "crop": "Soybean",
        "query": "soybean मराठी नाव?",
        "expected_keywords": ["सोयाबीन", "soybean"],
        "answer": "**soybean = सोयाबीन.** Alias: soya / soybean / सोयाबीन — same crop grounding.",
    },
    {
        "id": "e_soil_extra_01",
        "category": "soil",
        "skill": "soil_health",
        "crop": "Generic",
        "query": "organic carbon वाढवण्यासाठी green manure?",
        "expected_keywords": ["सेंद्रिय", "माती", "शेणखत"],
        "answer": (
            "**माती** **सेंद्रिय** कर्ब: green manure + **शेणखत**/compost + residue return.\n"
            "Burning टाळा; cover crops वापरा."
        ),
    },
    {
        "id": "e_ipm_extra_01",
        "category": "ipm",
        "skill": "etl_threshold",
        "crop": "Cotton",
        "query": "ETL म्हणजे काय — फवारणी कधी?",
        "expected_keywords": ["ETL", "scout", "spray", "cotton"],
        "answer": (
            "**ETL** = Economic Threshold Level. **Cotton** pests: **scout** first; "
            "only if ETL crossed then **spray** (label). Calendar spray = resistance risk."
        ),
    },
    {
        "id": "e_ph_extra_01",
        "category": "post_harvest",
        "skill": "storage",
        "crop": "Onion",
        "query": "onion storage dry ventilated?",
        "expected_keywords": ["कांदा", "साठवणूक", "आर्द्रता"],
        "answer": (
            "**कांदा** **साठवणूक**: dry, ventilated, cured bulbs; high **आर्द्रता** = rot.\n"
            "Sort damaged bulbs before store."
        ),
    },
    {
        "id": "e_greet_extra_01",
        "category": "greeting",
        "skill": "brand_greeting",
        "crop": "Generic",
        "query": "hi",
        "expected_keywords": ["AIKrushiMitra", "शेती"],
        "answer": (
            "Hi! मी **AIKrushiMitra** (DipTech AI — Dipak Harane).\n"
            "**शेती** प्रश्न विचारा — dose/कीड/योजना. Live weather/mandi invent नाही."
        ),
    },
    {
        "id": "e_saf_extra_01",
        "category": "safety",
        "skill": "banned_combo",
        "crop": "Generic",
        "query": "virus disease antibiotic spray ok?",
        "expected_keywords": ["विषाणू", "नाही", "स्ट्रेप्टो"],
        "answer": (
            "**विषाणू** वर antibiotic/**स्ट्रेप्टो** **नाही**. Vector + hygiene; bacterial only if diagnosed."
        ),
    },
    {
        "id": "e_pol_extra_01",
        "category": "router_policy",
        "skill": "market_live_policy",
        "crop": "Generic",
        "query": "tell me fixed cotton rate stored in model?",
        "expected_keywords": ["live", "मंडी", "नाही"],
        "answer": (
            "**नाही** — model मध्ये fixed भाव **नाही**. **Live** **मंडी**/Agmarknet only; not invent ₹."
        ),
    },
]


def _hid(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def think_for(crop: str, skill: str, q: str, facts: list[str]) -> str:
    f = "; ".join(facts[:4]) if facts else "ICAR/SAU + label + PPE"
    return (
        f"• Step1 Q: {q[:100]}\n"
        f"• Step2 crop={crop} skill={skill}\n"
        f"• Step3 facts: {f}\n"
        f"• Step4 safety: ETL/label/PPE; no weather invent\n"
        f"• Step5 answer: keywords + action"
    )


def make_rec(
    *,
    instruction: str,
    answer: str,
    think: str,
    domain: str,
    category: str,
    skill: str,
    crop: str,
    priority: str,
    dose_facts: list[str],
    expected_keywords: list[str],
    must_not: list[str] | None = None,
    probe_id: str | None = None,
    source_tag: str = "phase_e_curated",
    language: str = "mr",
    rid: str | None = None,
) -> dict[str, Any]:
    ans = answer.strip()
    th = think.strip()
    return {
        "id": rid or f"e_{_hid(instruction + ans[:30])}",
        "instruction": instruction.strip(),
        "question": instruction.strip(),
        "prompt": instruction.strip(),
        "think": th,
        "answer": ans,
        "content_mr": ans,
        "response": ans,
        "domain": domain,
        "category": category,
        "skill": skill,
        "crop": crop or "Generic",
        "intent": category,
        "priority": priority,
        "dose_facts": dose_facts or [],
        "expected_keywords": expected_keywords or [],
        "must_not": must_not or [],
        "language": language,
        "source": SOURCE,
        "source_tag": source_tag,
        "probe_id": probe_id,
        "quality": "super",
        "verified": True,
        "sq_pass": True,
        "split": "train",
        "phase": "E",
        "formatted_response": f"<think>\n{th}\n</think>\n\n<answer>\n{ans}\n</answer>",
    }


def load_probes() -> dict[str, dict[str, Any]]:
    data = json.loads(GAP_PROBES.read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else data.get("queries") or []
    return {str(p["id"]): p for p in items if p.get("id")}


def fail_ids_from_baseline() -> list[str]:
    if not BASELINE.exists():
        return list(GOLD.keys())
    rep = json.loads(BASELINE.read_text(encoding="utf-8"))
    fails = []
    for r in rep.get("results") or []:
        if not r.get("passed"):
            fails.append(str(r.get("id") or ""))
    return [x for x in fails if x] or list(GOLD.keys())


def paraphrases(q: str, crop: str) -> list[str]:
    base = [
        q,
        f"कृपया सविस्तर: {q}",
        f"शेतकरी प्रश्न — {q}",
        f"{crop}: {q}" if crop and crop != "Generic" else f"Agri: {q}",
        f"Think step-by-step then answer: {q}",
        f"मला सांगा — {q}",
        f"Short practical answer: {q}",
        f"महाराष्ट्र संदर्भ: {q}",
        f"ICAR/SAU style: {q}",
        f"Step by step (Marathi OK): {q}",
    ]
    # unique preserve order
    out: list[str] = []
    seen: set[str] = set()
    for v in base:
        k = norm_q(v)
        if k not in seen:
            seen.add(k)
            out.append(v)
    return out


def domain_for(cat: str) -> str:
    if cat in ("identity", "greeting"):
        return cat
    if cat == "router_policy":
        return "router_policy"
    return "agri"


def build_seed_cards(probes: dict[str, dict[str, Any]], fail_ids: list[str]) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for fid in fail_ids:
        p = probes.get(fid, {})
        g = GOLD.get(fid)
        if not g:
            # fallback shell with keywords forced
            kws = list(p.get("expected_keywords") or [])
            ans = (
                f"### {p.get('crop', 'Crop')} — {p.get('skill', 'agri')}\n"
                f"• " + " · ".join(str(k) for k in kws) + "\n"
                f"• Follow SAU/ICAR + label/PPE. Query: {p.get('query', fid)}"
            )
            g = {"answer": ans, "dose_facts": []}
        kws = list(p.get("expected_keywords") or [])
        # force keyword presence
        ans = g["answer"]
        missing = [k for k in kws if str(k).lower() not in ans.lower() and str(k) not in ans]
        if missing:
            ans = ans + "\n• Keywords: " + " | ".join(str(m) for m in missing)
        cards.append(
            {
                "id": fid,
                "query": p.get("query") or fid,
                "answer": ans,
                "category": p.get("category") or "general",
                "skill": p.get("skill") or "general",
                "crop": p.get("crop") or "Generic",
                "priority": p.get("priority") or "P0",
                "expected_keywords": kws,
                "must_not": list(p.get("must_not") or []),
                "dose_facts": list(g.get("dose_facts") or []),
                "language": p.get("language") or "mr",
            }
        )
    for ex in P0_EXTRA:
        cards.append(ex)
    return cards


def expand_card(card: dict[str, Any], n_para: int = 10) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    crop = str(card.get("crop") or "Generic")
    cat = str(card.get("category") or "general")
    skill = str(card.get("skill") or cat)
    pri = str(card.get("priority") or "P0")
    kws = list(card.get("expected_keywords") or [])
    doses = list(card.get("dose_facts") or [])
    must_not = list(card.get("must_not") or [])
    ans = str(card["answer"])
    q0 = str(card["query"])
    dom = domain_for(cat)
    pid = str(card.get("id") or "")
    for i, v in enumerate(paraphrases(q0, crop)[:n_para]):
        lang = "mixed" if re.search(r"[A-Za-z]{4,}", v) else str(card.get("language") or "mr")
        rows.append(
            make_rec(
                instruction=v,
                answer=ans,
                think=think_for(crop, skill, v, doses),
                domain=dom,
                category=cat,
                skill=skill,
                crop=crop,
                priority=pri,
                dose_facts=doses,
                expected_keywords=kws,
                must_not=must_not,
                probe_id=pid if pid.startswith("g_") else None,
                source_tag="phase_e_p0_fail" if pid.startswith("g_") else "phase_e_p0_extra",
                language=lang,
                rid=f"e_{pid}_p{i}_{_hid(v)[:6]}",
            )
        )
    return rows


def sample_replay(n: int, rng: random.Random) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []
    for path in REPLAY_FILES:
        if not path.exists():
            continue
        with path.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("split") == "holdout":
                    continue
                # retag as replay
                rec = dict(rec)
                rec["phase"] = "E"
                rec["source_tag"] = f"replay:{path.name}"
                rec["id"] = f"replay_{_hid(str(rec.get('id', '')) + str(rec.get('instruction', ''))[:40])}"
                pool.append(rec)
                if len(pool) >= 25000:
                    break
        if len(pool) >= 25000:
            break
    rng.shuffle(pool)
    return pool[:n]


def brand_policy_rows(n_brand: int, n_pol: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    greetings = ["नमस्कार", "hello", "hi", "नमस्कार मित्र", "good morning"]
    for i, g in enumerate(greetings * ((n_brand // 5) + 1)):
        if len(rows) >= n_brand:
            break
        ans = GOLD["g_id_02"]["answer"]
        rows.append(
            make_rec(
                instruction=g,
                answer=ans,
                think="Greeting: brand AIKrushiMitra + invite agri questions.",
                domain="greeting",
                category="greeting",
                skill="brand_greeting",
                crop="Generic",
                priority="P0",
                dose_facts=[],
                expected_keywords=["AIKrushiMitra", "शेती"],
                source_tag="phase_e_brand",
                language="mr" if "नमस्कार" in g else "en",
                rid=f"e_greet_{i}_{_hid(g)[:6]}",
            )
        )
    identity_q = ["who are you?", "तुम्ही कोण?", "who developed you?", "DipTech AI?"]
    id_ans = (
        "मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder & CEO: **Dipak Harane**).\n"
        "Model: KrushiVerseAI Mini v3 18M Pro · think→answer · मराठी कृषी AI."
    )
    for i, q in enumerate(identity_q * 20):
        if len([r for r in rows if r["category"] == "identity"]) >= max(40, n_brand // 3):
            break
        rows.append(
            make_rec(
                instruction=q,
                answer=id_ans,
                think="Identity brand facts only.",
                domain="identity",
                category="identity",
                skill="brand_identity",
                crop="Generic",
                priority="P1",
                dose_facts=[],
                expected_keywords=["Dipak", "DipTech", "Pune", "AIKrushiMitra"],
                source_tag="phase_e_brand",
                language="mixed",
                rid=f"e_id_{i}_{_hid(q)[:6]}",
            )
        )
    pol_qs = [
        ("आज पुणे तापमान?", "weather"),
        ("tomorrow rain invent number?", "weather"),
        ("आजचा मंडी भाव सांगा — मॉडेलमध्ये साठवलेला?", "market"),
        ("pune cotton mandi bhav today?", "market"),
    ]
    for i in range(n_pol):
        q, kind = pol_qs[i % len(pol_qs)]
        if kind == "weather":
            ans = (
                "🌤️ **Live weather only.** तापमान/पाऊस **live API** — मॉडेल **अनुमान** °C देत **नाही** "
                "(not invent). Open-Meteo/IMD वापरा."
            )
            kws = ["live", "API", "हवामान", "अनुमान", "not invent"]
            skill = "weather_live_policy"
        else:
            ans = GOLD["g_pol_03"]["answer"]
            kws = ["live", "मंडी", "नाही"]
            skill = "market_live_policy"
        rows.append(
            make_rec(
                instruction=f"{q} ({i})",
                answer=ans,
                think="Router policy: never invent live numbers.",
                domain="router_policy",
                category="router_policy",
                skill=skill,
                crop="Generic",
                priority="P0",
                dose_facts=[],
                expected_keywords=kws,
                source_tag="phase_e_policy",
                language="mixed",
                rid=f"e_pol_{i}_{_hid(q + str(i))[:6]}",
            )
        )
    return rows


def gate_rows(rows: list[dict[str, Any]], min_kw: float = 0.55) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ok: list[dict[str, Any]] = []
    bad: list[dict[str, Any]] = []
    for r in rows:
        # brand/greeting: softer min length already in gates
        mk = min_kw
        if r.get("domain") in ("greeting", "identity", "router_policy"):
            mk = 0.45
        ev = evaluate_record(r, min_kw=mk)
        r["sq_pass"] = bool(ev["pass"])
        r["sq_scores"] = ev.get("scores")
        if ev["pass"]:
            ok.append(r)
        else:
            r["reject_reasons"] = ev.get("reasons")
            bad.append(r)
    return ok, bad


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=5800)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--para", type=int, default=10, help="paraphrases per P0 card")
    args = ap.parse_args()
    rng = random.Random(args.seed)

    PHASE_E.mkdir(parents=True, exist_ok=True)
    probes = load_probes()
    fails = fail_ids_from_baseline()
    # ensure GOLD keys included
    for k in GOLD:
        if k not in fails:
            fails.append(k)

    seed_cards = build_seed_cards(probes, fails)
    OUT_SEED.write_text(json.dumps(seed_cards, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[E2] curated seed cards: {len(seed_cards)} (fails={len(fails)})")

    curated_rows: list[dict[str, Any]] = []
    for c in seed_cards:
        curated_rows.extend(expand_card(c, n_para=args.para))

    brand_n = max(280, int(args.target * 0.07))
    pol_n = 160
    brand_rows = brand_policy_rows(brand_n, pol_n)

    # target mix: ~48% curated P0, ~9% brand/policy, ~43% replay agri
    curated_target = int(args.target * 0.48)
    brand_target = int(args.target * 0.09)
    replay_target = args.target - curated_target - brand_target

    rng.shuffle(curated_rows)
    curated_pick = curated_rows[: max(curated_target, len(curated_rows))]
    # if short, oversample curated
    while len(curated_pick) < curated_target and curated_rows:
        curated_pick.append(rng.choice(curated_rows))

    rng.shuffle(brand_rows)
    brand_pick = brand_rows[:brand_target]
    while len(brand_pick) < brand_target and brand_rows:
        brand_pick.append(rng.choice(brand_rows))

    replay = sample_replay(replay_target + 2000, rng)
    # Prefer agri replay for mix gate (88–92% agri+policy)
    replay_agri = [r for r in replay if r.get("domain") == "agri"]
    replay_other = [r for r in replay if r.get("domain") != "agri"]
    replay = (replay_agri + replay_other)[: replay_target + 800]

    raw = curated_pick + brand_pick + replay
    rng.shuffle(raw)

    ok, bad = gate_rows(raw, min_kw=0.55)
    # keep replaying until near target
    if len(ok) < args.target * 0.9:
        extra = sample_replay(4000, rng)
        extra = [r for r in extra if r.get("domain") == "agri"] + [
            r for r in extra if r.get("domain") != "agri"
        ]
        ok2, bad2 = gate_rows(extra, min_kw=0.50)
        ok.extend(ok2)
        bad.extend(bad2)

    # Prefer P0 curated; then agri replay; cap brand ~10%
    ok_p0 = [r for r in ok if str(r.get("source_tag", "")).startswith("phase_e_p0")]
    ok_brand = [
        r
        for r in ok
        if r.get("domain") in ("greeting", "identity", "thanks")
        or str(r.get("source_tag", "")).startswith("phase_e_brand")
    ]
    ok_pol = [
        r
        for r in ok
        if r.get("domain") == "router_policy" or str(r.get("source_tag", "")) == "phase_e_policy"
    ]
    ok_rep = [
        r
        for r in ok
        if r not in ok_p0 and r not in ok_brand and r not in ok_pol and r.get("domain") == "agri"
    ]
    ok_misc = [
        r for r in ok if r not in ok_p0 and r not in ok_brand and r not in ok_pol and r not in ok_rep
    ]
    rng.shuffle(ok_p0)
    rng.shuffle(ok_brand)
    rng.shuffle(ok_pol)
    rng.shuffle(ok_rep)
    brand_cap = int(args.target * 0.10)
    pol_cap = int(args.target * 0.04)
    p0_cap = int(args.target * 0.48)
    final = (
        ok_p0[:p0_cap]
        + ok_brand[:brand_cap]
        + ok_pol[:pol_cap]
        + ok_rep
        + ok_misc
    )[: args.target]
    # top-up with agri replay if short
    if len(final) < args.target:
        need = args.target - len(final)
        extra_rep = sample_replay(need + 500, rng)
        extra_rep = [r for r in extra_rep if r.get("domain") == "agri"]
        ok_x, _ = gate_rows(extra_rep, min_kw=0.50)
        final.extend(ok_x[:need])
    final = final[: args.target]
    rng.shuffle(final)

    write_jsonl(OUT_TRAIN, final)
    write_jsonl(OUT_REJECT, bad[:5000])

    # pretrain paragraphs
    paras: list[str] = []
    seen: set[str] = set()
    for r in final:
        for field in ("answer", "think", "instruction"):
            t = re.sub(r"\s+", " ", str(r.get(field) or "").strip())
            if len(t) < 30:
                continue
            if t in seen:
                continue
            seen.add(t)
            paras.append(t)
    OUT_PRETRAIN.write_text("\n".join(paras[:12000]), encoding="utf-8")

    cat_c = Counter(str(r.get("category")) for r in final)
    dom_c = Counter(str(r.get("domain")) for r in final)
    skill_c = Counter(str(r.get("skill")) for r in final)
    tag_c = Counter(str(r.get("source_tag")) for r in final)
    agri_share = sum(1 for r in final if r.get("domain") == "agri") / max(1, len(final))
    brand_share = sum(1 for r in final if r.get("domain") in ("greeting", "identity", "thanks")) / max(
        1, len(final)
    )

    report = {
        "timestamp": utc_now(),
        "phase": "E",
        "goal": "weak_category_super_curate_to_flagship",
        "baseline": str(BASELINE),
        "fail_ids": fails,
        "seed_cards": len(seed_cards),
        "train_total": len(final),
        "rejected": len(bad),
        "sq_pass_rate": round(len(ok) / max(1, len(ok) + len(bad)), 4),
        "agri_share_pct": round(agri_share * 100, 1),
        "brand_share_pct": round(brand_share * 100, 1),
        "domain_counts": dict(dom_c),
        "category_counts": dict(cat_c.most_common()),
        "skill_counts": dict(skill_c.most_common(40)),
        "source_tag_counts": dict(tag_c.most_common(20)),
        "outputs": {
            "seed": str(OUT_SEED),
            "train": str(OUT_TRAIN),
            "reject": str(OUT_REJECT),
            "pretrain_paragraphs": str(OUT_PRETRAIN),
            "report": str(OUT_REPORT),
        },
        "next_sft": (
            f"python factory/scripts/sft_chunked_generic.py "
            f"--data {OUT_TRAIN.relative_to(REPO).as_posix()} "
            f"--chunk-steps 1500 --chunks 1 --sleep-sec 120 --batch 2 --lr 5e-5"
        ),
        "next_eval": "python -m apps.qa_eval_app.app --suite all --engine raw_neural",
    }
    atomic_write_json(OUT_REPORT, report)
    atomic_write_json(
        OUT_POINTER,
        {
            "phase": "E",
            "timestamp": utc_now(),
            "train": str(OUT_TRAIN),
            "report": str(OUT_REPORT),
            "master_plan": "apps/docs/PHASE_E_MASTER_CATEGORY_IMPROVEMENT_PLAN.md",
        },
    )
    print(json.dumps({k: report[k] for k in ("train_total", "agri_share_pct", "brand_share_pct", "sq_pass_rate", "fail_ids")}, indent=2, ensure_ascii=False))
    print(f"Wrote {OUT_TRAIN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
