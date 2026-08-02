"""
Live weekly weather via Open-Meteo (no API key).

Location priority:
  1) City named in the user query
  2) Explicit city field (profile / client)
  3) lat/lon from client (live GPS) → nearest Maharashtra city label
  4) Default: Pune, with a note to name another city
"""

from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

# City key → display name + coordinates
MAHA_CITIES_GEO: Dict[str, Dict[str, Any]] = {
    "pune": {"name": "पुणे", "lat": 18.5204, "lon": 73.8567},
    "पुणे": {"name": "पुणे", "lat": 18.5204, "lon": 73.8567},
    "mumbai": {"name": "मुंबई", "lat": 19.076, "lon": 72.8777},
    "मुंबई": {"name": "मुंबई", "lat": 19.076, "lon": 72.8777},
    "nagpur": {"name": "नागपूर", "lat": 21.1458, "lon": 79.0882},
    "नागपूर": {"name": "नागपूर", "lat": 21.1458, "lon": 79.0882},
    "nashik": {"name": "नाशिक", "lat": 19.9975, "lon": 73.7898},
    "नाशिक": {"name": "नाशिक", "lat": 19.9975, "lon": 73.7898},
    "aurangabad": {"name": "छत्रपती संभाजीनगर", "lat": 19.8762, "lon": 75.3433},
    "sambhajinagar": {"name": "छत्रपती संभाजीनगर", "lat": 19.8762, "lon": 75.3433},
    "संभाजीनगर": {"name": "छत्रपती संभाजीनगर", "lat": 19.8762, "lon": 75.3433},
    "kolhapur": {"name": "कोल्हापूर", "lat": 16.705, "lon": 74.2433},
    "कोल्हापूर": {"name": "कोल्हापूर", "lat": 16.705, "lon": 74.2433},
    "solapur": {"name": "सोलापूर", "lat": 17.6599, "lon": 75.9064},
    "सोलापूर": {"name": "सोलापूर", "lat": 17.6599, "lon": 75.9064},
    "satara": {"name": "सातारा", "lat": 17.6805, "lon": 74.0183},
    "सातारा": {"name": "सातारा", "lat": 17.6805, "lon": 74.0183},
    "sangli": {"name": "सांगली", "lat": 16.8524, "lon": 74.5815},
    "सांगली": {"name": "सांगली", "lat": 16.8524, "lon": 74.5815},
    "latur": {"name": "लातूर", "lat": 18.4088, "lon": 76.5604},
    "लातूर": {"name": "लातूर", "lat": 18.4088, "lon": 76.5604},
    "nanded": {"name": "नांदेड", "lat": 19.1383, "lon": 77.321},
    "नांदेड": {"name": "नांदेड", "lat": 19.1383, "lon": 77.321},
    "jalgaon": {"name": "जळगाव", "lat": 21.0077, "lon": 75.5626},
    "जळगाव": {"name": "जळगाव", "lat": 21.0077, "lon": 75.5626},
    "akola": {"name": "अकोला", "lat": 20.7002, "lon": 77.0082},
    "अकोला": {"name": "अकोला", "lat": 20.7002, "lon": 77.0082},
    "ratnagiri": {"name": "रत्नागिरी", "lat": 16.9902, "lon": 73.312},
    "रत्नागिरी": {"name": "रत्नागिरी", "lat": 16.9902, "lon": 73.312},
    "amravati": {"name": "अमरावती", "lat": 20.9374, "lon": 77.7796},
    "अमरावती": {"name": "अमरावती", "lat": 20.9374, "lon": 77.7796},
    "dhule": {"name": "धुळे", "lat": 20.9042, "lon": 74.7749},
    "धुळे": {"name": "धुळे", "lat": 20.9042, "lon": 74.7749},
    "ahmednagar": {"name": "अहिल्यानगर", "lat": 19.0948, "lon": 74.748},
    "अहिल्यानगर": {"name": "अहिल्यानगर", "lat": 19.0948, "lon": 74.748},
    "beed": {"name": "बीड", "lat": 18.9891, "lon": 75.7601},
    "बीड": {"name": "बीड", "lat": 18.9891, "lon": 75.7601},
    "jalna": {"name": "जालना", "lat": 19.841, "lon": 75.886},
    "जालना": {"name": "जालना", "lat": 19.841, "lon": 75.886},
    "chandrapur": {"name": "चंद्रपूर", "lat": 19.9615, "lon": 79.2961},
    "चंद्रपूर": {"name": "चंद्रपूर", "lat": 19.9615, "lon": 79.2961},
}

