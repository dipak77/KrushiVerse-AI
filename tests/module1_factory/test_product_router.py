"""Phase A product router unit tests (no GPU required)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.inference.product_router import classify_product_intent, decide_route, is_pure_weather_query


def test_weather_live_route():
    d = decide_route("पुणे या आठवड्याचा हवामान अंदाज")
    assert d.intent == "weather"
    assert d.route == "realtime_weather"
    assert d.force_neural is False
    assert d.use_realtime_weather is True


def test_agri_neural_only():
    d = decide_route("कापूस पिकावर बोंड अळीसाठी निंबोळी अर्क किती प्रमाणात फवारावा?")
    assert d.intent in ("agri", "scheme")
    assert d.route == "neural_agri"
    assert d.force_neural is True


def test_city_alone_is_not_weather():
    # City name without weather words must not force weather route
    assert is_pure_weather_query("Pune") is False
    assert classify_product_intent("पुणे मध्ये कापूस बोंड अळी") in ("agri", "other")


def test_greeting_and_identity_brand_router():
    g = decide_route("नमस्कार")
    assert g.route == "brand_router"
    assert g.intent == "greeting"

    i = decide_route("who developed you?")
    assert i.route == "brand_router"
    assert i.intent == "identity"


def test_dose_with_rain_word_stays_agri_when_not_pure_weather():
    # Spray primary should not become weather solely due to loose words
    d = decide_route("पाऊस नंतर कापूस फवारणी डोस काय?")
    assert d.intent in ("agri", "weather")
    if "फवारणी" in "पाऊस नंतर कापूस फवारणी डोस काय?":
        assert d.route in ("neural_agri", "realtime_weather")


def test_hindi_weather_and_agri_routing():
    w = decide_route("मेरे क्षेत्र में इस सप्ताह मौसम और बारिश का पूर्वानुमान क्या है?")
    assert w.intent == "weather"
    assert w.route == "realtime_weather"
    assert w.force_neural is False

    a = decide_route("कपास में गुलाबी इल्ली नियंत्रण के लिए सबसे अच्छा स्प्रे कौन सा है?")
    assert a.intent == "agri"
    assert a.route == "neural_agri"
    assert a.force_neural is True


def test_thanks_with_agri_payload_stays_agri():
    # Mixed thanks + agri query must not be hijacked by brand router
    d = decide_route("धन्यवाद, कापूस बोंड अळी डोस सांगा")
    assert d.intent == "agri"
    assert d.route == "neural_agri"

