"""
Live weekly weather via Open-Meteo (no API key).
Optimized for AI Krushi Mitra - v2.0 (Multilingual & Memory Safe)
"""
from __future__ import annotations

import json
import math
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

# --- Data Models ---
@dataclass
class CityGeo:
    key: str
    name: str
    lat: float
    lon: float

@dataclass
class WeatherLocation:
    name: str
    lat: float
    lon: float
    source: str  # "query" | "profile" | "gps" | "default" | "geocode"
    ask_city_hint: bool = False
    nearest_label: Optional[str] = None

# --- Configuration & Constants ---
RAW_MAHA_CITIES = {
    "pune": ("पुणे", 18.5204, 73.8567),
    "mumbai": ("मुंबई", 19.076, 72.8777),
    "nagpur": ("नागपूर", 21.1458, 79.0882),
    "nashik": ("नाशिक", 19.9975, 73.7898),
    "aurangabad": ("छत्रपती संभाजीनगर", 19.8762, 75.3433),
    "sambhajinagar": ("छत्रपती संभाजीनगर", 19.8762, 75.3433),
    "kolhapur": ("कोल्हापूर", 16.705, 74.2433),
    "solapur": ("सोलापूर", 17.6599, 75.9064),
    "satara": ("सातारा", 17.6805, 74.0183),
    "sangli": ("सांगली", 16.8524, 74.5815),
    "latur": ("लातूर", 18.4088, 76.5604),
    "nanded": ("नांदेड", 19.1383, 77.321),
    "jalgaon": ("जळगाव", 21.0077, 75.5626),
    "akola": ("अकोला", 20.7002, 77.0082),
    "ratnagiri": ("रत्नागिरी", 16.9902, 73.312),
    "amravati": ("अमरावती", 20.9374, 77.7796),
    "dhule": ("धुळे", 20.9042, 74.7749),
    "ahmednagar": ("अहिल्यानगर", 19.0948, 74.748),
    "beed": ("बीड", 18.9891, 75.7601),
    "jalna": ("जालना", 19.841, 75.886),
    "chandrapur": ("चंद्रपूर", 19.9615, 79.2961),
}

# Deduplicate and build lookup dictionaries
MAHA_CITIES_GEO: Dict[str, CityGeo] = {}
UNIQUE_CITIES: List[CityGeo] = []
_seen_names = set()

for k, (name, lat, lon) in RAW_MAHA_CITIES.items():
    geo = CityGeo(key=k, name=name, lat=lat, lon=lon)
    MAHA_CITIES_GEO[k] = geo
    MAHA_CITIES_GEO[name] = geo  # Allow lookup by Marathi name
    if name not in _seen_names:
        UNIQUE_CITIES.append(geo)
        _seen_names.add(name)

DEFAULT_CITY = MAHA_CITIES_GEO["pune"]

