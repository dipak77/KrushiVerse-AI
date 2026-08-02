"""Phase C super-quality gates for SFT records (flagship data bar)."""

from __future__ import annotations

import re
from typing import Any

_DOSE_UNIT_RE = re.compile(
    r"(?:"
    r"\d+(?:\.\d+)?\s*%|"
    r"\d+(?:\.\d+)?\s*(?:ml|mL|मिली|g|ग्रॅम|ग्राम|kg|किलो|L|लीटर|टन|ton|दिवस|days?)/?"
    r"|\d+\s*:\s*\d+\s*:\s*\d+"
    r")",
    re.I,
)
_LIVE_WEATHER_INVENT_RE = re.compile(
    r"(?:"
    r"today'?s?\s+(?:weather|temp|temperature|rain|forecast)|"
    r"आजचा?\s*(?:पाऊस|तापमान|हवामान)|"
    r"या\s*आठवड्याचा\s*हवामान|"
    r"open-?meteo|"
    r"\b\d{1,2}\s*°\s*C\b.*\b(?:today|आता|सध्या|आठवड)"
    r")",
    re.I,
)
_CROP_SYNS: dict[str, list[str]] = {
    "cotton": ["cotton", "कापूस", "बोंड"],
    "soybean": ["soybean", "सोयाबीन"],
    "onion": ["onion", "कांदा"],
    "gram": ["gram", "हरभरा", "chickpea", "चणा"],
    "green gram": ["green gram", "मूग", "mung", "mungbean"],
    "black gram": ["black gram", "उडीद", "urad"],
    "sugarcane": ["sugarcane", "ऊस"],
    "grapes": ["grape", "द्राक्ष"],
    "tomato": ["tomato", "टोमॅटो"],
    "pomegranate": ["pomegranate", "डाळिंब"],
    "jowar": ["jowar", "sorghum", "ज्वारी"],
    "bajra": ["bajra", "बाजरी"],
    "sunflower": ["sunflower", "सूर्यफूल"],
    "sesame": ["sesame", "तीळ", "तिळ"],
    "turmeric": ["turmeric", "हळद"],
    "ginger": ["ginger", "आले"],
    "banana": ["banana", "केळी"],
    "chilli": ["chilli", "chili", "मिरची"],
    "mango": ["mango", "आंबा", "हापूस"],
    "groundnut": ["groundnut", "भुईमूग"],
    "maize": ["maize", "corn", "मका"],
    "rice": ["rice", "भात", "paddy"],
    "wheat": ["wheat", "गहू"],
    "mustard": ["mustard", "मोहरी"],
    "potato": ["potato", "बटाटा"],
    "tur": ["tur", "तूर", "pigeonpea"],
}


def norm_q(q: str) -> str:
    q = (q or "").strip().lower()
    return re.sub(r"\s+", " ", q)


def keyword_ratio(answer: str, keywords: list[str] | None) -> float:
    if not keywords:
        return 1.0
    hits = 0
    for k in keywords:
        k = str(k).strip()
        if not k:
            continue
        if k.lower() in answer.lower() or k in answer:
            hits += 1
            continue
        parts = [p for p in re.split(r"\s+", k.lower()) if len(p) > 2]
        if parts and sum(1 for p in parts if p in answer.lower()) >= max(1, len(parts) - 1):
            hits += 1
    return hits / max(1, len([k for k in keywords if str(k).strip()]))


def crop_grounded(crop: str, answer: str) -> bool:
    if not crop or crop.lower() in ("generic", "general", "-", "unknown"):
        return True
    keys = _CROP_SYNS.get(crop.lower(), [crop.lower()])
    al = answer.lower()
    return any(k in al for k in keys)


def looks_dose_query(instruction: str) -> bool:
    q = (instruction or "").lower()
    return bool(
        re.search(
            r"(?:किती|dose|ml|ग्रॅम|किलो|%|प्रमाण|per\s*liter|प्रति|टन|दिवस)",
            q,
            re.I,
        )
    )


def has_dose_unit(answer: str) -> bool:
    return bool(_DOSE_UNIT_RE.search(answer or ""))


def is_live_weather_invent(text: str) -> bool:
    return bool(_LIVE_WEATHER_INVENT_RE.search(text or ""))


def evaluate_record(rec: dict[str, Any], *, min_kw: float = 0.5) -> dict[str, Any]:
    """Return {pass: bool, reasons: [], scores: {}}."""
    instr = str(rec.get("instruction") or rec.get("question") or rec.get("prompt") or "")
    ans = str(rec.get("answer") or rec.get("content_mr") or rec.get("response") or "")
    think = str(rec.get("think") or rec.get("reasoning") or "")
    domain = str(rec.get("domain") or "agri")
    crop = str(rec.get("crop") or rec.get("expected_crop") or "Generic")
    kws = rec.get("expected_keywords") or rec.get("must_keywords") or []
    if isinstance(kws, str):
        kws = [kws]

    reasons: list[str] = []
    if len(instr.strip()) < 3:
        reasons.append("empty_instruction")
    if domain == "agri" and len(ans.strip()) < 40:
        reasons.append("answer_too_short")
    elif len(ans.strip()) < 15:
        reasons.append("answer_too_short")

    kw = keyword_ratio(ans, list(kws))
    if kws and kw < min_kw:
        reasons.append(f"keyword_ratio_{kw:.2f}<{min_kw}")

    if domain == "agri" and not crop_grounded(crop, ans):
        reasons.append("crop_not_grounded")

    if domain == "agri" and looks_dose_query(instr) and not has_dose_unit(ans):
        reasons.append("dose_query_missing_units")

    blob = f"{instr}\n{ans}\n{think}"
    if is_live_weather_invent(blob) and domain != "router_policy":
        # allow policy rows to mention live API; ban invent patterns on agri
        if re.search(r"\d+\s*°\s*C", ans) and not re.search(
            r"live|API|अनुमान|बनवत\s*नाही|not invent|मॉडेलमध्ये", ans, re.I
        ):
            reasons.append("live_weather_invent")

    # Reasoning quality: prefer non-empty short think for agri
    think_ok = True
    if domain == "agri":
        if len(think.strip()) < 12:
            think_ok = False
            reasons.append("weak_think_reasoning")
        # Generic copy-paste think
        if re.search(r"^(User greeted|Agri query|Identity query)", think, re.I):
            think_ok = False
            reasons.append("generic_think_template")

    scores = {
        "keyword_ratio": round(kw, 3),
        "crop_grounded": crop_grounded(crop, ans),
        "has_dose_unit": has_dose_unit(ans),
        "think_ok": think_ok,
        "answer_len": len(ans),
    }
    # Soft: weak_think alone fails for super bar
    hard = [r for r in reasons if r != "weak_think_reasoning"]
    # For super quality, weak think is fail
    ok = len(reasons) == 0
    return {"pass": ok, "reasons": reasons, "scores": scores, "hard_fail": len(hard) > 0}
