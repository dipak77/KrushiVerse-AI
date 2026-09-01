"""
DECG 4.0 - Ultimate Hybrid Trilingual Detector
hi / mr / en - Devanagari, Roman, and code-mixed
"""
from __future__ import annotations
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from typing import Dict, List, Tuple, Sequence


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


# ---------- Regex - precompiled ----------
_DEV_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_TOKEN_RE = re.compile(r"[A-Za-z]+|[\u0900-\u097F]+")
_INVISIBLE_RE = re.compile(r"[\u200c\u200d]")
_MR_ORTHO_RE = re.compile(r"[ळऱऍॅऑ]") # ळ is 99% Marathi
_HI_ORTHO_RE = re.compile(r"[ड़ढ़ज़फ़क़ख़ग़]|[\u0921\u0922\u091c\u092b]\u093c")


# ---------- Layer 4: Weighted Function Words (CLOSED CLASS ONLY) ----------
HINDI_FN: Dict[str, int] = {
    "है":3,"हैं":3,"था":2,"थे":2,"थी":2,"हुआ":2,"हुई":2,"हुए":2,
    "क्या":3,"क्यों":2,"कैसे":2,"कहाँ":2,"यह":2,"वह":2,
    "की":1,"के":1,"का":1,"को":1,"ने":1,"में":2,"लिए":2,
    "और":2,"नहीं":3,"भी":1,"करें":2,"बताएं":2,"चाहिए":3,
    "रहा":2,"गया":2,"गई":2,"होगा":2,"सकता":2,"सकते":2
}
MARATHI_FN: Dict[str, int] = {
    "आहे":3,"आहेत":3,"होता":2,"होती":2,"होते":2,"होणार":2,
    "काय":3,"कसे":2,"कसा":2,"कुठे":2,"केव्हा":2,
    "ची":1,"चे":1,"चा":1,"च्या":2,"ला":1,"मध्ये":2,"साठी":3,"पासून":2,
    "आणि":3,"नाही":3,"पण":2,"करावे":2,"करावी":2,"सांगा":2,"हवं":2,
    "झाला":2,"झाली":2,"झाले":2,"असेल":2,"शकतो":2
}
# Domain - low weight, orthographically skewed only
HINDI_DOM: Dict[str, int] = {"छिड़काव":2,"दवाई":2,"सिंचाई":1,"इल्ली":2,"सफेद":1,"मक्खी":1,"झुलसा":2,"माहू":2,"रोकथाम":2}
MARATHI_DOM: Dict[str, int] = {"फवारणी":2,"औषध":2,"सिंचन":1,"शेती":2,"अळी":3,"बोंडअळी":3,"पांढरी":2,"करपा":2,"मावा":2,"तुडतुडे":3,"बाजारभाव":2,"कपाशी":3,"कापूस":2}


# ---------- Layer 6: Roman Farmer Lexicon ----------
HINGLISH_FN: Dict[str, int] = {
    "kya":3,"kaise":2,"hai":3,"hain":3,"nahi":2,"chahiye":3,"batao":2,"hoga":2,
    "dawa":1,"dawai":2,"fasal":1,"kisan":1,"ilaj":2
}
MR_ROMAN_FN: Dict[str, int] = {
    "kay":3,"kasa":2,"kase":2,"kuthe":2,"ahe":3,"aahe":3,"ahet":3,"sathi":2,"madhe":2,
    "sanga":2,"zala":2,"zhala":2,"pahije":3,"sheti":2,"shetkari":2,"pik":2,
    "kapus":2,"kapusavar":3,"aushadh":2,"ali":1,"bondali":2,"padlet":3,"padla":2
}
EN_FN: Dict[str, int] = {
    "the":2,"is":2,"are":2,"what":2,"how":2,"why":2,"and":2,"not":2,"please":2,
    "spray":2,"fertilizer":2,"pest":2,"disease":2,"treatment":2,"cotton":1,"soybean":2
}


# High precision suffixes only - no 2-char traps like "ता"
HI_SUFFIXES = ("एगा","ेगी","ेंगे","ूँगा","वाले","वाली","करते","सकते","हुए")
MR_SUFFIXES = ("तात","णार","ल्यास","तील","च्या","वरील","मध्ये","लेला","ायचे","तोय","ऊन")


# ---------- Layer 7: Trigram fallback seed ----------
_SEED_HI = "यह किसान अपनी फसल में कीटनाशक का छिड़काव कैसे करें दवाई कब डालें मंडी में गेहूं का भाव"
_SEED_MR = "हा शेतकरी आपल्या पिकावर कीटकनाशकाची फवारणी कशी करावी औषध केव्हा टाकावे बाजारभाव कापसाला"


def _trigrams(s: str) -> Counter:
    p = f" {s} "
    return Counter(p[i:i+3] for i in range(len(p)-2))


_HI_PROF = _trigrams(_SEED_HI)
_MR_PROF = _trigrams(_SEED_MR)


def _cosine(a: Counter, b: Counter) -> float:
    dot = sum(a[k]*b[k] for k in set(a)&set(b))
    na = sum(v*v for v in a.values())**0.5
    nb = sum(v*v for v in b.values())**0.5
    return dot/(na*nb) if na and nb else 0.0


def _nfc(t: str) -> str:
    return unicodedata.normalize("NFC", t or "")


def _script_profile(text: str) -> Tuple[str,int,int]:
    d = len(_DEV_RE.findall(text)); l = len(_LATIN_RE.findall(text))
    return ("mixed" if d and l else "devanagari" if d else "latin" if l else "other", d, l)


