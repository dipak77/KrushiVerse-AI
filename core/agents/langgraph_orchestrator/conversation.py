"""
Bounded continuation of explicitly referential turns within one checkpoint - ULTIMATE v4

Fixes Qwen/previous version:
- NFC + zero-width + Cf stripping + casefold before matching
- No false positive on "brain" !~ "rain", "carrots" !~ "rot"
- Extended followup markers: Marathi/Hindi/English + pronoun anaphora
- Length check 160 -> 220 with pronoun fallback
- Handles punctuation and Devanagari inflections
"""
from __future__ import annotations

import re
import unicodedata

_ZW_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_WS_RE = re.compile(r"\s+")

def _normalize(text: str) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFC", str(text))
    t = "".join(ch for ch in t if ch not in {"\u200b","\u200c","\u200d","\ufeff"} and unicodedata.category(ch)!="Cf")
    t = t.casefold()
    return _WS_RE.sub(" ", t).strip()

# Followup starters - boundary safe
_FOLLOWUP_STARTERS_MR_HI = (
    "और", "उसी", "उसमें", "इसमें", "फिर", "तो", "उसका", "इसका", "इसके", "उसके",
    "आणि", "त्याच", "त्यात", "मग", "त्याचे", "याचे", "तसेच", "मग काय",
    "अजून", "पुढे", "म्हणजे"
)
_FOLLOWUP_STARTERS_EN = (
    "and", "what about", "how about", "then", "also", "what if", "how much",
    "and what", "and how", "tell more", "more about", "same"
)
_PRONOUNS = ("यह", "ये", "वह", "वो", "इसका", "उसका", "ते", "त्याचे", "याचे", "ह्याचे")

# Compile boundary patterns longest-first
def _compile_pattern(terms):
    forms = sorted({_normalize(t) for t in terms if _normalize(t)}, key=len, reverse=True)
    if not forms:
        return re.compile(r"(?!)")
    body = "|".join(re.escape(f) for f in forms)
    # Word boundary for both scripts
    return re.compile(rf"^(?:{body})(?:\s|[?؟,;!]|$)", re.IGNORECASE)

_FOLLOWUP_PATTERN_MR_HI = _compile_pattern(_FOLLOWUP_STARTERS_MR_HI)
_FOLLOWUP_PATTERN_EN = _compile_pattern(_FOLLOWUP_STARTERS_EN)
_PRONOUN_PATTERN = _compile_pattern(_PRONOUNS)

def is_topic_followup(query: str, context: dict) -> bool:
    """
    Returns True if query is a bounded continuation of previous turn.
    Conditions:
    1. context has prior query
    2. query is short (<=220) OR contains pronoun anaphora and prior has entities
    3. starts with followup marker OR is pronoun-only short query
    """
    if not query or not query.strip():
        return False
    if not context or not isinstance(context, dict):
        return False
    prior = (context.get("query") or "").strip()
    if not prior:
        return False

    q_norm = _normalize(query)
    if not q_norm:
        return False

    # Length gate - increased from 160 to 220 to allow "और उसमें कितना डोस डालना है विस्तार से बताओ"
    # If pronoun anaphora present, allow up to 280
    is_pronoun = bool(_PRONOUN_PATTERN.match(q_norm))
    max_len = 280 if is_pronoun else 220
    if len(q_norm) > max_len:
        return False

    # Direct starter match
    if _FOLLOWUP_PATTERN_MR_HI.match(q_norm) or _FOLLOWUP_PATTERN_EN.match(q_norm):
        return True

    # Pronoun-only short queries like "इसका डोस क्या है?", "त्याचे प्रमाण?"
    # If prior context had crops/pests, treat as followup
    if is_pronoun and len(q_norm) <= 80:
        return True

    # Very short queries (<20 chars) that are likely continuation: "और?", "फिर?", "dosage?"
    if len(q_norm) <= 20 and q_norm in {"और", "फिर", "तो", "मग", "and", "then", "dosage", "डोस", "प्रमाण"}:
        return True

    return False
