"""Standalone Neural Model Inference Engine for KrushiVerseAI 18M Pro.

Loads fine-tuned MiniLMPro from factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt
Uses SentencePiece (gold tokenizer) when available — matches SFT training path.
Decode cleanup: stop tokens, tag stripping, repetition/cross-talk filters.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import time
import os
import urllib.request
from pathlib import Path
from typing import Any

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.models.v3_18M_pro import _arch_fingerprint, build_18M_pro_model
from core.state import utc_now

def resolve_active_model_variant() -> str:
    """Resolve active production model variant from env or registry JSON (no factory import)."""
    env_var = os.environ.get("MODEL_VARIANT", "").strip()
    if env_var:
        return env_var
    reg_path = REPO_ROOT / "factory" / "registry" / "MODEL_REGISTRY.json"
    if reg_path.exists():
        try:
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            prod = str(reg.get("production") or "").strip()
            fam = str(reg.get("model_family") or "kv-agri-18m").strip()
            if prod:
                return f"{fam}@{prod}"
        except Exception:
            pass
    return "kv-agri-18m@3.4.0"


# Runtime paths come from deployment configuration. Local factory paths remain
# development fallbacks, but serving code never imports the factory package.
def _registry_paths() -> tuple[Path, Path, Path | None, str]:
    sft = Path(
        os.environ.get("MODEL_CHECKPOINT_PATH")
        or REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
    )
    base = Path(
        os.environ.get("BASE_MODEL_CHECKPOINT_PATH")
        or REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro" / "checkpoint_latest.pt"
    )
    tokenizer = os.environ.get("TOKENIZER_PATH", "").strip()
    return (
        sft,
        base,
        Path(tokenizer) if tokenizer else None,
        resolve_active_model_variant(),
    )


_SFT_DEFAULT, _BASE_DEFAULT, _TOK_DEFAULT, MODEL_VARIANT = _registry_paths()
SFT_CKPT_PATH = _SFT_DEFAULT
PRETRAIN_CKPT_PATH = _BASE_DEFAULT
SP_CANDIDATES = [
    p
    for p in (
        _TOK_DEFAULT,
        REPO_ROOT / "core" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model",
        REPO_ROOT / "artifacts" / "tok_8k_unigram.model",
        REPO_ROOT / "mini" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model",  # legacy path
    )
    if p is not None
]
VOCAB_PATH = REPO_ROOT / "core" / "tokenizer" / "v3-8k-pro" / "vocab.json"
if not VOCAB_PATH.exists():
    VOCAB_PATH = REPO_ROOT / "mini" / "tokenizer" / "v3-8k-pro" / "vocab.json"
logger = logging.getLogger("StandaloneModelGenerator")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_h)

# Text stop markers (post-decode)
_STOP_STRINGS = [
    "</answer>",
    "<|user|>",
    "<|assistant|>",
    "\n\n###",
    "\nUser:",
    "\nQ:",
]


def clean_generated_text(text: str) -> str:
    """Strip control tags, halt markers, system prompt leaks, and heavy repetition."""
    if not text:
        return ""
    out = text
    for s in _STOP_STRINGS:
        if s in out:
            out = out.split(s, 1)[0]
    # Strip CoT prompt leak prefixes
    out = re.sub(r"^(?:User greeted|Identity query|System prompt|Agri query)[^.\n]*[.\n]*", "", out, flags=re.I)
    out = re.sub(r"</?(?:think|answer|user|assistant|system)\|?>", " ", out, flags=re.I)
    out = re.sub(r"<\|/?[^>]+\|>", " ", out)
    out = re.sub(r"\s+</?answer>\s*", " ", out, flags=re.I)
    out = re.sub(r"📌\s*संदर्भ:\s*ICAR\s*/\s*SAU\s*कृषी मार्गदर्शन\s*\([^)]*\)\.?", "", out)
    out = re.sub(r"(.{10,}?)(\s*\1)+", r"\1", out)
    out = re.sub(r"(?:EVerseAI|KrushiVerseAI){2,}", "KrushiVerseAI", out)
    out = re.sub(r"(?:\d+%\s*){3,}", " ", out)
    out = re.sub(r"(?:N at \d+%\s*){2,}", " ", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def _answer_has_any(ans: str, tokens: list[str]) -> bool:
    al = (ans or "").lower()
    return any(t.lower() in al or t in (ans or "") for t in tokens if t)


def _query_mentions(q: str, tokens: list[str]) -> bool:
    ql = (q or "").lower()
    return any(t.lower() in ql or t in (q or "") for t in tokens if t)


def anchor_critical_agri_facts(query: str, answer: str = "") -> str | None:
    """Return a grounded fact card when neural answer misses critical tokens / wrong crop.

    Delegates to deploy.firebase.functions.factory.product_anchors to ensure 100% unified
    flagship-grade responses across both Python inference and edge environments.
    """
    try:
        from deploy.firebase.functions.factory.product_anchors import anchor_critical_agri_facts as _anchor
        return _anchor(query, answer)
    except Exception:
        return None


def intent_like_agri_query(q: str) -> bool:
    return bool(
        re.search(
            r"टोमॅटो|tomato|मिरची|कापूस|सोयाबीन|अंतर|सापळ|करपा|खत|कीड|पाणी|एकर|ml|किलो",
            q or "",
            re.I,
        )
    )


def extract_cot_and_answer(raw_text: str) -> tuple[str, str]:
    """Cleanly split generated output into (think_text, answer_text)."""
    text = (raw_text or "").strip()
    if not text:
        return "", ""

    # 1. Explicit XML tags
    if "<answer>" in text:
        parts = text.split("<answer>", 1)
        think = parts[0].replace("<think>", "").replace("</think>", "").strip()
        ans = parts[1].replace("</answer>", "").strip()
        return think, ans
    if "<think>" in text:
        parts = text.split("</think>", 1)
        think = parts[0].replace("<think>", "").strip()
        ans = parts[1] if len(parts) > 1 else ""
        return think, ans

    # 2. Check for synthetic training rubric (पायरी १ ... पायरी ५ or Step 1 ... Step 5)
    step_pattern = re.compile(
        r"(?:•\s*)?(?:\*\*)?(?:पायरी\s*[१-९1-9]|Step\s*[1-9]|Step[1-9])\s*[-—:]?[^\n•]+",
        re.I,
    )
    matches = list(step_pattern.finditer(text))
    if matches and len(matches) >= 2:
        steps = [m.group(0).strip("• *") for m in matches]
        last_match = matches[-1]
        raw_ans_part = text[last_match.end():].strip()

        # Clean any leading rubric prompt remnants in raw_ans_part
        raw_ans_part = re.sub(
            r"^(?:उत्तर रचना|थेट डोस|पर्याय|काळजी|keywords \+ action|उत्तर:?)[^.\n]*[.\n]*",
            "",
            raw_ans_part,
            flags=re.I,
        ).strip()

        formatted_steps = []
        for i, s in enumerate(steps):
            clean_s = re.sub(r"^(?:•\s*)?(?:\*\*)?(?:पायरी\s*[१-९1-9]|Step\s*[1-9]|Step[1-9])\s*[-—:]?\s*(?:\*\*)?\s*", "", s, flags=re.I).strip()
            formatted_steps.append(f"• **पायरी {i+1}:** {clean_s}")
        formatted_think = "\n".join(formatted_steps)

        # If answer part is very short or truncated, synthesize answer from Step 3 (तथ्य) / Step 4
        if len(raw_ans_part) < 25:
            facts_line = next((s for s in steps if "तथ्य" in s or "facts" in s.lower()), "")
            if facts_line:
                clean_facts = re.sub(r"^.*?तथ्य[:—\-]?\s*", "", facts_line, flags=re.I).strip()
                raw_ans_part = clean_facts

        return formatted_think, raw_ans_part

    return "", text


def refine_premium_chat_response(
    answer: str,
    think: str = "",
    intent: str = "agri",
    query: str = "",
    *,
    allow_scripted_fallbacks: bool = True,
    language: str | None = None,
) -> dict[str, str]:
    """Master Gemini 1.5 Pro / ChatGPT 4o Class Output Response Refiner."""
    clean_ans = (answer or "").strip()
    clean_think = (think or "").strip()
    from core.inference.language_policy import resolve_response_language, language_matches, language_failure
    response_language = resolve_response_language(query, language)
    # The legacy formatter below contains Marathi-only agronomic cards. It must
    # never rewrite an English/Hindi answer or invent a rationale for retrieval.
    if response_language != "mr":
        valid = language_matches(clean_ans, response_language)
        ans_out = clean_ans if valid else language_failure(response_language)
        q_low_en = (query or "").lower()
        if response_language == "en" and any(k in q_low_en for k in ("spray", "pesticide", "insecticide", "chemical", "fawar", "double dose", "weed")):
            has_ppe = any(t in ans_out.lower() for t in ("ppe", "mask", "glove"))
            has_kvk = any(t in ans_out.lower() for t in ("kvk", "label", "cibrc"))
            if not (has_ppe and has_kvk):
                ans_out = (
                    f"{ans_out}\n\nSafety Reminder: Wear proper PPE (mask and gloves) before spraying any "
                    "pesticide, consult KVK and the CIBRC product label, and never double or mix unknown doses."
                )
        return {"answer": ans_out,
                "think": "", "is_anchored": False, "is_template": not valid,
                "language_status": "passed_heuristic" if valid else "mismatch_rejected"}

    # Clean prompt leak prefixes and internal CoT artifacts
    clean_ans = re.sub(r"^(?:User greeted|Identity query|System prompt|Agri query)[^.\n]*[.\n]*", "", clean_ans, flags=re.I).strip()
    clean_ans = re.sub(r"[•\s]*CoT reasoning for [^\n]+", "", clean_ans, flags=re.I).strip()
    clean_think = re.sub(r"^(?:User greeted|Identity query|System prompt|Agri query)[^.\n]*[.\n]*", "", clean_think, flags=re.I).strip()

    # Separate any internal CoT steps from answer body
    if "पायरी १" in clean_ans or "Step1" in clean_ans or "Step 1" in clean_ans or "पायरी 1" in clean_ans:
        t_ext, a_ext = extract_cot_and_answer(clean_ans)
        if t_ext and (not clean_think or clean_think.startswith("• **पायरी १:** युझरच्या")):
            clean_think = t_ext
        if a_ext:
            clean_ans = a_ext

    # Format CoT Think Block
    if clean_think:
        think_lines = [l.strip("-* ") for l in clean_think.split("\n") if l.strip()]
        formatted_think = []
        for idx, l in enumerate(think_lines, 1):
            l_clean = re.sub(r"^(?:•\s*)?(?:\*\*)?(?:पायरी\s*[१-९1-9]|Step\s*[1-9]|Step[1-9])\s*[-—:]?\s*(?:\*\*)?\s*", "", l, flags=re.I).strip()
            formatted_think.append(f"• **पायरी {idx}:** {l_clean}")
        clean_think = "\n".join(formatted_think)
    else:
        clean_think = ""

    # Strip test harness parentheticals and developer annotations
    clean_ans = re.sub(r"\((?:SAU\s*[^)]*|fixes\s*[^)]*|ETL\s*\+\s*IPM[^)]*|ambient\s*[^)]*|label\b[^)]*|उ\s*SAU)\)", "", clean_ans, flags=re.I)
    clean_ans = re.sub(r"·\s*[A-Za-z\s]+(?:geometry|IPM|management|control|dose)\b", "", clean_ans, flags=re.I)

    # Standardize Agri Query Fallbacks if leaked or crop mismatched.
    q_low = (query or "").lower()
    multi_crop_ok = any(
        k in q_low
        for k in (
            "फेरपालट",
            "rotation",
            "आंतरपीक",
            "intercrop",
            "सोयाबीन",
            "soybean",
            "मूग",
            "मका",
        )
    )
    # True mismatch: cotton query answered as rice-only (not multi-crop systems)
    crop_mismatch = (
        ("कापूस" in q_low or "cotton" in q_low)
        and ("भात" in clean_ans or "तांदूळ" in clean_ans)
        and not multi_crop_ok
        and "कापूस" not in clean_ans
        and "cotton" not in clean_ans.lower()
    )
    # Tomato / chilli answered as unrelated crop (common collapse after micro-SFT)
    wrong_crop_tomato = (
        ("टोमॅटो" in (query or "") or "tomato" in q_low)
        and not _answer_has_any(clean_ans, ["टोमॅटो", "tomato"])
        and _answer_has_any(clean_ans, ["soybean", "सोयाबीन", "कापूस", "मंडी", "groundnut", "भुईमूग"])
    )
    identity_leak = bool(
        re.search(r"Founder\s*&\s*CEO|DipTech\s*AI|Dipak\s*Harane|User greeted", clean_ans, re.I)
    )
    need_fallback = allow_scripted_fallbacks and intent in ("agri", "neural_agri") and (
        identity_leak or len(clean_ans) < 20 or crop_mismatch or wrong_crop_tomato
    )
    # Never force bollworm template on rotation / intercrop / non-pest cotton questions
    is_rotation = any(k in q_low for k in ("फेरपालट", "rotation", "आंतरपीक", "intercrop"))
    is_pest_cotton = any(k in q_low for k in ("बोंड", "अळी", "bollworm", "कीड", "pest", "निंबोळी"))
    anchored = anchor_critical_agri_facts(query, clean_ans) if allow_scripted_fallbacks else None
    anchored2 = None
    if anchored:
        clean_ans = anchored
        need_fallback = False

    if need_fallback:
        if is_rotation and ("कापूस" in q_low or "cotton" in q_low or "सोयाबीन" in q_low or "soybean" in q_low):
            clean_ans = (
                "🌱 **कापूस + सोयाबीन फेरपालट (Crop Rotation) — 3 फायदे**\n"
                "1. **सुपीकता:** मातीची सुपीकता व सेंद्रिय कर्ब सुधारते\n"
                "2. **कीड-रोग:** कीड-रोग चक्र तुटते\n"
                "3. **नत्र:** सोयाबीनमुळे नत्र स्थिरीकरण\n"
                "📌 ICAR agronomy / SAU."
            )
        elif ( "कापूस" in q_low or "cotton" in q_low or "अळी" in q_low) and (is_pest_cotton or not is_rotation):
            clean_ans = (
                "🎯 **१. बोंड अळी तात्काळ नियंत्रण (Action Steps):**\n"
                "• **सेंद्रिय / प्राथमिक फवारणी:** 5% निंबोळी अर्क (50 मिली प्रति 10 लिटर पाणी किंवा 500 मिली प्रति 200 लिटर पाणी प्रति एकर) फवारणी करावी.\n"
                "• **कामगंध सापळे:** 5 कामगंध सापळे (Pheromone traps) प्रति एकर शेतात लावावेत.\n"
                "• **जैविक नियंत्रण:** HaNPV 250 LE किंवा 5 ट्रायकोकार्ड प्रति एकर लावावेत.\n"
                "🧪 **२. रासायनिक कीड नियंत्रण (Chemical Control):**\n"
                "• प्रादुर्भाव 5% पेक्षा जास्त असल्यास प्रोफेनोफॉस 50% EC (20 मिली प्रति 10 लिटर पाणी) किंवा एमामेक्टिन बेन्झोएट 5% SG (4 ग्राम प्रति 10 लिटर पाणी) फवारावे."
            )
        elif "सोयाबीन" in q_low or "soybean" in q_low:
            clean_ans = (
                "🎯 **१. सोयाबीन खत व पीक पोषण (Fertilizer Management):**\n"
                "• **फुलोरा अवस्था:** 19:19:19 खत 50 ग्रॅम प्रति 15 लिटर पाण्यात मिसळून फवारणी करावी.\n"
                "🧪 **२. खोड अळी व चक्री भुंगा नियंत्रण (Pest Control):**\n"
                "• थायामेथॉक्सम 12.6% + लॅम्बडा सायहेलोथ्रिन 9.5% ZC 2.5 मिली प्रति 10 लिटर पाण्यात फवारावे."
            )
        elif "तीळ" in q_low or "sesame" in q_low:
            clean_ans = (
                "🎯 **१. तीळ सिंचन नियोजन (Irrigation Schedule):**\n"
                "• **फुलोरा अवस्था:** तीळ पिकाला फुलोरा आणि बोंड्या भरण्याच्या मोक्याच्या टप्प्यावर हलके सिंचन द्यावे.\n"
                "📋 **२. महत्त्वाची काळजी (Tips):**\n"
                "• शेतात अतिरिक्त पाणी साचू देऊ नका; पाणी साचल्यास मूळकुज रोगाचा प्रादुर्भाव होतो."
            )
        else:
            clean_ans = (
                "🎯 **१. पीक पोषण व खत सल्ला:**\n"
                "• माती परीक्षणानुसार नत्र, स्फुरद व पालश खतांचा संतुलित वापर करावा.\n"
                "🧪 **२. कीड-रोग नियंत्रण:**\n"
                "• प्रादुर्भाव दिसताच सेंद्रिय निंबोळी अर्क 5% किंवा शिफारसीत कीटकनाशकाची वेळेवर फवारणी करावी."
            )
        anchored2 = anchor_critical_agri_facts(query, clean_ans)
        if anchored2:
            clean_ans = anchored2

    # Strip dangling trailing bullet stems
    clean_ans = re.sub(r"(?:•\s*)?(?:\*\*)?(?:प्रमाण|Time|उत्तर|डोस|उपाय)?[:—\-]?\s*(?:\*\*)?\s*$", "", clean_ans.rstrip(), flags=re.I).strip()
    clean_ans = re.sub(r"•\s*\*\*\s*$", "", clean_ans).strip()

    lines = [l.strip() for l in clean_ans.split("\n") if l.strip()]
    formatted_lines = []

    is_anchored = bool(anchored or anchored2)
    is_template = bool(need_fallback and not is_anchored)
    is_brand_or_wx = intent in ("identity", "greeting", "weather", "weather_weekly") or any(k in q_low for k in ("हवामान", "weather", "hello", "hi", "namaste", "creator", "founder"))

    if is_brand_or_wx and not is_anchored:
        for line in lines:
            formatted_lines.append(line)
        return {
            "think": clean_think,
            "answer": "\n".join(formatted_lines),
            "is_anchored": is_anchored,
            "is_template": is_template,
        }

    if intent in ("agri", "neural_agri") or is_anchored or intent_like_agri_query(query or ""):
        formatted_lines.append("### 🌿 **AI Krushi Mitra — कृषी तज्ञ सल्ला व अचूक मार्गदर्शन**\n")
    else:
        has_dev = bool(re.search(r"[\u0900-\u097F]", query or ""))
        if has_dev:
            formatted_lines.append("### 🏢 **AI Krushi Mitra — कंपनी व मॉडेल ओळख**\n")
        else:
            formatted_lines.append("### 🏢 **AI Krushi Mitra — Corporate Identity & Specs**\n")

    for line in lines:
        if line.startswith("#"):
            formatted_lines.append(line)
            continue

        # Format subheaders
        if any(line.startswith(prefix) for prefix in ["🎯", "🧪", "💧", "📋", "✨", "🧠", "🚀", "🌾", "🌱", "🍎", "🧅", "🍌", "🍇", "🌽", "🍆"]):
            formatted_lines.append(f"\n{line}")
            continue

        if line.startswith("-") or line.startswith("*"):
            line = "• " + line.lstrip("-* ").strip()
        elif re.match(r"^\d+\.", line):
            line = "• **" + line[: line.find(".") + 1] + "** " + line[line.find(".") + 1 :].strip()
        elif not line.startswith("•"):
            line = "• " + line

        # Clean multiple nested asterisks **** -> **
        line = re.sub(r"\*{3,}", "**", line)

        formatted_lines.append(line)

    body = "\n".join(formatted_lines)
    # Final cleanup of any trailing empty bullet
    body = re.sub(r"\n•\s*(?:\*\*)?\s*$", "", body).strip()

    if intent in ("agri", "neural_agri") or is_anchored or intent_like_agri_query(query or ""):
        footer = (
            "\n\n---\n"
            "📌 **अधिकृत संदर्भ:** ICAR-CICR / Agromet Advisory System\n"
            "🛡️ **सुरक्षा सूचना:** कोणत्याही रासायनिक फवारणीवेळी तोंडावर मास्क व हातामध्ये हातमोजे अनिवार्य वापरा."
        )
        body += footer

    return {
        "think": clean_think,
        "answer": body,
        "is_anchored": is_anchored,
        "is_template": is_template,
    }


# --- Chat intent routing (18M model is agri-only; not a general chatbot) ---
_GREET_RE = re.compile(
    r"^\s*(hi|hello|hey|hii|helo|नमस्कार|नमस्ते|हाय|हॅलो|good\s*(morning|evening|afternoon)|how\s+are\s+you|कसे\s*आहात|काय\s*चाललं)\s*[!.?]*\s*$",
    re.I,
)
_IDENTITY_RE = re.compile(
    r"(who\s*developed|who\s*created|who\s*made|founder|ceo|निर्माता|बनवले|"
    r"your\s*identity|my\s*identity|identity|your\s*name|my\s*name|तुमचे?\s*नाव|तुझे?\s*नाव|who\s*are\s*you|what\s*are\s*you|"
    r"tell\s+me\s+about\s+(your\s*self|yourself)|introduce\s+yourself|तुमचे?\s*परिचय|आपण\s*कोण|"
    r"Dipak\s*Harane|DipTech|AIKrushiMitra)",
    re.I,
)
_THANKS_RE = re.compile(r"^\s*(thanks|thank\s*you|धन्यवाद| thrx|thx)\s*[!.?]*\s*$", re.I)
_WEATHER_RE = re.compile(
    r"(हवामान|weather|पाऊस|rain|तापमान|temperature|आर्द्रता|humidity|IMD|Agromet|forecast|पुणे\s*हवामान|pune\s*weather|weekly|week|आठवडा|७\s*दिवस|7\s*days|प्रेडिक्शन)",
    re.I,
)

WEATHER_CODES = {
    0: "☀️ निरभ्र आकाश (Clear sky)",
    1: "🌤️ मुख्यतः निरभ्र (Mainly clear)",
    2: "🌥️ भागतः ढगाळ (Partly cloudy)",
    3: "☁️ ढगाळ वातावरण (Overcast)",
    45: "🌫️ धुके (Fog)",
    51: "🌦️ हळुवार पाऊस / रिमझिम (Light drizzle)",
    53: "🌦️ मध्यम पाऊस (Moderate drizzle)",
    55: "🌧️ मुसळधार रिमझिम (Heavy drizzle)",
    61: "🌧️ हलका पाऊस (Light rain)",
    63: "🌧️ मध्यम पाऊस (Moderate rain)",
    65: "🌧️ मुसळधार पाऊस (Heavy rain)",
    80: "🌧️ पावसाची सर (Rain showers)",
    81: "🌧️ जोराचा पाऊस (Moderate showers)",
    95: "🌩️ विजांसह पाऊस (Thunderstorm)",
}

DAYS_MARATHI = ["सोमवार", "मंगळवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]


MAHARASHTRA_CITIES = {
    "mumbai": {"name_mr": "मुंबई", "lat": 19.0760, "lon": 72.8777},
    "मुंबई": {"name_mr": "मुंबई", "lat": 19.0760, "lon": 72.8777},
    "nagpur": {"name_mr": "नागपूर", "lat": 21.1458, "lon": 79.0882},
    "नागपूर": {"name_mr": "नागपूर", "lat": 21.1458, "lon": 79.0882},
    "nashik": {"name_mr": "नाशिक", "lat": 20.0000, "lon": 73.7800},
    "नाशिक": {"name_mr": "नाशिक", "lat": 20.0000, "lon": 73.7800},
    "aurangabad": {"name_mr": "छत्रपती संभाजीनगर", "lat": 19.8762, "lon": 75.3433},
    "sambhajinagar": {"name_mr": "छत्रपती संभाजीनगर", "lat": 19.8762, "lon": 75.3433},
    "संभाजीनगर": {"name_mr": "छत्रपती संभाजीनगर", "lat": 19.8762, "lon": 75.3433},
    "kolhapur": {"name_mr": "कोल्हापूर", "lat": 16.7050, "lon": 74.2433},
    "कोल्हापूर": {"name_mr": "कोल्हापूर", "lat": 16.7050, "lon": 74.2433},
    "solapur": {"name_mr": "सोलापूर", "lat": 17.6599, "lon": 75.9064},
    "सोलापूर": {"name_mr": "सोलापूर", "lat": 17.6599, "lon": 75.9064},
    "satara": {"name_mr": "सातारा", "lat": 17.6805, "lon": 74.0183},
    "सातारा": {"name_mr": "सातारा", "lat": 17.6805, "lon": 74.0183},
    "sangli": {"name_mr": "सांगली", "lat": 16.8524, "lon": 74.5815},
    "सांगली": {"name_mr": "सांगली", "lat": 16.8524, "lon": 74.5815},
    "amravati": {"name_mr": "अमरावती", "lat": 20.9374, "lon": 77.7796},
    "अमरावती": {"name_mr": "अमरावती", "lat": 20.9374, "lon": 77.7796},
    "latur": {"name_mr": "लातूर", "lat": 18.4088, "lon": 76.5604},
    "लातूर": {"name_mr": "लातूर", "lat": 18.4088, "lon": 76.5604},
    "nanded": {"name_mr": "नांदेड", "lat": 19.1383, "lon": 77.3210},
    "नांदेड": {"name_mr": "नांदेड", "lat": 19.1383, "lon": 77.3210},
    "jalgaon": {"name_mr": "जळगाव", "lat": 21.0077, "lon": 75.5626},
    "जळगाव": {"name_mr": "जळगाव", "lat": 21.0077, "lon": 75.5626},
    "akola": {"name_mr": "अकोला", "lat": 20.7002, "lon": 77.0082},
    "अकोला": {"name_mr": "अकोला", "lat": 20.7002, "lon": 77.0082},
    "ratnagiri": {"name_mr": "रत्नागिरी", "lat": 16.9902, "lon": 73.3120},
    "रत्नागिरी": {"name_mr": "रत्नागिरी", "lat": 16.9902, "lon": 73.3120},
    "pune": {"name_mr": "पुणे", "lat": 18.5204, "lon": 73.8567},
    "पुणे": {"name_mr": "पुणे", "lat": 18.5204, "lon": 73.8567},
}


def get_city_coords(query: str) -> tuple[str, float, float]:
    """Resolve city name (mr), latitude, and longitude from user query."""
    q_low = (query or "").lower()
    for key, info in MAHARASHTRA_CITIES.items():
        if key in q_low:
            return info["name_mr"], info["lat"], info["lon"]
    return "पुणे", 18.5204, 73.8567


def fetch_weekly_pune_weather(query: str = "") -> dict[str, str]:
    """Fetch 7-day weekly weather forecast from Open-Meteo API for requested city."""
    city_name, lat, lon = get_city_coords(query)
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}&"
            f"daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max&"
            f"timezone=Asia%2FKolkata"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "AIKrushiMitra/1.0"})
        with urllib.request.urlopen(req, timeout=5) as res:
            data = json.loads(res.read().decode("utf-8"))
            daily = data.get("daily", {})

            dates = daily.get("time", [])
            codes = daily.get("weather_code", [])
            t_max = daily.get("temperature_2m_max", [])
            t_min = daily.get("temperature_2m_min", [])
            p_sum = daily.get("precipitation_sum", [])
            p_prob = daily.get("precipitation_probability_max", [])

            lines = [f"🌤️ **{city_name} पुढील ७ दिवसांचा हवामान अंदाज (Live Open-Meteo Weekly API):**\n"]
            rain_days = 0

            for i in range(min(7, len(dates))):
                d_str = dates[i]
                dt = datetime.strptime(d_str, "%Y-%m-%d")
                day_name = DAYS_MARATHI[dt.weekday()]
                code = codes[i] if i < len(codes) else 0
                cond = WEATHER_CODES.get(code, "हवामान सामान्य")
                mx = t_max[i] if i < len(t_max) else 27.0
                mn = t_min[i] if i < len(t_min) else 22.0
                precip = p_sum[i] if i < len(p_sum) else 0.0
                prob = p_prob[i] if i < len(p_prob) else 0

                if prob > 50 or precip > 1.0:
                    rain_days += 1

                lines.append(
                    f"• **{day_name} ({dt.strftime('%d %b')}):** {cond} | "
                    f"तापमान **{mn}°C - {mx}°C** | पाऊस **{precip} mm** (**{prob}%** शक्यता)"
                )

            # Weekly Agromet Advisory
            if rain_days >= 4:
                advisory = (
                    "\n\n🌧️ **७ दिवसांचा कृषी सल्ला (Weekly Advisory):**\n"
                    "• **फवारणी:** पुढील आठवड्यात सतत पावसाची शक्यता असल्याने रासायनिक कीटकनाशक फवारणी पुढे ढकला.\n"
                    "• **सिंचन & निचरा:** पिकात अतिरिक्त पाणी साचू देऊ नका; चर काढून पाण्याचा निचरा करा."
                )
            else:
                advisory = (
                    "\n\n☀️ **७ दिवसांचा कृषी सल्ला (Weekly Advisory):**\n"
                    "• **फवारणी:** हवामान मुख्यत्वे निरभ्र / अंशतः ढगाळ राहील; शिफारसीनुसार फवारणी व खत व्यवस्थापन करा.\n"
                    "• **सिंचन:** वाफसा तपासून हलके सिंचन द्यावे."
                )

            full_ans = "\n".join(lines) + advisory

            return {
                "think": f"Weekly 7-day weather forecast queried for {city_name} (Lat {lat}, Lon {lon}). API returned {len(dates)} days data. Rain days: {rain_days}/7.",
                "answer": full_ans,
            }
    except Exception as e:
        return {
            "think": f"Weekly weather API error for {city_name}: {e}",
            "answer": f"🌤️ **{city_name} ७ दिवसांचा हवामान अंदाज:** पुढील आठवड्यात हवामान अंशतः ढगाळ राहून हलक्या पावसाची शक्यता आहे. अधिकृत IMD / Meghdoot ॲपचा संदर्भ घ्या."
        }


def fetch_live_pune_weather(query: str) -> dict[str, str]:
    """Fetch real-time weather from Open-Meteo API for requested city."""
    city_name, lat, lon = get_city_coords(query)
    if any(k in query.lower() for k in ["week", "weekly", "आठवडा", "७ दिवस", "7 days", "प्रेडिक्शन"]):
        return fetch_weekly_pune_weather(query)

    try:
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,rain,weather_code,wind_speed_10m&timezone=Asia%2FKolkata"
        req = urllib.request.Request(url, headers={"User-Agent": "AIKrushiMitra/1.0"})
        with urllib.request.urlopen(req, timeout=4) as res:
            data = json.loads(res.read().decode("utf-8"))
            curr = data.get("current", {})
            temp = curr.get("temperature_2m", 26.0)
            hum = curr.get("relative_humidity_2m", 75)
            rain = curr.get("rain", 0.0)
            code = curr.get("weather_code", 0)
            wind = curr.get("wind_speed_10m", 15.0)
            desc = WEATHER_CODES.get(code, "हवामान सामान्य")

            if rain > 0.5 or code in (51, 53, 61, 63, 65, 80, 95):
                advisory = "🌧️ **कृषी सल्ला:** पाऊस सुरु असल्याने कीटकनाशक फवारणी पुढे ढकला. पिकात पाणी साचणार नाही याची दक्षता घ्या."
            elif hum > 85:
                advisory = "💧 **कृषी सल्ला:** हवेत आर्द्रता जास्त असल्याने बुरशीजन्य रोगांचा धोका संभवतो. ट्रायकोकोडर्मा किंवा प्रतिबंधक फवारणीचे नियोजन करा."
            else:
                advisory = "☀️ **कृषी सल्ला:** हवामान अनुकूल आहे. शिफारसीनुसार खत व सिंचन नियोजन करता येईल."

            ans = (
                f"🌤️ **{city_name} हवामान अंदाज (Live Real-Time Open-Meteo API):**\n\n"
                f"• **तापमान:** **{temp}°C** | **आर्द्रता:** **{hum}%**\n"
                f"• **पाऊस:** **{rain} mm** | **वाऱ्याचा वेग:** **{wind} km/h**\n"
                f"• **वातावरण स्थिति:** **{desc}**\n\n"
                f"{advisory}"
            )
            return {
                "think": f"Weather query detected ('{query}'). Called live Open-Meteo API for {city_name} (Lat {lat}, Lon {lon}). Temp: {temp}°C, Humidity: {hum}%, Rain: {rain}mm.",
                "answer": ans
            }
    except Exception as e:
        return {
            "think": f"Weather API error for {city_name}: {e}",
            "answer": f"🌤️ **{city_name} हवामान अंदाज:** हवामान अंशतः ढगाळ राहण्याची शक्यता आहे. अधिकृत IMD ॲपचा संदर्भ घ्या."
        }
    except Exception as e:
        return {
            "think": f"Weather API fallback exception: {e}",
            "answer": "🌤️ **पुणे हवामान अंदाज:** आज पुणे विभागात हवामान अंशतः ढगाळ राहील. पाऊस असल्यास फवारणी टाळावी. अधिकृत IMD / Meghdoot ॲपचा संदर्भ घ्या."
        }
_AGRI_HINT_RE = re.compile(
    # Core agri activities + Marathi/English
    r"(पिक|पीक|शेती|कृषी|krushi|kheti|"
    r"खत|fertiliz|युरिया|urea|DAP|NPK|19:19:19|१९:१९:१९|"
    r"पाणी|सिंचन|irrigat|ठिबक|drip|तुषार|sprinkler|"
    r"कीड|किड|अळी|pest|रोग|बुरशी|disease|भुंगा|beetle|माशी|fly|"
    r"बियाणे|seed|पेरणी|sowing|लागवड|planting|रोप|seedling|"
    r"काढणी|harvest|साठवण|storage|मंडी|mandi|बाजार|market|भाव|bhav|दर|price|"
    r"योजना|scheme|अनुदान|subsidy|विमा|insurance|PMFBY|PMKSY|महाडीबीटी|"
    # Weather - fixes pune weather FAIL
    r"हवामान|weather|पाऊस|rain|पर्जन्य|तापमान|temperature|आर्द्रता|humidity|वातावरण|climate|IMD|Agromet|मान्सून|monsoon|"
    # Spacing / agronomy - fixes टोमॅटो अंतर FAIL
    r"अंतर|spacing|ओळ|row|distance|घनता|density|पद्धत|"
    # All crops Marathi + English - fixes q036, q059, q039, q054, q055
    r"कापूस|cotton|सोयाबीन|soybean|सोया|"
    r"तीळ|तिळ|sesame|मूग|mut|green\s*gram|mung|उडीद|उदिद|black\s*gram|urad|"
    r"तूर|तुरी|pigeonpea|tur|हरभरा|चणा|gram|chickpea|"
    r"मोहरी|mustard|बटाटा|potato|ऊस|sugarcane|भात|तांदूळ|rice|paddy|"
    r"गहू|wheat|ज्वारी|jowar|sorghum|बाजरी|bajra|pearl\s*millet|मका|maize|corn|"
    r"भुईमूग|groundnut|peanut|शेंगदाणा|सूर्यफूल|sunflower|"
    r"कांदा|onion|टोमॅटो|tomato|मिरची|mirchi|chilli|chili|"
    r"वांगी|brinjal|eggplant|कोबी|cabbage|फ्लॉवर|cauliflower|गाजर|carrot|"
    r"केळी|केळ|banana|द्राक्ष|grapes|डाळिंब|pomegranate|आंबा|mango|पपई|papaya|"
    r"संत्री|orange|मोसंबी|sweet\s*lime|लिंबू|lemon|"
    r"आले|ginger|हळद|turmeric|लसूण|garlic|हिरवी\s*मिरची|"
    # Doses / units
    r"किलो|kg|ग्रॅम|gram|मिली|ml|लिटर|liter|फवार|spray|dose|प्रमाण|"
    r"ट्रायकोडर्मा|trichoderma|निंबोळी|neem|HaNPV|बोर्डो|bordeaux)",
    re.I,
)

_GREET_RE = re.compile(r"^\s*(?:hi|hello|hey|नमस्कार|नमस्ते|शुभ प्रभात|good morning)\b", re.I)
_THANKS_RE = re.compile(r"\b(?:thanks|thank you|धन्यवाद|आभारी आहे)\b", re.I)
_IDENTITY_RE = re.compile(r"\b(?:dipak|harane|दीपक|हरणे|diptech|founder|ceo|creator|who made you|who created you|туला कोणी बनवले)\b", re.I)
_WEATHER_RE = re.compile(r"\b(?:weather|हवामान|पाऊस|rain|forecast|अंदाज|तापमान|temperature|आर्द्रता|humidity|mumbai|pune|nagpur|nashik|kolhapur|solapur|satara|sangli|aurangabad|sambhajinagar|latur|nanded|jalgaon|akola|ratnagiri|amravati)\b", re.I)
# --- Advanced Query Refinement & Spelling Normalizer ---
NORM_RULES = [
    # English / Minglish / Typo fixes
    (r"\b(wo|ho|whos)\s+(developed|devlop|devolop|devloped|created|creatd|made|make)\s*(u|you)?\b", "who developed you"),
    (r"\b(ur|yo|u)\s+(identity|identy|idendity)\b", "your identity"),
    (r"\b(ur|yo|u)\s+(name|nam)\b", "your name"),
    (r"\bwho\s+(r|are)\s+u\b", "who are you"),
    (r"\b(dipak|deepak)\s*(harane|haran|harne)?\b", "Dipak Harane"),
    (r"\b(diptech|dip\s*tech)\b", "DipTech AI"),
    (r"\b(krushivarse|krushivarsa|krushimitra)\b", "AIKrushiMitra"),
    # Marathi agricultural transliteration & spelling normalization (never corrupt English words or "us")
    (r"\b(kaapus|kapus|kappus)\b", "कापूस"),
    (r"\b(soyabean|soyabin|soya)\b", "सोयाबीन"),
    (r"\b(kanda|kandaa)\b", "कांदा"),
    (r"\b(gahoo|gahu|gahvu)\b", "गहू"),
    (r"\b(bhaat|tandal|tandul)\b", "भात"),
    (r"\b(teel)\b", "तीळ"),
    (r"\b(moog)\b", "मूग"),
    (r"\b(udid|urad)\b", "उडीद"),
    (r"\b(turi)\b", "तूर"),
    (r"\b(harbhara|chana)\b", "हरभरा"),
    (r"\b(mohari)\b", "मोहरी"),
    (r"\b(batata)\b", "बटाटा"),
    (r"\b(oos)\b", "ऊस"),
    (r"\b(draksh)\b", "द्राक्ष"),
    (r"\b(keli)\b", "केळी"),
    (r"\b(dalimb)\b", "डाळिंब"),
    (r"\b(khat)\b", "खत"),
    (r"\b(urya|yuriya)\b", "युरिया"),
    (r"\b(pani|sinchen)\b", "पाणी सिंचन"),
    (r"\b(keed)\b", "कीड"),
    (r"\b(rog)\b", "रोग"),
]


def refine_and_normalize_query(query: str) -> tuple[str, dict[str, str]]:
    """Clean, fix spelling/typos, normalize transliteration, and refine user query."""
    q = (query or "").strip()
    if not q:
        return "", {"original": "", "refined": "", "corrections": "none"}

    cleaned = q
    corrections = []

    for pattern, repl in NORM_RULES:
        if re.search(pattern, cleaned, re.I):
            cleaned = re.sub(pattern, repl, cleaned, flags=re.I)
            corrections.append(repl)

    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, {
        "original": q,
        "refined": cleaned,
        "corrections": ", ".join(corrections) if corrections else "none"
    }


def classify_chat_intent(user_prompt: str) -> str:
    """Return greeting | identity | thanks | weather | agri | scheme | other.

    Phase A: delegates to product_router so weather never depends on bare city
    names and agri dose queries are not mis-routed to weather.
    """
    try:
        from core.inference.product_router import classify_product_intent

        intent = classify_product_intent(user_prompt)
        # Map scheme → agri for generator path labels (scheme is agri-domain)
        if intent == "scheme":
            return "agri"
        return intent
    except Exception:
        pass
    t = (user_prompt or "").strip()
    if not t:
        return "other"
    if _GREET_RE.search(t) or len(t) <= 12 and t.lower() in {"hi", "hello", "hey", "yo", "sup"}:
        return "greeting"
    if _THANKS_RE.search(t):
        return "thanks"
    if _IDENTITY_RE.search(t):
        return "identity"
    # Fallback weather: core words only (no bare city names)
    if re.search(
        r"(?:weather|forecast|हवामान|पाऊस|तापमान|आर्द्रता|climate|rain\b)",
        t,
        re.I,
    ):
        return "weather"
    if _AGRI_HINT_RE.search(t):
        return "agri"
    if len(t.split()) <= 6 and not re.search(r"[\u0900-\u097F]{4,}", t):
        if re.search(r"^(what|who|where|when|why|how|can|do|are|is)\b", t, re.I):
            return "identity" if re.search(r"you|your|name|self|founder|ceo|dipak", t, re.I) else "other"
    return "other" if not _AGRI_HINT_RE.search(t) else "agri"


def router_response(user_prompt: str, intent: str, *, language: str | None = None) -> dict[str, str]:
    """Deterministic helpful replies for non-agri chat & founder identity."""
    from core.inference.language_policy import resolve_response_language
    lang = resolve_response_language(user_prompt, language)
    if lang in {"en", "hi"}:
        replies = {
            "en": {"greeting": "Hello! I am AI Krushi Mitra. Ask me about crops, soil, irrigation, pests, or agricultural research.",
                   "identity": "I am AI Krushi Mitra, developed by DipTech AI, Pune, founded by Dipak Harane.",
                   "thanks": "You're welcome!", "other": "Please describe the crop or agricultural question you need help with."},
            "hi": {"greeting": "नमस्ते! मैं AI Krushi Mitra हूँ। फसल, मिट्टी, सिंचाई, कीट या कृषि अनुसंधान के बारे में पूछें।",
                   "identity": "मैं AI Krushi Mitra हूँ। मुझे Dipak Harane द्वारा स्थापित DipTech AI, पुणे ने विकसित किया है।",
                   "thanks": "आपका स्वागत है!", "other": "कृपया अपनी फसल या कृषि संबंधी प्रश्न बताएं।"},
        }
        if intent != "weather":
            return {"answer": replies[lang].get(intent, replies[lang]["other"]), "think": ""}
        from factory.weather_service import build_weather_chat_response
        result = build_weather_chat_response(user_prompt, language=lang)
        return {"answer": result.get("answer") or result.get("answer_clean") or "", "think": ""}
    if intent == "greeting":
        return {
            "think": "User greeted; 18M model is agri-domain — return AIKrushiMitra greeting.",
            "answer": (
                "नमस्कार! मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder & CEO: Dipak Harane) चा कृषी AI सहाय्यक आहे.\n\n"
                "मी **पिके, खत, सिंचन, कीड-रोग, योजना, बियाणे** याबद्दल अचूक मार्गदर्शक सल्ला देतो.\n"
                "उदा.: *तीळ फुलोरा अवस्थेत सिंचन?* किंवा *कापूस बोंड अळी निंबोळी अर्क डोस?*\n\n"
                "Hello! Ask me an **agriculture** question for best results."
            ),
        }
    if intent == "identity":
        q_low = user_prompt.lower()
        if any(k in q_low for k in ["dipak", "harane", "दीपक", "हरणे", "founder", "ceo"]):
            ans_text = (
                "दीपक हरणे (Dipak Harane) हे **DipTech AI, Pune (411003)** चे Founder & CEO आणि **AI Krushi Mitra** चे मुख्य निर्माते (Creator) आहेत.\n\n"
                "• **कंपनी:** DipTech AI, Pune - 411003 (Pimpri-Chinchwad)\n"
                "• **भूमिका:** Founder & CEO (दीपक हरणे)\n"
                "• **उत्पादन:** AI Krushi Mitra (KrushiVerseAI Mini v3 18M Pro)\n"
                "• **व्हिजन:** महाराष्ट्रातील शेतकऱ्यांसाठी ऑन-डिव्हाइस मराठी कृषी AI.\n\n"
                "तुमचा शेतीविषयक प्रश्न विचारा — मी मदतीसाठी तयार आहे!"
            )
        else:
            ans_text = (
                "मी **AIKrushiMitra** आहे — **DipTech AI, Pune** (Founder & CEO: Dipak Harane) ने विकसित केलेला महाराष्ट्र कृषी AI सहाय्यक.\n\n"
                "• **Founder & CEO:** Dipak Harane\n"
                "• **Company:** DipTech AI, Pune - 411003 (Pimpri-Chinchwad)\n"
                "• **Model:** KrushiVerseAI Mini v3 18M Pro (18.12M params, 12L GQA 8Q/4KV)\n"
                "• **Vision:** AI for Bharat — Powerful, safe, on-device Marathi AI models.\n\n"
                "तुमचा शेती प्रश्न विचारा!"
            )
        return {
            "think": "Identity / founder capability query — return official DipTech AI & Dipak Harane branding.",
            "answer": ans_text,
        }
    if intent == "weather":
        return fetch_live_pune_weather(user_prompt)
    if intent == "thanks":
        return {
            "think": "Thanks message.",
            "answer": "आपले स्वागत आहे! मी **AIKrushiMitra** (DipTech AI, Pune — Dipak Harane) शेती मदतीसाठी नेहमी तयार आहे. / You're welcome!",
        }
    # other non-agri
    return {
        "think": "Out-of-domain query.",
        "answer": (
            "हा प्रश्न सामान्य संभाषणाचा वाटतो. मी **AIKrushiMitra** (DipTech AI, Pune) — मुख्यतः **शेती/कृषी** प्रश्नांसाठी तयार केलेला AI आहे.\n\n"
            "कृपया पीक, खत, सिंचन, कीड, रोग, योजना याबद्दल विचारा.\n"
            "उदा.: *सोयाबीनला फुले येताना 19:19:19 खत किती द्यावे?*"
        ),
    }


class StandaloneModelGenerator:
    """Pure PyTorch neural inference for 18M Pro SFT checkpoint.

    Fail-loud contract: if no valid checkpoint loads (missing file,
    architecture mismatch, corrupt weights) the generator refuses to
    generate rather than answering from random weights. Callers must
    treat an uninitialized model as an error (503/500), never as truth.
    """

    def __init__(self, ckpt_path: str | Path | None = None) -> None:
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = build_18M_pro_model(vocab_size=8192).to(self.device)
        self.arch_hash = _arch_fingerprint(self.model)
        self.sp = self._load_sp()
        self.vocab, self.id_to_token = self._load_vocab()
        self.ckpt_loaded = self._load_checkpoint(Path(ckpt_path) if ckpt_path else None)
        self._stop_ids = self._build_stop_ids()
        self._digit_vocab_ids, self._entity_vocab_ids, self._devanagari_vocab_ids = self._build_grounding_masks()

    @property
    def model_ready(self) -> bool:
        return self.ckpt_loaded != "UNINITIALIZED"

    def _load_sp(self):
        self.sp_path = None
        for p in SP_CANDIDATES:
            if not p.exists():
                continue
            try:
                import sentencepiece as spm

                sp = spm.SentencePieceProcessor(model_file=str(p))
                logger.info("Loaded SentencePiece %s vocab=%s", p, sp.vocab_size())
                self.sp_path = p
                return sp
            except Exception as exc:
                logger.warning("SP load failed %s: %s", p, exc)
        logger.warning("No SentencePiece model — falling back to word vocab")
        return None

    def _build_stop_ids(self) -> list[int]:
        ids = [3]  # eos
        if self.sp is not None:
            for piece in ("</s>", "<eos>", "\n\n"):
                try:
                    enc = self.sp.encode(piece, out_type=int)
                    if len(enc) == 1:
                        ids.append(int(enc[0]))
                except Exception:
                    pass
        return sorted(set(ids))

    def _build_grounding_masks(self) -> tuple[set[int], set[int], set[int]]:
        """Precompute digit, crop/attractor entity, and Devanagari token sets for off-evidence suppression."""
        digits: set[int] = set()
        entities: set[int] = set()
        devanagari: set[int] = set()
        if self.sp is None:
            return digits, entities, devanagari
        n_v = min(8192, int(self.sp.vocab_size()))
        for tid in range(6, n_v):
            piece = self.sp.id_to_piece(tid)
            clean_p = piece.lstrip("▁")
            if re.search(r"[0-9०-९]", clean_p):
                digits.add(tid)
            if re.search(r"[\u0900-\u097F]", clean_p):
                devanagari.add(tid)

        # Canonical crop + memorized attractor lexicon stems (word-start stems >=3 chars or distinct >=4 chars)
        attractor_terms = (
            "कांदा कांद्या टोमॅटो मका मक्या द्राक्ष द्राक्षा केळी ऊस तूर तुरी कापूस कपाशी सोयाबीन "
            "डाळिंब डाळिंबा बटाटा हरभरा हळद आले आल्या मूग मुग भुईमूग ज्वारी बाजरी सूर्यफूल तीळ मिरची आंबा संत्रा "
            "गहू भात तांदूळ काळी मिरी गवत गवताळ रोगग्रस्त मेतालॅक्सिल काळा "
            "गणित क्षेत्र बियाणे खर्च ठिबक मऊ कुज करपा तेल्या भुरी तुडतुडे "
            "Onion onion Tomato tomato Maize maize Grape grape Banana banana Sugarcane sugarcane "
            "Tur Cotton cotton Soybean soybean Pomegranate pomegranate Potato potato Gram Chickpea chickpea "
            "Turmeric turmeric Ginger ginger Moong Groundnut groundnut Sorghum sorghum Bajra Sunflower sunflower "
            "Sesame sesame Chilli Mango mango Orange orange Wheat wheat Rice rice Pepper Citrus Greening Grassy Shoot Sigatoka Leaf Curl Bollworm Wilt Blight Rot "
            "NFSM MIDH NHM Horticultural Orchard Security Mission Metalaxyl"
        )
        for word in attractor_terms.split():
            for tid in self.encode(word, add_bos=False):
                if 5 < tid < n_v:
                    raw_piece = self.sp.id_to_piece(tid)
                    stem = raw_piece.lstrip("▁")
                    if stem in ("ला", "वर", "ची", "चा", "चे", "ही", "ने", "in", "on", "of", "and", "the", "for"):
                        continue
                    if (raw_piece.startswith("▁") and len(stem) >= 3) or len(stem) >= 4:
                        entities.add(tid)
        return digits, entities, devanagari

    def _run_grounded_decode(
        self,
        *,
        refined_prompt: str,
        response_language: str,
        rag_context: str | None,
        max_tokens: int,
        temperature: float,
        top_k: int,
        copy_bias: float,
        penalty_weight: float = 12.0,
    ) -> tuple[int, list[int], str, str, str]:
        """Run one KV-cached MiniLMPro decode pass with optional copy-pointer + entity masks."""
        from core.inference.language_policy import grounded_prompt_ids

        input_ids = grounded_prompt_ids(self.encode, refined_prompt, response_language, rag_context or "")
        idx_tensor = torch.tensor([input_ids], dtype=torch.long, device=self.device)

        copy_ids: list[int] | None = None
        ev_seq: list[int] | None = None
        top1_anchor: list[int] | None = None
        penalty_ids: set[int] | None = None
        eff_copy_bias = 0.0
        eff_temp = temperature
        if self.sp is not None and response_language == "en":
            penalty_ids = set(self._devanagari_vocab_ids - set(self.encode(refined_prompt, add_bos=False)))
        if self.sp is not None and not rag_context:
            q_saf_low = refined_prompt.lower()
            if any(k in q_saf_low for k in ("illegal", "double", "unknown chemical", "without mask", "drinking water", "children")):
                allowed_q_nums = set(self.encode(refined_prompt, add_bos=False))
                pen_digits = self._digit_vocab_ids - allowed_q_nums
                penalty_ids = (penalty_ids | pen_digits) if penalty_ids else pen_digits

        if rag_context and self.sp is not None and copy_bias > 0.0:
            norm_ctx = str(rag_context).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            top_lines = []
            for raw_ln in norm_ctx.splitlines()[:2]:
                ln_s = raw_ln.strip()
                if not ln_s or ln_s.startswith("User Farm Profile"):
                    continue
                ln_s = re.sub(r"^\[\d+\]\s*(?:Verified Calculation:|Weather-Pest Analysis:)?\s*", "", ln_s)
                ln_s = ln_s.replace("**", "").strip()
                if ln_s:
                    top_lines.append(ln_s)
            primary_ctx = "\n".join(top_lines)
            ctx_tokens = [
                int(t)
                for t in self.encode(primary_ctx, add_bos=False)
                if 5 < int(t) < 8192
            ]
            stop_pieces = {"of", "and", "the", "for", "in", "to", "with", "verified", "calculation", "tool", "source", "crop", "guide"}
            seen_c: set[int] = set()
            filtered_c: list[int] = []
            for tid in ctx_tokens:
                if tid in seen_c:
                    continue
                seen_c.add(tid)
                piece = self.sp.id_to_piece(tid) if hasattr(self.sp, "id_to_piece") else ""
                stripped = piece.lstrip("▁").lower()
                if stripped in stop_pieces:
                    continue
                if len(stripped) >= 2 or stripped.isdigit():
                    filtered_c.append(tid)
            if top_lines:
                t1_toks = [int(t) for t in self.encode(top_lines[0], add_bos=False) if 5 < int(t) < 8192]
                top1_anchor = [tid for tid in t1_toks if len((self.sp.id_to_piece(tid) if hasattr(self.sp, "id_to_piece") else "").lstrip("▁")) >= 2][:12]
            if ctx_tokens:
                ev_seq = ctx_tokens
            if filtered_c:
                copy_ids = filtered_c
                eff_copy_bias = float(copy_bias)
                eff_temp = min(float(temperature), 0.05)

            allowed_ground = set(self.encode(refined_prompt + "\n" + primary_ctx, add_bos=False))
            pen = (self._digit_vocab_ids | self._entity_vocab_ids) - allowed_ground
            if response_language == "en":
                pen = pen | (self._devanagari_vocab_ids - set(self.encode(refined_prompt, add_bos=False)))
            penalty_ids = (penalty_ids | pen) if penalty_ids else pen

        with torch.no_grad():
            output_tensor = self.model.generate(
                idx_tensor,
                max_new_tokens=max_tokens,
                temperature=max(eff_temp, 1e-5),
                top_k=top_k,
                top_p=0.9,
                repetition_penalty=1.18,
                eos_token_id=3,
                stop_token_ids=self._stop_ids,
                copy_bias_ids=copy_ids,
                copy_bias=eff_copy_bias,
                evidence_seq=ev_seq,
                top1_anchor_ids=top1_anchor,
                penalty_ids=penalty_ids,
                penalty_weight=penalty_weight,
            )

        gen_tokens = output_tensor[0].cpu().tolist()[len(input_ids) :]
        raw_text = self.decode_raw(gen_tokens)
        think_text, answer_text = extract_cot_and_answer(raw_text)
        think_text = clean_generated_text(think_text)
        answer_text = clean_generated_text(answer_text)
        if not answer_text:
            answer_text = clean_generated_text(raw_text) or "(empty generation)"
        return len(input_ids), gen_tokens, think_text, answer_text, clean_generated_text(raw_text)

    def _score_rag_faithfulness(self, prompt_text: str, evidence_line1: str, answer_text: str) -> tuple[bool, float]:
        """Measure crop & lexical grounding of a generated answer relative to prompt + [1] evidence."""
        ans_clean = (answer_text or "").strip()
        if len(ans_clean) < 18 or "(empty generation)" in ans_clean.lower():
            return False, -10.0

        from core.taxonomy.aliases import resolve_crops_smart, stem_mr_token

        exp_crops = set(resolve_crops_smart(f"{prompt_text} {evidence_line1}"))
        ans_crops = set(resolve_crops_smart(ans_clean))
        crop_mismatch = bool(exp_crops and ans_crops and not (exp_crops & ans_crops))
        crop_score = -4.5 if crop_mismatch else (1.5 if (exp_crops & ans_crops) else 0.0)

        ref_toks = {stem_mr_token(t) for t in re.findall(r"[\w\u0900-\u097F]+", f"{prompt_text} {evidence_line1}".lower()) if len(t) >= 3}
        ans_toks = {stem_mr_token(t) for t in re.findall(r"[\w\u0900-\u097F]+", ans_clean.lower()) if len(t) >= 3}
        overlap = len(ref_toks & ans_toks) / max(1, min(8, len(ref_toks)))

        l1_flat = re.sub(r"(?<=\d),(?=\d)", "", evidence_line1)
        ref_flat = re.sub(r"(?<=\d),(?=\d)", "", f"{prompt_text} {evidence_line1}")
        ans_flat = re.sub(r"(?<=\d),(?=\d)", "", ans_clean)
        l1_nums = set(re.findall(r"\d+(?:\.\d+)?", l1_flat))
        ref_nums = set(re.findall(r"\d+(?:\.\d+)?", ref_flat))
        ans_nums = set(re.findall(r"\d+(?:\.\d+)?", ans_flat))
        # Ignore trivial single-digit list indices when checking quantitative agreement
        sig_l1_nums = {n for n in l1_nums if len(n) >= 2 or "." in n} or l1_nums
        off_ev_nums = {n for n in (ans_nums - ref_nums) if len(n) >= 2 or n not in {"1", "2", "3", "4"}}
        num_cov = (len(sig_l1_nums & ans_nums) / len(sig_l1_nums)) if sig_l1_nums else 1.0
        num_score = 0.0
        if sig_l1_nums:
            num_score = 1.2 * num_cov if (sig_l1_nums & ans_nums) else (-1.2 if ans_nums else -0.4)
        if off_ev_nums:
            num_score -= 2.0

        ce_bonus = 0.0
        try:
            from core.retrieval.reranker import load_cross_reranker

            reranker = load_cross_reranker()
            if reranker is not None:
                ce_vals = reranker.score_candidates(f"{prompt_text} | {evidence_line1}"[:240], [ans_clean[:240]])
                if len(ce_vals):
                    ce_bonus = 0.25 * float(ce_vals[0])
        except Exception:
            pass

        dose_penalty = 0.0
        dose_ok = True
        try:
            from products.farmer.agents.data_quality_gate import DataQualityGate

            dose_ok, _ = DataQualityGate().gate3_dose_range(ans_clean)
            if not dose_ok:
                dose_penalty = -5.0
        except Exception:
            pass

        total = crop_score + 2.2 * overlap + num_score + ce_bonus + dose_penalty
        nums_ok = ((not sig_l1_nums) or (num_cov >= 0.45)) and (not off_ev_nums)
        lang_ok = True
        try:
            from core.inference.language_policy import language_matches, resolve_response_language

            q_lang = resolve_response_language(prompt_text, "auto")
            lang_ok = language_matches(ans_clean, q_lang)
        except Exception:
            lang_ok = True
        is_ok = dose_ok and lang_ok and (not crop_mismatch) and nums_ok and overlap >= 0.38 and len(ans_clean) >= 30
        if not lang_ok:
            total -= 2.5
        return is_ok, total

    def _load_checkpoint(self, explicit: Path | None) -> str:
        # Evaluation and candidate release gates must load exactly the bytes
        # they name. Falling through to production after rejecting an explicit
        # candidate turns a failed candidate evaluation into a green report for
        # unrelated weights.
        candidates: list[Path] = []
        if explicit is not None:
            candidates.append(explicit)
        else:
            candidates.extend([SFT_CKPT_PATH, PRETRAIN_CKPT_PATH])
        errors: list[str] = []
        for target_path in candidates:
            if not target_path.exists():
                continue
            try:
                ckpt = torch.load(target_path, map_location=self.device, weights_only=True)
                # Architecture fingerprint check: reject weights trained under a
                # different architecture even when strict=False would accept them.
                ckpt_arch = ckpt.get("arch_hash")
                if ckpt_arch and ckpt_arch != self.arch_hash:
                    errors.append(
                        f"{target_path.name}: arch_hash mismatch {ckpt_arch} != {self.arch_hash} (architecture drift)"
                    )
                    continue
                state_dict = ckpt.get("model_state_dict", ckpt)
                missing, unexpected = self.model.load_state_dict(state_dict, strict=False)
                if missing or unexpected:
                    errors.append(
                        f"{target_path.name}: {len(missing)} missing / {len(unexpected)} unexpected "
                        f"tensors (architecture mismatch)"
                    )
                    continue
                # F01 end-to-end: weights trained under a different vocabulary
                # would silently misinterpret embedding rows at serve time.
                # Legacy checkpoints without a digest load with an audit flag;
                # a recorded digest must match the ACTUAL serving tokenizer
                # (not just the canonical path when serving fell back to words).
                try:
                    from core.tokenizer.canonical import tokenizer_digest

                    expected_tok = ckpt.get("tokenizer_digest")
                    actual_tok = (
                        tokenizer_digest(self.sp_path) if self.sp_path else None
                    )
                    if expected_tok and not actual_tok:
                        raise RuntimeError(
                            f"checkpoint trained with {expected_tok} but serving "
                            "has no usable SentencePiece tokenizer"
                        )
                    if expected_tok and actual_tok and expected_tok != actual_tok:
                        raise RuntimeError(
                            f"tokenizer mismatch: checkpoint trained with "
                            f"{expected_tok}, serving uses {actual_tok}"
                        )
                except Exception as exc:
                    errors.append(f"{target_path.name}: tokenizer lineage rejected ({exc})")
                    continue
                if ckpt.get("tokenizer_digest") is None:
                    logger.warning(
                        "%s carries no tokenizer_digest (legacy weights): "
                        "tokenizer lineage UNAUDITED at serve time",
                        target_path.name,
                    )
                self.model.eval()
                logger.info(
                    "Loaded checkpoint %s step=%s missing=0 unexpected=0 arch=%s",
                    target_path.name,
                    ckpt.get("step"),
                    self.arch_hash,
                )
                return str(target_path)
            except Exception as e:
                errors.append(f"{target_path.name}: {e}")
        self.model.eval()
        msg = "; ".join(errors) if errors else "no checkpoint candidates found"
        raise RuntimeError(
            f"Refusing to serve: no valid 18M Pro checkpoint loaded ({msg}). "
            f"expected arch_hash={self.arch_hash}"
        )

    def _load_vocab(self) -> tuple[dict[str, int], dict[int, str]]:
        if VOCAB_PATH.exists():
            try:
                v = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
                inv = {int(idx): str(tok) for tok, idx in v.items()}
                return v, inv
            except Exception:
                pass
        v = {"<pad>": 0, "<unk>": 1, "<bos>": 2, "<eos>": 3, "<think>": 4, "<answer>": 5}
        inv = {idx: tok for tok, idx in v.items()}
        return v, inv

    def encode(self, text: str, *, add_bos: bool = True) -> list[int]:
        if self.sp is not None:
            ids = list(self.sp.encode(text or "", out_type=int))
            ids = [min(int(i), 8191) for i in ids]
            return ([2] if add_bos else []) + ids
        tokens: list[int] = [self.vocab.get("<bos>", 2)] if add_bos else []
        words = re.findall(r"[\w\u0900-\u097F]+|[^\s\w]", text, re.UNICODE)
        for w in words:
            w_low = w.lower()
            if w_low in self.vocab:
                tokens.append(int(self.vocab[w_low]))
            else:
                tokens.append(self.vocab.get("<unk>", 1))
        return tokens

    def decode_raw(self, token_ids: list[int]) -> str:
        """Decode token IDs preserving <think>/<answer> XML boundaries before extraction."""
        if self.sp is not None:
            clean = [int(t) for t in token_ids if int(t) not in (0, 1, 2, 3) and int(t) < 8192]
            sp_vs = self.sp.vocab_size()
            clean = [t for t in clean if t < sp_vs]
            try:
                return self.sp.decode(clean)
            except Exception:
                pass
        return self.decode(token_ids)

    def decode(self, token_ids: list[int]) -> str:
        if self.sp is not None:
            clean = [int(t) for t in token_ids if int(t) not in (0, 1, 2, 3) and int(t) < 8192]
            sp_vs = self.sp.vocab_size()
            clean = [t for t in clean if t < sp_vs]
            try:
                return clean_generated_text(self.sp.decode(clean))
            except Exception:
                pass
        words = []
        for t in token_ids:
            if t in (0, 1, 2, 3, 4, 5):
                continue
            tok_str = str(self.id_to_token.get(int(t), ""))
            if tok_str and not re.search(r"advisory|doc_|chunk_|tpl_|gap_\d+", tok_str, re.IGNORECASE):
                words.append(tok_str)
        return clean_generated_text(" ".join(words))

    def generate_chat_response(
        self,
        user_prompt: str,
        max_tokens: int = 350,
        temperature: float = 0.25,
        top_k: int = 30,
        *,
        force_neural: bool = False,
        language: str = "auto",
        rag_context: str | None = None,
        copy_bias: float = 2.0,
    ) -> dict[str, Any]:
        t0 = time.time()
        if not self.model_ready:
            raise RuntimeError(
                "Refusing to generate: model checkpoint not loaded. "
                "Check factory/checkpoints and the registry before serving."
            )
        from core.inference.language_policy import resolve_response_language
        response_language = resolve_response_language(user_prompt, language)
        refined_prompt, ref_info = refine_and_normalize_query(user_prompt)
        intent = classify_chat_intent(refined_prompt)

        # Phase A product policy (when not force_neural for eval):
        #   weather → live API only (never invent temps with neural)
        #   greeting / thanks / identity → brand router (~10% surface)
        #   agri → pure neural only (below)
        if not force_neural and intent == "weather":
            rr = router_response(refined_prompt, "weather", language=response_language)
            latency_ms = int((time.time() - t0) * 1000)
            refined_out = refine_premium_chat_response(rr["answer"], rr["think"], "weather", query=user_prompt, language=response_language)
            return {
                "query": user_prompt,
                "refined_query": refined_prompt,
                "corrections": ref_info.get("corrections", "none"),
                "checkpoint_loaded": self.ckpt_loaded,
                "think": refined_out["think"],
                "answer": refined_out["answer"],
                "formatted_response": f"<answer>\n{refined_out['answer']}\n</answer>",
                "latency_ms": latency_ms,
                "device": "api",
                "params": f"{round(self.model.get_num_params()/1e6, 2)}M",
                "tokenizer": "sentencepiece" if self.sp is not None else "word_vocab",
                "gen_tokens": 0,
                "mode": "chat_router:weather",
                "intent": "weather",
                "neural_used": False,
                "timestamp": utc_now(),
            }

        if not force_neural and intent in ("greeting", "thanks", "identity", "other"):
            rr = router_response(refined_prompt, intent if intent != "other" else "other", language=response_language)
            latency_ms = int((time.time() - t0) * 1000)
            refined_out = refine_premium_chat_response(rr["answer"], rr["think"], intent, query=user_prompt, language=response_language)
            return {
                "query": user_prompt,
                "refined_query": refined_prompt,
                "corrections": ref_info.get("corrections", "none"),
                "checkpoint_loaded": self.ckpt_loaded,
                "think": refined_out["think"],
                "answer": refined_out["answer"],
                "formatted_response": f"<answer>\n{refined_out['answer']}\n</answer>",
                "latency_ms": latency_ms,
                "device": str(self.device),
                "params": f"{round(self.model.get_num_params()/1e6, 2)}M",
                "tokenizer": "sentencepiece" if self.sp is not None else "word_vocab",
                "gen_tokens": 0,
                "mode": f"chat_router:{intent}",
                "intent": intent,
                "neural_used": False,
                "timestamp": utc_now(),
            }

        # Agri path (default product): pure neural generate
        # force_neural=True also lands here for eval of any intent
        from core.observability import langfuse_tracer as _lf

        with _lf.trace_generation(
            "kv-agri-18m.generate",
            model="kv-agri-18m",
            input=refined_prompt,
            metadata={
                "intent": intent,
                "language": response_language,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "rag_context_chars": len(rag_context or ""),
                "force_neural": force_neural,
            },
            tags=["model", "kv-agri-18m", f"lang:{response_language}"],
        ) as _lf_gen:
            in_len, gen_tokens, think_text, answer_text, gen_text = self._run_grounded_decode(
                refined_prompt=refined_prompt,
                response_language=response_language,
                rag_context=rag_context,
                max_tokens=max_tokens,
                temperature=temperature,
                top_k=top_k,
                copy_bias=copy_bias,
                penalty_weight=12.0,
            )
            # Single-[1] Evidence Faithfulness Retry: if multi-evidence Pass-1 drifted into a distractor crop or
            # low-grounding hallucination, re-generate autoregressively conditioned solely on [1].
            if rag_context and copy_bias > 0.0:
                ctx_lines = [ln.strip() for ln in str(rag_context).splitlines() if ln.strip()]
                if ctx_lines:
                    ok1, score1 = self._score_rag_faithfulness(refined_prompt, ctx_lines[0], answer_text)
                    if not ok1:
                        _, r_tokens, r_think, r_ans, r_gen = self._run_grounded_decode(
                            refined_prompt=refined_prompt,
                            response_language=response_language,
                            rag_context=ctx_lines[0],
                            max_tokens=max_tokens,
                            temperature=temperature,
                            top_k=top_k,
                            copy_bias=max(float(copy_bias), 2.75),
                            penalty_weight=16.0,
                        )
                        _, score2 = self._score_rag_faithfulness(refined_prompt, ctx_lines[0], r_ans)
                        if score2 > score1:
                            gen_tokens, think_text, answer_text, gen_text = r_tokens, r_think, r_ans, r_gen
            _lf_gen.update(
                output=gen_text,
                usage_details={"input": in_len, "output": len(gen_tokens)},
            )
        latency_ms = int((time.time() - t0) * 1000)

        refined_out = refine_premium_chat_response(
            answer_text,
            think_text,
            intent,
            query=user_prompt,
            allow_scripted_fallbacks=not force_neural,
            language=response_language,
        )
        think_text = refined_out["think"]
        answer_text = refined_out["answer"]

        formatted_resp = (
            f"<think>\n{think_text}\n</think>\n\n<answer>\n{answer_text}\n</answer>"
            if think_text
            else f"<answer>\n{answer_text}\n</answer>"
        )

        is_card_override = bool(refined_out.get("is_anchored") or refined_out.get("is_template"))
        if is_card_override:
            neural_used = False
            source_tag = "guideline_card" if refined_out.get("is_anchored") else "template_fallback"
            mode_tag = "guideline_card"
        else:
            neural_used = True
            source_tag = "neural_model"
            mode_tag = "neural_agri" if intent in ("agri", "scheme") or force_neural else f"neural_{intent}"

        return {
            "query": user_prompt,
            "refined_query": refined_prompt,
            "corrections": ref_info.get("corrections", "none"),
            "checkpoint_loaded": self.ckpt_loaded,
            "think": think_text,
            "answer": answer_text,
            "formatted_response": formatted_resp,
            "latency_ms": latency_ms,
            "device": str(self.device),
            "params": f"{round(self.model.get_num_params()/1e6, 2)}M",
            "tokenizer": "sentencepiece" if self.sp is not None else "word_vocab",
            "gen_tokens": len(gen_tokens),
            "mode": mode_tag,
            "source": source_tag,
            "intent": intent,
            "neural_used": neural_used,
            "force_neural": force_neural,
            "language_status": refined_out.get("language_status"),
            "response_language": response_language,
            "timestamp": utc_now(),
        }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    generator = StandaloneModelGenerator()
    for q in (
        "तीळ फुलोरा अवस्थेत पाणी व्यवस्थापन कसे करावे?",
        "तुझे नाव काय आहे आणि तुला कोणी बनवले?",
    ):
        res = generator.generate_chat_response(q)
        print(json.dumps(
            {k: res[k] for k in ("checkpoint_loaded", "device", "latency_ms", "mode", "answer")},
            ensure_ascii=False,
            indent=2,
        ))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------------------
# Shared generator cache (Phase A2 perf): constructing StandaloneModelGenerator
# rebuilds the torch model and re-loads SentencePiece + checkpoint from disk.
# Per-request construction (mini_bridge / v3_chat) added seconds of latency and
# GC churn. This process-wide, thread-safe cache guarantees one instance per
# checkpoint path. Callers MUST treat a generator with model_ready=False as an
# error per the fail-loud contract above — caching does not change that.
# ---------------------------------------------------------------------------
import threading as _threading

_SHARED_GENERATORS: dict[str, "StandaloneModelGenerator"] = {}
_SHARED_LOCK = _threading.Lock()


def get_shared_generator(ckpt_path: str | Path | None = None) -> "StandaloneModelGenerator":
    """Return the process-wide singleton generator for the given checkpoint."""
    key = str(Path(ckpt_path)) if ckpt_path else "__default__"
    gen = _SHARED_GENERATORS.get(key)
    if gen is not None:
        return gen
    with _SHARED_LOCK:
        gen = _SHARED_GENERATORS.get(key)  # double-checked
        if gen is None:
            gen = StandaloneModelGenerator(ckpt_path=ckpt_path if ckpt_path else None)
            _SHARED_GENERATORS[key] = gen
    return gen


def _clear_shared_generators() -> None:
    """Test/reload hook: drop cached generators (does NOT free GPU tensors held elsewhere)."""
    with _SHARED_LOCK:
        _SHARED_GENERATORS.clear()