def _hits(tokens: Sequence[str], table: Dict[str,int]) -> Tuple[float, List[str]]:
    s=0.0; h=[]
    for tok in tokens:
        key = tok.lower() if tok.isascii() else tok
        w = table.get(key)
        if w: s+=w; h.append(tok)
    return s,h


def _suf_hits(tokens: Sequence[str], sufs: Sequence[str]) -> Tuple[float, List[str]]:
    s=0.0; h=[]
    for tok in tokens:
        if len(tok) < 4: continue
        for suf in sufs:
            if tok.endswith(suf) and len(tok)-len(suf)>=2:
                s+=2.0; h.append(f"{tok}(*{suf})"); break
    return s,h


@lru_cache(maxsize=4096)
def detect_detailed(text: str, default_devanagari: LanguageCode = LanguageCode.MR) -> DetectionResult:
    raw = _nfc(text)
    if not raw.strip():
        return DetectionResult(LanguageCode.EN, 0.15, {"hi":0,"mr":0,"en":0.1}, "empty", ["empty"])


    clean = _INVISIBLE_RE.sub("", raw.strip())
    script, dev_c, lat_c = _script_profile(clean)
    tokens = [m.group(0) for m in _TOKEN_RE.finditer(clean)]
    tokens_l = [t.lower() if t.isascii() else t for t in tokens]


    scores = {"hi":0.0,"mr":0.0,"en":0.0}
    reasons = [f"script={script}"]


    # Layer 2: Ortho instant win
    if _MR_ORTHO_RE.search(clean):
        scores["mr"] += 5.0
        reasons.append("ortho=ळ/ऱ->MR")
    hi_o = len(_HI_ORTHO_RE.findall(clean))*1.5
    scores["hi"]+=hi_o
    if hi_o: reasons.append(f"hi_ortho={hi_o}")


    # Layer 4-6: Lexicon + morphology
    hi_f, hi_fh = _hits(tokens, HINDI_FN)
    mr_f, mr_fh = _hits(tokens, MARATHI_FN)
    hi_d, hi_dh = _hits(tokens, HINDI_DOM)
    mr_d, mr_dh = _hits(tokens, MARATHI_DOM)
    hi_r, hi_rh = _hits(tokens_l, HINGLISH_FN)
    mr_r, mr_rh = _hits(tokens_l, MR_ROMAN_FN)
    en_f, en_fh = _hits(tokens_l, EN_FN)
    hi_s, hi_sh = _suf_hits(tokens, HI_SUFFIXES)
    mr_s, mr_sh = _suf_hits(tokens, MR_SUFFIXES)


    scores["hi"] += hi_f + hi_r + 0.6*hi_d + hi_s
    scores["mr"] += mr_f + mr_r + 0.6*mr_d + mr_s
    scores["en"] += en_f


    # Layer 7: Trigram fallback only when lexicon silent on Devanagari
    if dev_c>0 and scores["hi"]==0 and scores["mr"]==0:
        prof = _trigrams(clean)
        scores["hi"] += _cosine(prof, _HI_PROF)
        scores["mr"] += _cosine(prof, _MR_PROF)
        reasons.append("fallback=trigram")


    # Decision
    if script=="latin" and (hi_r+mr_r+hi_f+mr_f)==0:
        return DetectionResult(LanguageCode.EN, 0.90, scores, script, reasons+["latin_no_indo"])


    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_lang, top_val = ranked[0]
    second_val = ranked[1][1]
    margin = top_val - second_val
    total = sum(max(v,0) for v in scores.values()) + 1e-6
    share = max(top_val,0)/total


    if top_val <= 0.5:
        lang = default_devanagari if dev_c>0 else LanguageCode.EN
        conf = 0.35
        reasons.append(f"weak_prior={lang}")
    elif margin < 1.5 and abs(scores["hi"]-scores["mr"])<1.5 and max(scores["hi"],scores["mr"])>scores["en"]:
        lang = default_devanagari; conf=0.48; reasons.append(f"hi_mr_tie_prior={lang.value}")
    else:
        lang = LanguageCode(top_lang)
        conf = max(0.5, min(0.98, 0.45 + 0.15*margin + 0.35*share))


    for label,hits in [("hi_fn",hi_fh),("mr_fn",mr_fh),("hi_rom",hi_rh),("mr_rom",mr_rh),("mr_suf",mr_sh),("hi_suf",hi_sh)]:
        if hits: reasons.append(f"{label}={hits[:4]}")


    return DetectionResult(lang, round(conf,3), {k:round(v,3) for k,v in scores.items()}, script, reasons)


def detect_query_language(text: str) -> LanguageCode:
    return detect_detailed(text).language


# Self-check
if __name__ == "__main__":
    tests = [
        ("कपाशीवर बोंडअळी आहे फवारणी सांगा", "mr"),
        ("kapusavar daag padlet kay kara", "mr"),
        ("cotton leaf spot treatment", "en"),
        ("कपास में सफेद मक्खी का इलाज क्या है", "hi"),
        ("fasal pe safed makkhi hai kya karu", "hi"),
        ("पांढऱ्या माशीवर काय फवारावे", "mr"), # ळ test
        ("What spray for soybean girdle beetle?", "en"),
    ]
    for t, exp in tests:
        r = detect_detailed(t)
        print(f"{exp} <- {r.language.value} {r.confidence} {r.scores} | {t}")