# (Marathi, English, Hindi)
WEATHER_CODES = {
    0: ("☀️ निरभ्र", "Clear sky", "साफ आसमान"),
    1: ("🌤 सुस्पष्ट", "Mainly clear", "मुख्यतः साफ"),
    2: ("⛅ अंशतः ढगाळ", "Partly cloudy", "आंशिक बादल"),
    3: ("☁️ ढगाळ", "Overcast", "बादल"),
    45: ("🌫 धुके", "Fog", "कोहरा"),
    48: ("🌫 हिमधुके", "Rime fog", "पाला कोहरा"),
    51: ("🌦 हलका पाऊस", "Light drizzle", "हल्की बूंदाबांदी"),
    53: ("🌧 मध्यम पाऊस", "Moderate drizzle", "मध्यम बूंदाबांदी"),
    55: ("🌧 जोरदार पाऊस", "Dense drizzle", "घनी बूंदाबांदी"),
    61: ("🌦 हलका पाऊस", "Slight rain", "हल्की बारिश"),
    63: ("🌧 मध्यम पाऊस", "Moderate rain", "मध्यम बारिश"),
    65: ("🌧 मुसळधार पाऊस", "Heavy rain", "भारी बारिश"),
    71: ("❄️ हलका बर्फ", "Slight snow", "हल्की बर्फबारी"),
    73: ("❄️ बर्फ", "Moderate snow", "मध्यम बर्फबारी"),
    75: ("❄️ जोरदार बर्फ", "Heavy snow", "भारी बर्फबारी"),
    80: ("🌦 हलका शिडकावा", "Slight showers", "हल्की झड़ी"),
    81: ("🌧 मध्यम शिडकावा", "Moderate showers", "मध्यम झड़ी"),
    82: ("⛈ जोरदार शिडकावा", "Violent showers", "तेज झड़ी"),
    95: ("⛈ वादळी पाऊस", "Thunderstorm", "आंधी-तूफान"),
    96: ("⛈ गारांसह", "Thunderstorm with hail", "ओलावृष्टि के साथ"),
    99: ("⛈ मोठ्या गारा", "Thunderstorm with heavy hail", "भारी ओलावृष्टि"),
}

def _get_weather_text(code: Optional[int], lang: str = "mr") -> str:
    if code is None: return "❓"
    texts = WEATHER_CODES.get(code, ("❓ अज्ञात", "Unknown", "अज्ञात"))
    if lang == "hi": return texts[2]
    if lang == "en": return texts[1]
    return texts[0]

# --- Caching (thread-safe) ---
_WEATHER_CACHE: Dict[str, Tuple[float, dict]] = {}
_WEATHER_CACHE_LOCK = threading.Lock()
_CACHE_TTL_SEC = 45 * 60  # 45 min
_MAX_CACHE_SIZE = 500

def _http_json(url: str, timeout: float = 6.0) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AI-Krushi-Mitra/2.0 (weather; DipTech AI)"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

# --- Intent Detection ---
def is_weather_query(query: str) -> bool:
    q = (query or "").strip().lower()
    if not q: return False

    # Exclude pure finance/cost queries
    agri_finance = ("खर्च", "उत्पन्न", "उत्पादन", "सबसिडी", "अनुदान", "दर", "भाव", "रक्कम", "बजेट", "एकरी", "cost", "price")
    if any(k in q for k in agri_finance):
        if not any(k in q for k in ("हवामान", "पाऊस", "तापमान", "गारा", "वातावरण", "ढग", "weather", "mausam", "barish")):
            return False

    keys = (
        "weather", "rain", "temperature", "forecast", "climate", "weekly weather",
        "हवामान", "पाऊस", "तापमान", "पावसाची", "पाऊस किती", "गारा", "वातावरण", "ढग",
        "mausam", "barish", "paus", "pani", "temp" # Romanized keywords for voice/Hinglish
    )
    if not any(k in q for k in keys): return False
    
    # Exclude storage/curing temperature questions and crop pest-threshold reasoning questions
    if any(k in q for k in ("साठवणूक", "साठवण", "चाळ", "storage", "cold room", "curing", "शीतगृह")):
        return False

    # Exclude agri dose/spray/pest-remedy unless explicitly asking forecast
    agri_dose = ("डोस", "फवारणी", "खत", "रोग", "कीड", "अळी", "तुडतुडे", "माशी", "उपाय", "वाढेल का", "dose", "spray", "fertilizer", "remedy")
    if any(k in q for k in agri_dose) and not any(k in q for k in ("हवामान अंदाज", "पाऊस अंदाज", "weather forecast", "weekly weather", "आठवड", "mausam")):
        return False
        
    return True

