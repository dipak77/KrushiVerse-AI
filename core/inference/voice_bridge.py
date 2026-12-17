"""Voice & Speech Normalization Bridge (Marathi / Hindi / English).

Cleanly prepares ASR transcripts for `run_multi_agent_chat` and converts markdown-formatted
agronomic advisories into natural spoken plain text (for Web Speech API or optional local TTS).
"""

from __future__ import annotations

import importlib.util
import re
from typing import Any


def voice_capabilities() -> dict[str, Any]:
    """Report honest voice/speech backend readiness on the current runtime."""
    return {
        "webspeech_browser_ready": True,
        "supported_locales": ["mr-IN", "hi-IN", "en-IN"],
        "local_faster_whisper": importlib.util.find_spec("faster_whisper") is not None,
        "local_whisper": importlib.util.find_spec("whisper") is not None,
        "local_pyttsx3": importlib.util.find_spec("pyttsx3") is not None,
    }


def prepare_voice_query(transcript: str) -> dict[str, str]:
    """Normalize ASR transcript and pick matching locale."""
    raw = (transcript or "").strip()
    if not raw:
        return {"query": "", "language": "mr", "locale": "mr-IN"}
    try:
        from core.inference.standalone_generator import refine_and_normalize_query

        norm_q, _ = refine_and_normalize_query(raw)
    except Exception:
        norm_q = raw
    lang = "mr"
    try:
        from core.gateway.decg.lang_detect import resolve_content_language

        lang = resolve_content_language(norm_q)
    except Exception:
        pass
    locale = {"mr": "mr-IN", "hi": "hi-IN", "en": "en-IN"}.get(lang, "mr-IN")
    return {"query": norm_q, "language": lang, "locale": locale}


def format_for_tts(answer_markdown: str, *, max_chars: int = 450) -> str:
    """Strip markdown/URLs/emojis and format concise natural speech text for farmers."""
    txt = answer_markdown or ""
    txt = re.sub(r"https?://\S+", "", txt)
    txt = re.sub(r"#{1,6}\s*", "", txt)
    txt = re.sub(r"\*\*|\*|`|---+", " ", txt)
    txt = re.sub(r"[🌿👨‍🌾📌🛡️💡🤖🧪💧📋🚀🎯✨⚡🔢📝👍👎🔬🌾🍅🌸🍇🎋🧅]", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > max_chars:
        cut = txt[:max_chars].rsplit(" ", 1)[0].strip()
        txt = (cut or txt[:max_chars]).rstrip(",;:") + "."
    return txt