DEFAULT_CITY = MAHA_CITIES_GEO["pune"]

WEATHER_CODES = {
    0: "☀️ निरभ्र",
    1: "🌤 सुस्पष्ट",
    2: "⛅ अंशतः ढगाळ",
    3: "☁️ ढगाळ",
    45: "🌫 धुके",
    48: "🌫 हिमधुके",
    51: "🌦 हलका पाऊस",
    53: "🌧 मध्यम पाऊस",
    55: "🌧 जोरदार पाऊस",
    61: "🌦 हलका पाऊस",
    63: "🌧 मध्यम पाऊस",
    65: "🌧 मुसळधार पाऊस",
    71: "❄️ हलका बर्फ",
    73: "❄️ बर्फ",
    75: "❄️ जोरदार बर्फ",
    80: "🌦 हलका शिडकावा",
    81: "🌧 मध्यम शिडकावा",
    82: "⛈ जोरदार शिडकावा",
    95: "⛈ वादळी पाऊस",
    96: "⛈ गारांसह",
    99: "⛈ मोठ्या गारा",
}

# Simple process cache: key -> (expires_ts, payload)
_WEATHER_CACHE: Dict[str, Tuple[float, dict]] = {}
_CACHE_TTL_SEC = 45 * 60  # 45 min


def is_weather_query(query: str) -> bool:
    q = (query or "").strip().lower()
    if not q:
        return False

    # Exclude cost/expense/subsidy/price queries unless weather is explicitly mentioned
    agri_finance = ("खर्च", "उत्पन्न", "उत्पादन", "सबसिडी", "अनुदान", "दर", "भाव", "रक्कम", "बजेट", "एकरी")
    if any(k in q for k in agri_finance):
        if not any(k in q for k in ("हवामान", "पाऊस", "तापमान", "गारा", "वातावरण", "ढग", " weather")):
            return False

    keys = (
        "weather",
        "rain",
        "temperature",
        "forecast",
        "हवामान",
        "पाऊस",
        "तापमान",
        "climate",
        "पावसाची",
        "पाऊस किती",
        "weekly weather",
    )
    if not any(k in q for k in keys):
        return False
    # Dose / spray with weather word → agri, not pure weather
    agri_dose = ("डोस", "फवारणी", "खत", "रोग", "कीड", "dose", "spray", "fertilizer")
    if any(k in q for k in agri_dose) and not any(
        k in q for k in ("हवामान", "weather", "forecast", "आठवड")
    ):
        return False
    return True


def extract_city_from_query(query: str) -> Optional[Dict[str, Any]]:
    q = (query or "").lower()
    # Longer keys first (छत्रपती संभाजीनगर before नागपूर-like collisions)
    for key in sorted(MAHA_CITIES_GEO.keys(), key=len, reverse=True):
        if key.lower() in q or key in (query or ""):
            return dict(MAHA_CITIES_GEO[key])
    return None


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_maha_city(lat: float, lon: float) -> Dict[str, Any]:
    best = None
    best_d = 1e18
    seen = set()
    for c in MAHA_CITIES_GEO.values():
        name = c["name"]
        if name in seen:
            continue
        seen.add(name)
        d = _haversine_km(lat, lon, float(c["lat"]), float(c["lon"]))
        if d < best_d:
            best_d = d
            best = dict(c)
    out = best or dict(DEFAULT_CITY)
    out["distance_km"] = round(best_d, 1)
    return out