# --- Location Resolution ---
def extract_city_from_query(query: str) -> Optional[CityGeo]:
    q = (query or "").lower()
    # Longer keys first to avoid partial matches (e.g. "छत्रपती संभाजीनगर" before "नागपूर")
    for key in sorted(MAHA_CITIES_GEO.keys(), key=len, reverse=True):
        if key.lower() in q or key in (query or ""):
            return MAHA_CITIES_GEO[key]
    return None

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def nearest_maha_city(lat: float, lon: float) -> Tuple[CityGeo, float]:
    best = None
    best_d = 1e18
    # Iterating over UNIQUE_CITIES prevents redundant Haversine calculations
    for c in UNIQUE_CITIES:
        d = _haversine_km(lat, lon, c.lat, c.lon)
        if d < best_d:
            best_d = d
            best = c
    return best or DEFAULT_CITY, best_d

def geocode_city_name(name: str) -> Optional[CityGeo]:
    try:
        q = urllib.parse.quote(name)
        url = f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1&language=en&format=json&countryCode=IN"
        data = _http_json(url, timeout=4)
        results = (data or {}).get("results") or []
        if not results: return None
        r0 = results[0]
        return CityGeo(
            key=name.lower(),
            name=r0.get("name") or name,
            lat=float(r0["latitude"]),
            lon=float(r0["longitude"])
        )
    except Exception:
        return None

def resolve_location(
    query: str, *, lat: Optional[float] = None, lon: Optional[float] = None, 
    city: Optional[str] = None, profile_city: Optional[str] = None
) -> WeatherLocation:
    from_query = extract_city_from_query(query)
    if from_query:
        return WeatherLocation(name=from_query.name, lat=from_query.lat, lon=from_query.lon, source="query")

    explicit = (city or profile_city or "").strip()
    if explicit:
        hit = extract_city_from_query(explicit) or MAHA_CITIES_GEO.get(explicit.lower())
        if hit:
            return WeatherLocation(name=hit.name, lat=hit.lat, lon=hit.lon, source="profile")
        geo = geocode_city_name(explicit)
        if geo:
            return WeatherLocation(name=geo.name, lat=geo.lat, lon=geo.lon, source="geocode")

    if lat is not None and lon is not None:
        try:
            la, lo = float(lat), float(lon)
            near, dist = nearest_maha_city(la, lo)
            return WeatherLocation(
                name=f"{near.name} (तुमचे स्थान)", lat=la, lon=lo, 
                source="gps", nearest_label=near.name
            )
        except (TypeError, ValueError):
            pass

    return WeatherLocation(
        name=DEFAULT_CITY.name, lat=DEFAULT_CITY.lat, lon=DEFAULT_CITY.lon, 
        source="default", ask_city_hint=True
    )

# --- API Fetching ---
def fetch_open_meteo(lat: float, lon: float) -> Dict[str, Any]:
    cache_key = f"{round(lat, 3)}_{round(lon, 3)}"
    now = time.time()
    # --- Thread-safe cache read (lockless dict → locked) ---
    with _WEATHER_CACHE_LOCK:
        hit = _WEATHER_CACHE.get(cache_key)
        if hit and hit[0] > now:
            payload = dict(hit[1])
            payload["cache_hit"] = True
            return payload
        # Evict oldest if cache is full (Prevents Memory Leaks) — under lock
        if len(_WEATHER_CACHE) >= _MAX_CACHE_SIZE:
            try:
                oldest_key = min(_WEATHER_CACHE, key=lambda k: _WEATHER_CACHE[k][0])
                del _WEATHER_CACHE[oldest_key]
            except (ValueError, KeyError):
                pass

    # Modern Open-Meteo API parameters (Replaces deprecated current_weather=true)
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
        "precipitation_probability_max,wind_speed_10m_max"
        "&timezone=Asia%2FKolkata&forecast_days=7"
    )
    data = _http_json(url, timeout=6.0)
    
    daily = data.get("daily") or {}
    current = data.get("current") or {}
    
    days: List[dict] = []
    for i, date in enumerate(daily.get("time") or []):
        code = (daily.get("weather_code") or [None])[i]
        days.append({
            "date": date,
            "max_temp": (daily.get("temperature_2m_max") or [None])[i],
            "min_temp": (daily.get("temperature_2m_min") or [None])[i],
            "precipitation": (daily.get("precipitation_sum") or [None])[i],
            "precip_prob": (daily.get("precipitation_probability_max") or [None])[i],
            "wind_max": (daily.get("wind_speed_10m_max") or [None])[i],
            "weathercode": code,
        })

    payload = {
        "days": days,
        "current": {
            "temp": current.get("temperature_2m"),
            "humidity": current.get("relative_humidity_2m"),
            "windspeed": current.get("wind_speed_10m"),
            "weathercode": current.get("weather_code"),
        } if current else None,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cache_hit": False,
        "provider": "open-meteo",
    }
    # --- Thread-safe cache write ---
    with _WEATHER_CACHE_LOCK:
        # Re-check size under lock (another thread may have filled cache while we fetched)
        if len(_WEATHER_CACHE) >= _MAX_CACHE_SIZE:
            try:
                oldest_key = min(_WEATHER_CACHE, key=lambda k: _WEATHER_CACHE[k][0])
                del _WEATHER_CACHE[oldest_key]
            except (ValueError, KeyError):
                pass
        _WEATHER_CACHE[cache_key] = (now + _CACHE_TTL_SEC, {k: v for k, v in payload.items() if k != "cache_hit"})
    return payload

