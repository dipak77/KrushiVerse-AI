"""Trilingual query language detector for Hindi, Marathi, and English (incl. romanized)."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from typing import Dict, List, Optional, Sequence, Tuple


class LanguageCode(str, Enum):
    HI = "hi"
    MR = "mr"
    EN = "en"
    MIXED = "mixed"


@dataclass
class DetectionResult:
    language: LanguageCode
    confidence: float
    scores: Dict[str, float] = field(default_factory=dict)
    script: str = "unknown"
    reasons: List[str] = field(default_factory=list)


_DEV_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_TOKEN_RE = re.compile(r"[A-Za-z]+|[\u0900-\u097F]+")
_INVISIBLE_RE = re.compile(r"[\u200c\u200d]")
_MR_ORTHO_RE = re.compile(r"[ळऱऍॅऑ]")
# Precomposed nukta letters only (U+0958-095F). Do not put ड़/फ़ in a [] class —
# they decompose to ड/फ + nukta and then match every Marathi फ/ड.
_HI_ORTHO_RE = re.compile(r"[\u0958-\u095F]|[\u0921\u0922\u091c\u092b]\u093c")

HINDI_FN: Dict[str, int] = {
    "है": 3, "हैं": 3, "था": 2, "थे": 2, "थी": 2, "हुआ": 2, "हुई": 2, "हुए": 2,
    "क्या": 3, "क्यों": 2, "कैसे": 2, "कहाँ": 2, "यह": 2, "वह": 2,
    "की": 1, "के": 1, "का": 1, "को": 1, "ने": 1, "में": 2, "लिए": 2,
    "और": 2, "नहीं": 3, "भी": 1, "करें": 2, "बताएं": 2, "चाहिए": 3,
    "रहा": 2, "गया": 2, "गई": 2, "होगा": 2, "सकता": 2, "सकते": 2,
    "फसल": 2, "इलाज": 2, "दवाई": 2, "खाद": 1,
}
MARATHI_FN: Dict[str, int] = {
    "आहे": 3, "आहेत": 3, "होता": 2, "होती": 2, "होते": 2, "होणार": 2,
    "काय": 3, "कसे": 2, "कसा": 2, "कशी": 2, "कुठे": 2, "केव्हा": 2, "कधी": 3, "किती": 3,
    "कोणते": 3, "कोणता": 3, "कोणती": 3, "कोणत्या": 3, "व": 1,
    "ची": 1, "चे": 1, "चा": 1, "च्या": 2, "ला": 1, "मध्ये": 2, "साठी": 3, "पासून": 2, "नंतर": 2,
    "आणि": 3, "नाही": 3, "पण": 2, "तर": 1, "करावे": 2, "करावी": 2, "करा": 2, "सांगा": 2, "हवं": 2,
    "द्यावे": 3, "द्यावा": 3, "ठेवावे": 3, "घ्यावी": 3, "वापरावे": 3, "असल्यास": 3,
    "झाला": 2, "झाली": 2, "झाले": 2, "असेल": 2, "शकतो": 2,
    "प्रक्रिया": 2, "प्रमाण": 2, "कमतरता": 3, "लक्षणे": 2, "उपाय": 2, "महत्वाचे": 2, "महत्त्वाचे": 2,
    "योग्य": 1, "एकर": 2, "एकूण": 2, "वाण": 3, "शिफारस": 2, "शिफारसीत": 3, "उदाहरण": 2, "अंदाजे": 2,
    "पिकात": 2, "पिकावर": 2, "पिकाला": 2, "साठवणूक": 3, "लागवड": 2, "पेरणी": 2,
}
HINDI_DOM: Dict[str, int] = {
    "छिड़काव": 2, "दवाई": 2, "सिंचाई": 1, "इल्ली": 2, "सफेद": 1,
    "मक्खी": 1, "झुलसा": 2, "माहू": 2, "रोकथाम": 2, "सुंडी": 2, "कपास": 2,
}
MARATHI_DOM: Dict[str, int] = {
    "फवारणी": 2, "औषध": 2, "सिंचन": 1, "शेती": 2, "अळी": 3, "बोंडअळी": 3,
    "पांढरी": 2, "करपा": 2, "मावा": 2, "तुडतुडे": 3, "बाजारभाव": 2,
    "कपाशी": 3, "कापूस": 2,
}
HINGLISH_FN: Dict[str, int] = {
    "kya": 3, "kaise": 2, "hai": 3, "hain": 3, "nahi": 2, "chahiye": 3,
    "batao": 2, "hoga": 2, "dawa": 1, "dawai": 2, "fasal": 1, "kisan": 1, "ilaj": 2,
}
MR_ROMAN_FN: Dict[str, int] = {
    "kay": 3, "kasa": 2, "kase": 2, "kuthe": 2, "ahe": 3, "aahe": 3, "ahet": 3,
    "sathi": 2, "madhe": 2, "sanga": 2, "zala": 2, "zhala": 2, "pahije": 3,
    "sheti": 2, "shetkari": 2, "pik": 2, "kapus": 2, "kapusavar": 3,
    "aushadh": 2, "ali": 1, "bondali": 2, "padlet": 3, "padla": 2,
}
EN_FN: Dict[str, int] = {
    "the": 2, "is": 2, "are": 2, "what": 2, "how": 2, "why": 2, "and": 2,
    "not": 2, "please": 2, "spray": 2, "fertilizer": 2, "pest": 2, "disease": 2,
    "treatment": 2, "cotton": 1, "soybean": 2,
}

HI_SUFFIXES = ("एगा", "ेगी", "ेंगे", "ूँगा", "वाले", "वाली", "करते", "सकते", "हुए")
MR_SUFFIXES = ("तात", "णार", "ल्यास", "तील", "च्या", "वरील", "मध्ये", "लेला", "ायचे", "तोय", "ऊन", "नंतर", "साठी", "मुळे", "पासून", "ावे", "ावी", "ावा", "ायला", "तील")

_SEED_HI = "यह किसान अपनी फसल में कीटनाशक का छिड़काव कैसे करें दवाई कब डालें मंडी में गेहूं का भाव"
_SEED_MR = "हा शेतकरी आपल्या पिकावर कीटकनाशकाची फवारणी कशी करावी औषध केव्हा टाकावे बाजारभाव कापसाला"


def _trigrams(s: str) -> Counter:
    padded = f" {s} "
    return Counter(padded[i:i + 3] for i in range(len(padded) - 2))


_HI_PROF = _trigrams(_SEED_HI)
_MR_PROF = _trigrams(_SEED_MR)


def _cosine(a: Counter, b: Counter) -> float:
    dot = sum(a[k] * b[k] for k in set(a) & set(b))
    na = sum(v * v for v in a.values()) ** 0.5
    nb = sum(v * v for v in b.values()) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def _nfc(t: str) -> str:
    return unicodedata.normalize("NFC", t or "")


def _script_profile(text: str) -> Tuple[str, int, int]:
    d = len(_DEV_RE.findall(text))
    latin = len(_LATIN_RE.findall(text))
    if d and latin:
        script = "mixed"
    elif d:
        script = "devanagari"
    elif latin:
        script = "latin"
    else:
        script = "other"
    return script, d, latin


def _hits(tokens: Sequence[str], table: Dict[str, int]) -> Tuple[float, List[str]]:
    score = 0.0
    found: List[str] = []
    for tok in tokens:
        key = tok.lower() if tok.isascii() else tok
        weight = table.get(key)
        if weight:
            score += weight
            found.append(tok)
    return score, found


def _suf_hits(tokens: Sequence[str], sufs: Sequence[str]) -> Tuple[float, List[str]]:
    score = 0.0
    found: List[str] = []
    for tok in tokens:
        if len(tok) < 4:
            continue
        for suf in sufs:
            if tok.endswith(suf) and len(tok) - len(suf) >= 2:
                score += 2.0
                found.append(f"{tok}(*{suf})")
                break
    return score, found


@lru_cache(maxsize=4096)
def detect_detailed(text: str) -> DetectionResult:
    raw = _nfc(text)
    if not raw.strip():
        return DetectionResult(LanguageCode.EN, 0.15, {"hi": 0, "mr": 0, "en": 0.1}, "empty", ["empty"])

    clean = _INVISIBLE_RE.sub("", raw.strip())
    script, dev_c, _lat_c = _script_profile(clean)
    tokens = [m.group(0) for m in _TOKEN_RE.finditer(clean)]
    tokens_l = [t.lower() if t.isascii() else t for t in tokens]

    scores = {"hi": 0.0, "mr": 0.0, "en": 0.0}
    reasons = [f"script={script}"]

    if _MR_ORTHO_RE.search(clean):
        scores["mr"] += 5.0
        reasons.append("ortho=mr")
    hi_o = len(_HI_ORTHO_RE.findall(clean)) * 1.5
    scores["hi"] += hi_o
    if hi_o:
        reasons.append(f"hi_ortho={hi_o}")

    hi_f, hi_fh = _hits(tokens, HINDI_FN)
    mr_f, mr_fh = _hits(tokens, MARATHI_FN)
    hi_d, _hi_dh = _hits(tokens, HINDI_DOM)
    mr_d, _mr_dh = _hits(tokens, MARATHI_DOM)
    hi_r, hi_rh = _hits(tokens_l, HINGLISH_FN)
    mr_r, mr_rh = _hits(tokens_l, MR_ROMAN_FN)
    en_f, _en_fh = _hits(tokens_l, EN_FN)
    hi_s, hi_sh = _suf_hits(tokens, HI_SUFFIXES)
    mr_s, mr_sh = _suf_hits(tokens, MR_SUFFIXES)

    scores["hi"] += hi_f + hi_r + 0.6 * hi_d + hi_s
    scores["mr"] += mr_f + mr_r + 0.6 * mr_d + mr_s
    scores["en"] += en_f
    # Sentence-final "का?" / "का महत्वाचे?" in Devanagari is a Marathi yes/no interrogative, not Hindi genitive "का"
    if re.search(r"\sका\s*[?!।]*$", clean) or re.search(r"\sका\s+(?:महत्वाचे|महत्त्वाचे|करावे|वापरावे|गरजेचे)", clean):
        scores["hi"] = max(0.0, scores["hi"] - 1.0)
        scores["mr"] += 3.0
        reasons.append("mr_interrogative_ka")

    if dev_c > 0 and scores["hi"] == 0 and scores["mr"] == 0:
        prof = _trigrams(clean)
        scores["hi"] += _cosine(prof, _HI_PROF)
        scores["mr"] += _cosine(prof, _MR_PROF)
        reasons.append("fallback=trigram")

    if script == "latin" and (hi_r + mr_r + hi_f + mr_f) == 0:
        return DetectionResult(LanguageCode.EN, 0.90, scores, script, reasons + ["latin_no_indo"])

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_lang, top_val = ranked[0]
    second_val = ranked[1][1]
    margin = top_val - second_val
    total = sum(max(v, 0) for v in scores.values()) + 1e-6
    share = max(top_val, 0) / total

    hi_mr_both_strong = (
        (hi_f + hi_r) >= 2.0
        and (mr_f + mr_r) >= 2.0
        and abs(scores["hi"] - scores["mr"]) < 1.5
    )

    if hi_mr_both_strong and max(scores["hi"], scores["mr"]) > scores["en"]:
        lang = LanguageCode.MIXED
        conf = 0.48
        reasons.append("hi_mr_tie=mixed")
    elif top_val <= 0.5:
        if top_val > 0:
            lang = LanguageCode(top_lang)
            conf = 0.45
            reasons.append(f"weak_signal={top_lang}")
        elif dev_c > 0:
            lang = LanguageCode.MIXED
            conf = 0.35
            reasons.append("weak_devanagari=mixed")
        else:
            lang = LanguageCode.EN
            conf = 0.35
            reasons.append("weak_prior=en")
    else:
        lang = LanguageCode(top_lang)
        conf = max(0.5, min(0.98, 0.45 + 0.15 * margin + 0.35 * share))

    for label, hits in (("hi_fn", hi_fh), ("mr_fn", mr_fh), ("hi_rom", hi_rh), ("mr_rom", mr_rh), ("mr_suf", mr_sh), ("hi_suf", hi_sh)):
        if hits:
            reasons.append(f"{label}={hits[:4]}")

    return DetectionResult(lang, round(conf, 3), {k: round(v, 3) for k, v in scores.items()}, script, reasons)


def detect_query_language(text: str) -> LanguageCode:
    return detect_detailed(text).language


def resolve_content_language(text: str, preferred: Optional[str] = None) -> str:
    """hi|mr|en for SOP/RAG selection. MIXED resolves to the stronger score, then preferred."""
    preferred_norm = (preferred or "").lower()
    if preferred_norm in ("hi", "hindi"):
        preferred_norm = "hi"
    elif preferred_norm in ("mr", "marathi"):
        preferred_norm = "mr"
    elif preferred_norm in ("en", "english"):
        preferred_norm = "en"
    else:
        preferred_norm = ""

    result = detect_detailed(text)
    if result.language != LanguageCode.MIXED:
        return result.language.value

    ranked = sorted(result.scores.items(), key=lambda x: x[1], reverse=True)
    top_lang, top_val = ranked[0]
    if top_val > 0 and top_lang in ("hi", "mr", "en"):
        return top_lang
    dev_c = len(_DEV_RE.findall(text or ""))
    lat_c = len(_LATIN_RE.findall(text or ""))
    if dev_c > lat_c:
        return "mr"
    if preferred_norm in ("hi", "mr", "en"):
        return preferred_norm
    return "en"