def resolve_location(
    query: str,
    *,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    city: Optional[str] = None,
    profile_city: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns {name, lat, lon, source, ask_city_hint}
    source: query | profile | gps | default_pune
    """
    from_query = extract_city_from_query(query)
    if from_query:
        return {
            **from_query,
            "source": "query",
            "ask_city_hint": False,
        }

    explicit = (city or profile_city or "").strip()
    if explicit:
        hit = extract_city_from_query(explicit) or MAHA_CITIES_GEO.get(explicit.lower())
        if hit:
            return {**dict(hit), "source": "profile", "ask_city_hint": False}
        # Free-text city name without coords — still try Open-Meteo geocoding
        geo = geocode_city_name(explicit)
        if geo:
            return {**geo, "source": "profile", "ask_city_hint": False}

    if lat is not None and lon is not None:
        try:
            la, lo = float(lat), float(lon)
            near = nearest_maha_city(la, lo)
            return {
                "name": f"{near['name']} (तुमचे स्थान)",
                "lat": la,
                "lon": lo,
                "source": "gps",
                "ask_city_hint": False,
                "nearest_label": near["name"],
            }
        except (TypeError, ValueError):
            pass

    return {
        **dict(DEFAULT_CITY),
        "source": "default_pune",
        "ask_city_hint": True,
    }


def geocode_city_name(name: str) -> Optional[Dict[str, Any]]:
    """Open-Meteo geocoding for free-text city (India bias)."""
    try:
        q = urllib.parse.quote(name)
        url = (
            f"https://geocoding-api.open-meteo.com/v1/search?name={q}"
            f"&count=1&language=en&format=json&countryCode=IN"
        )
        data = _http_json(url, timeout=4)
        results = (data or {}).get("results") or []
        if not results:
            return None
        r0 = results[0]
        return {
            "name": r0.get("name") or name,
            "lat": float(r0["latitude"]),
            "lon": float(r0["longitude"]),
        }
    except Exception:
        return None


def _http_json(url: str, timeout: float = 6.0) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AI-Krushi-Mitra/1.0 (weather; DipTech AI)"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_open_meteo(lat: float, lon: float) -> Dict[str, Any]:
    cache_key = f"{round(lat, 3)}_{round(lon, 3)}"
    now = time.time()
    hit = _WEATHER_CACHE.get(cache_key)
    if hit and hit[0] > now:
        payload = dict(hit[1])
        payload["cache_hit"] = True
        return payload

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current_weather=true"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,"
        "precipitation_probability_max,weathercode,windspeed_10m_max"
        "&timezone=Asia%2FKolkata&forecast_days=7"
    )
    data = _http_json(url, timeout=6.0)
    daily = data.get("daily") or {}
    current = data.get("current_weather") or {}
    days: List[dict] = []
    for i, date in enumerate(daily.get("time") or []):
        code = (daily.get("weathercode") or [None])[i]
        days.append(
            {
                "date": date,
                "max_temp": (daily.get("temperature_2m_max") or [None])[i],
                "min_temp": (daily.get("temperature_2m_min") or [None])[i],
                "precipitation": (daily.get("precipitation_sum") or [None])[i],
                "precip_prob": (daily.get("precipitation_probability_max") or [None])[i],
                "wind_max": (daily.get("windspeed_10m_max") or [None])[i],
                "condition": WEATHER_CODES.get(code, "❓ अज्ञात"),
                "weathercode": code,
            }
        )

    payload = {
        "days": days,
        "current": {
            "temp": current.get("temperature"),
            "windspeed": current.get("windspeed"),
            "weathercode": current.get("weathercode"),
            "condition": WEATHER_CODES.get(
                current.get("weathercode"), WEATHER_CODES.get(0, "☀️")
            ),
        }
        if current
        else None,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cache_hit": False,
        "provider": "open-meteo",
    }
    _WEATHER_CACHE[cache_key] = (now + _CACHE_TTL_SEC, {k: v for k, v in payload.items() if k != "cache_hit"})
    return payload


def _fmt_num(v: Any, suffix: str = "") -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.1f}{suffix}"
    except (TypeError, ValueError):
        return f"{v}{suffix}"


def build_weather_chat_response(
    query: str,
    *,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    city: Optional[str] = None,
    profile_city: Optional[str] = None,
    latency_ms: int = 0,
) -> Dict[str, Any]:
    t0 = time.time()
    loc = resolve_location(
        query, lat=lat, lon=lon, city=city, profile_city=profile_city
    )
    err = None
    days: List[dict] = []
    cache_hit = False
    wx: Dict[str, Any] = {}
    try:
        wx = fetch_open_meteo(float(loc["lat"]), float(loc["lon"]))
        days = wx.get("days") or []
        cache_hit = bool(wx.get("cache_hit"))
    except Exception as e:
        err = str(e)[:160]
        wx = {}

    elapsed = latency_ms or int((time.time() - t0) * 1000)
    city_name = loc.get("name") or "पुणे"

    if not days:
        answer = (
            f"🌤️ {city_name} — हवामान माहिती सध्या उपलब्ध नाही.\n"
            f"कृपया थोड्या वेळाने पुन्हा प्रयत्न करा"
            + (f" ({err})." if err else ".")
            + "\n\nशहर सांगून विचारा: उदा. «नाशिक या आठवड्याचा हवामान अंदाज»"
        )
        premium = {
            "title": f"🌤️ {city_name} — हवामान",
            "direct_answer": answer,
            "type": "weather_weekly",
            "sections": [
                {
                    "title": "📍 शहर",
                    "content": f"{city_name}\nOpen-Meteo API कॉल अयशस्वी किंवा रिक्त डेटा.",
                    "color": "amber",
                    "icon": "⚠️",
                }
            ],
            "reference": "Open-Meteo live API",
            "raw_clean": answer,
            "meta": {
                "intent": "weather_weekly",
                "confidence": 0.9,
                "latency_ms": elapsed,
                "latency_class": "fast",
                "cache_hit": False,
                "device": "open-meteo",
                "mode": "weather_error",
                "neural": False,
                "model_name": "open-meteo",
                "city": city_name,
                "location_source": loc.get("source"),
            },
        }
        return {
            "answer": answer,
            "answer_clean": answer,
            "premium": premium,
            "latency_ms": elapsed,
            "device": "open-meteo",
            "mode": "weather_error",
            "gen_tokens": 40,
            "think": f"Weather fetch failed for {city_name}: {err}",
        }

    total_rain = 0.0
    rainy_days = 0
    forecast_days: List[dict] = []
    for d in days:
        p = d.get("precipitation")
        try:
            pv = float(p or 0)
        except (TypeError, ValueError):
            pv = 0.0
        total_rain += pv
        if pv >= 1.0:
            rainy_days += 1
        prob = d.get("precip_prob")
        try:
            prob_i = int(prob) if prob is not None else None
        except (TypeError, ValueError):
            prob_i = None
        forecast_days.append(
            {
                "date": d.get("date"),
                "max_temp": d.get("max_temp"),
                "min_temp": d.get("min_temp"),
                "precipitation": d.get("precipitation"),
                "precip_prob": prob_i,
                "wind_max": d.get("wind_max"),
                "condition": d.get("condition"),
                "weathercode": d.get("weathercode"),
            }
        )

    d0 = days[0] if days else {}
    cur = wx.get("current") if isinstance(wx, dict) else None

    hero_temp: Any = None
    try:
        if cur and cur.get("temp") is not None:
            hero_temp = float(cur["temp"])
        elif d0.get("max_temp") is not None:
            hero_temp = float(d0.get("max_temp"))
    except (TypeError, ValueError):
        hero_temp = d0.get("max_temp")

    hero_condition = (cur or {}).get("condition") or d0.get("condition") or "—"
    hero_code = (cur or {}).get("weathercode")
    if hero_code is None:
        hero_code = d0.get("weathercode")
    wind_now = (cur or {}).get("windspeed")
    if wind_now is None:
        wind_now = d0.get("wind_max")

    if total_rain >= 40:
        tip = "पाऊस जास्त दिसतो — फवारणी आधी स्थानिक अंदाज तपासा; पाणी निचरा सुनिश्चित करा."
        tip_en = "Heavy rain outlook — delay sprays; ensure field drainage."
    elif total_rain <= 5:
        tip = "पाऊस कमी — सिंचन नियोजन व माती ओलावा तपासा."
        tip_en = "Low rain outlook — plan irrigation and check soil moisture."
    else:
        tip = "मध्यम पाऊस — फवारणीसाठी सकाळ/संध्याकाळ कोरडी खिडकी निवडा."
        tip_en = "Moderate rain — spray in dry morning/evening windows."

    # Narrative summary (premium prose, Google-style)
    try:
        hi = float(d0.get("max_temp")) if d0.get("max_temp") is not None else None
        lo = float(d0.get("min_temp")) if d0.get("min_temp") is not None else None
        pr0 = float(d0.get("precipitation") or 0)
        prob0 = d0.get("precip_prob")
    except (TypeError, ValueError):
        hi = lo = None
        pr0 = 0.0
        prob0 = None
    cond_plain = str(hero_condition).split(" ", 1)[-1] if hero_condition else "variable"
    if hi is not None and lo is not None and hero_temp is not None:
        narrative = (
            f"{city_name} is currently around {float(hero_temp):.0f}°C with {cond_plain} conditions. "
            f"Today's range is roughly {lo:.0f}–{hi:.0f}°C"
        )
    else:
        narrative = f"{city_name} — 7-day live forecast."
    if pr0 >= 1:
        narrative += f", with about {pr0:.1f} mm rain expected today"
    if prob0 is not None:
        try:
            narrative += f" ({int(prob0)}% chance)"
        except (TypeError, ValueError):
            pass
    narrative += (
        f". Over the next 7 days, total rainfall is about {total_rain:.1f} mm "
        f"across {rainy_days} wet day(s). {tip_en}"
    )
    if loc.get("ask_city_hint"):
        narrative += (
            " City was not specified — using Pune as default. "
            "Ask e.g. «नाशिक हवामान» for another city."
        )

    direct = narrative
    summary = narrative

    # Minimal sections for fallback UIs; primary UI uses meta.forecast
    sections = [
        {
            "title": "🌾 Farm tip",
            "content": tip,
            "color": "green",
            "icon": "🌿",
        }
    ]

    premium = {
        "title": f"{city_name} weather",
        "direct_answer": direct,
        "type": "weather_weekly",
        "sections": sections,
        "reference": "Open-Meteo live · Asia/Kolkata",
        "raw_clean": summary,
        "meta": {
            "intent": "weather_weekly",
            "confidence": 0.97,
            "latency_ms": elapsed,
            "latency_class": "fast",
            "cache_hit": cache_hit,
            "device": "open-meteo",
            "mode": "weather_live" if not cache_hit else "weather_cache",
            "neural": False,
            "model_name": "open-meteo",
            "city": city_name,
            "location_source": loc.get("source"),
            "lat": loc.get("lat"),
            "lon": loc.get("lon"),
            "total_rain_mm": round(total_rain, 1),
            "rainy_days": rainy_days,
            "farm_tip": tip,
            "ask_city_hint": bool(loc.get("ask_city_hint")),
            # Structured payload for premium WeatherCard UI
            "forecast": {
                "city": city_name,
                "region": "Maharashtra",
                "current_temp": hero_temp,
                "current_condition": hero_condition,
                "weathercode": hero_code,
                "high": d0.get("max_temp"),
                "low": d0.get("min_temp"),
                "precip_today_mm": d0.get("precipitation"),
                "precip_prob_today": d0.get("precip_prob"),
                "wind_kmh": wind_now,
                "total_rain_mm": round(total_rain, 1),
                "rainy_days": rainy_days,
                "days": forecast_days,
                "narrative": narrative,
                "farm_tip": tip,
                "provider": "Open-Meteo",
            },
        },
    }

    return {
        "answer": summary,
        "answer_clean": summary,
        "premium": premium,
        "latency_ms": elapsed,
        "device": "open-meteo",
        "mode": premium["meta"]["mode"],
        "gen_tokens": max(40, len(summary.split())),
        # No CoT / reasoning payload for weather (UI keeps reasoning off by default)
        "think": None,
    }