# --- Payload Generation ---
def _generate_narrative_and_tip(city_name: str, lang: str, total_rain: float, rainy_days: int, 
                               hero_temp: Optional[float], hi: Optional[float], lo: Optional[float], 
                               pr0: float, prob0: Optional[int], cond_plain: str, ask_city_hint: bool) -> Tuple[str, str]:
    
    # Farm Tips (Localized)
    if total_rain >= 40:
        tip_mr = "पाऊस जास्त दिसतो — फवारणी आधी स्थानिक अंदाज तपासा; पाणी निचरा सुनिश्चित करा."
        tip_hi = "भारी बारिश का अनुमान — छिड़काव टालें; खेत में जल निकासी सुनिश्चित करें।"
        tip_en = "Heavy rain outlook — delay sprays; ensure field drainage."
    elif total_rain <= 5:
        tip_mr = "पाऊस कमी — सिंचन नियोजन व माती ओलावा तपासा."
        tip_hi = "कम बारिश — सिंचाई की योजना बनाएं और मिट्टी की नमी जांचें।"
        tip_en = "Low rain outlook — plan irrigation and check soil moisture."
    else:
        tip_mr = "मध्यम पाऊस — फवारणीसाठी सकाळ/संध्याकाळ कोरडी खिडकी निवडा."
        tip_hi = "मध्यम बारिश — सुबह/शाम के सूखे समय में छिड़काव करें।"
        tip_en = "Moderate rain — spray in dry morning/evening windows."

    tip = tip_mr if lang == "mr" else (tip_hi if lang == "hi" else tip_en)

    # Narrative (Localized)
    if lang == "mr":
        narrative = f"{city_name} मध्ये सध्या तापमान अंदाजे {hero_temp or '—'}°C आहे आणि वातावरण {cond_plain} आहे."
        if hi is not None and lo is not None:
            narrative += f" आजचे कमाल आणि किमान तापमान अनुक्रमे {hi:.0f}°C आणि {lo:.0f}°C राहण्याची शक्यता आहे."
        if pr0 >= 1:
            narrative += f" आज {pr0:.1f} मिमी पाऊस पडेल"
            if prob0 is not None: narrative += f" ({prob0}% शक्यता)."
            else: narrative += "."
        narrative += f" पुढील ७ दिवसांत एकूण {total_rain:.1f} मिमी पाऊस आणि {rainy_days} पावसाचे दिवस अपेक्षित आहेत. {tip}"
        if ask_city_hint: narrative += " (शहर न सांगितल्याने पुणे दाखवले आहे, कृपया तुमचे शहर सांगा.)"
            
    elif lang == "hi":
        narrative = f"{city_name} में वर्तमान तापमान लगभग {hero_temp or '—'}°C है और मौसम {cond_plain} है."
        if hi is not None and lo is not None:
            narrative += f" आज का अधिकतम और न्यूनतम तापमान क्रमशः {hi:.0f}°C और {lo:.0f}°C रहने की संभावना है."
        if pr0 >= 1:
            narrative += f" आज {pr0:.1f} मिमी बारिश होगी"
            if prob0 is not None: narrative += f" ({prob0}% संभावना)."
            else: narrative += "."
        narrative += f" अगले 7 दिनों में कुल {total_rain:.1f} मिमी बारिश और {rainy_days} बारिश के दिन अपेक्षित हैं। {tip}"
        if ask_city_hint: narrative += " (शहर निर्दिष्ट नहीं होने के कारण पुणे दिखाया गया है, कृपया अपना शहर बताएं।)"
            
    else: # en
        narrative = f"{city_name} is currently around {hero_temp or '—'}°C with {cond_plain} conditions."
        if hi is not None and lo is not None:
            narrative += f" Today's range is roughly {lo:.0f}–{hi:.0f}°C."
        if pr0 >= 1:
            narrative += f" Expect about {pr0:.1f} mm rain today"
            if prob0 is not None: narrative += f" ({prob0}% chance)."
            else: narrative += "."
        narrative += f" Over the next 7 days, total rainfall is about {total_rain:.1f} mm across {rainy_days} wet day(s). {tip}"
        if ask_city_hint: narrative += " (City was not specified — using Pune as default. Please specify your city.)"

    return narrative, tip

def build_weather_chat_response(
    query: str, *, lat: Optional[float] = None, lon: Optional[float] = None, 
    city: Optional[str] = None, profile_city: Optional[str] = None, 
    language: str = "mr", latency_ms: int = 0
) -> Dict[str, Any]:
    t0 = time.time()
    loc = resolve_location(query, lat=lat, lon=lon, city=city, profile_city=profile_city)
    err = None
    wx: Dict[str, Any] = {}
    
    try:
        wx = fetch_open_meteo(float(loc.lat), float(loc.lon))
    except Exception as e:
        err = str(e)[:160]

    elapsed = latency_ms or int((time.time() - t0) * 1000)
    city_name = loc.name

    if not wx.get("days"):
        # Localized explicit missing-data state (never Marathi-only, never
        # silent): the caller sees which city failed and that no live data
        # exists — not invented conditions.
        err_text = {
            "hi": f"🌤️ {city_name} — मौसम जानकारी अभी उपलब्ध नहीं है.\nकृपया थोड़ी देर बाद फिर प्रयास करें",
            "en": f"🌤️ {city_name} — weather data is currently unavailable.\nPlease try again shortly",
            "mr": f"🌤️ {city_name} — हवामान माहिती सध्या उपलब्ध नाही.\nकृपया थोड्या वेळाने पुन्हा प्रयत्न करा",
        }[language if language in ("hi", "en") else "mr"] + (f" ({err})." if err else ".")
        err_title = {
            "hi": f"🌤️ {city_name} — मौसम",
            "en": f"🌤️ {city_name} — Weather",
            "mr": f"🌤️ {city_name} — हवामान",
        }[language if language in ("hi", "en") else "mr"]
        err_section = {
            "hi": {"title": "📍 शहर", "content": f"{city_name}\nOpen-Meteo API कॉल विफल."},
            "en": {"title": "📍 City", "content": f"{city_name}\nOpen-Meteo API call failed."},
            "mr": {"title": "📍 शहर", "content": f"{city_name}\nOpen-Meteo API कॉल अयशस्वी."},
        }[language if language in ("hi", "en") else "mr"]
        answer = err_text
        return {
            "answer": answer, "answer_clean": answer,
            "premium": {
                "title": err_title, "direct_answer": answer, "type": "weather_weekly",
                "sections": [{"title": err_section["title"], "content": err_section["content"], "color": "amber", "icon": "⚠️"}],
                "reference": "Open-Meteo live API", "raw_clean": answer,
                "meta": {"intent": "weather_weekly", "confidence": 0.9, "latency_ms": elapsed, "latency_class": "fast", "cache_hit": False, "device": "open-meteo", "mode": "weather_error", "neural": False, "model_name": "open-meteo", "city": city_name, "location_source": loc.source}
            },
            "latency_ms": elapsed, "device": "open-meteo", "mode": "weather_error", "gen_tokens": 40, "think": f"Weather fetch failed for {city_name}: {err}"
        }

    days = wx["days"]
    current = wx.get("current") or {}
    d0 = days[0] if days else {}

    total_rain = sum(float(d.get("precipitation") or 0) for d in days)
    rainy_days = sum(1 for d in days if float(d.get("precipitation") or 0) >= 1.0)

    hero_temp = current.get("temp") or d0.get("max_temp")
    hero_code = current.get("weathercode") or d0.get("weathercode")
    hero_cond = _get_weather_text(hero_code, language)
    cond_plain = hero_cond.split(" ", 1)[-1] if hero_cond else "variable"
    
    wind_now = current.get("windspeed") or d0.get("wind_max")
    hi = d0.get("max_temp")
    lo = d0.get("min_temp")
    pr0 = float(d0.get("precipitation") or 0)
    prob0 = d0.get("precip_prob")

    narrative, tip = _generate_narrative_and_tip(
        city_name, language, total_rain, rainy_days, hero_temp, hi, lo, pr0, prob0, cond_plain, loc.ask_city_hint
    )

    forecast_days = []
    for d in days:
        forecast_days.append({
            "date": d["date"], "max_temp": d["max_temp"], "min_temp": d["min_temp"],
            "precipitation": d["precipitation"], "precip_prob": d["precip_prob"],
            "wind_max": d["wind_max"], "condition": _get_weather_text(d["weathercode"], language), "weathercode": d["weathercode"]
        })

    premium = {
        "title": f"{city_name} {'हवामान' if language == 'mr' else ('मौसम' if language == 'hi' else 'Weather')}",
        "direct_answer": narrative, "type": "weather_weekly",
        "sections": [{"title": "🌾 Farm tip", "content": tip, "color": "green", "icon": "🌿"}],
        "reference": "Open-Meteo live · Asia/Kolkata", "raw_clean": narrative,
        "meta": {
            "intent": "weather_weekly", "confidence": 0.97, "latency_ms": elapsed, "latency_class": "fast",
            "cache_hit": wx.get("cache_hit", False), "device": "open-meteo", 
            "mode": "weather_live" if not wx.get("cache_hit") else "weather_cache",
            "neural": False, "model_name": "open-meteo", "city": city_name, "location_source": loc.source,
            "lat": loc.lat, "lon": loc.lon, "total_rain_mm": round(total_rain, 1), "rainy_days": rainy_days, "farm_tip": tip,
            "forecast": {
                "city": city_name, "region": "Maharashtra", "current_temp": hero_temp, "current_condition": hero_cond,
                "weathercode": hero_code, "high": hi, "low": lo, "precip_today_mm": pr0, "precip_prob_today": prob0,
                "wind_kmh": wind_now, "total_rain_mm": round(total_rain, 1), "rainy_days": rainy_days,
                "days": forecast_days, "narrative": narrative, "farm_tip": tip, "provider": "Open-Meteo"
            }
        }
    }

    return {
        "answer": narrative, "answer_clean": narrative, "premium": premium,
        "latency_ms": elapsed, "device": "open-meteo", "mode": premium["meta"]["mode"],
        "gen_tokens": max(40, len(narrative.split())), "think": None
    }
