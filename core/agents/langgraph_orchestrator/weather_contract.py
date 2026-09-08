"""
Canonical Weather Contract & Normalization for KrushiVerse-AI LangGraph Orchestrator.

Normalizes live weather payloads (Open-Meteo live API, IMD adapters, mock tests) into
a unified, strongly-typed weather evaluation structure for cross-agent conflict arbitration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

# WMO Weather Interpretation Codes indicating precipitation / rain
WMO_RAIN_CODES = {
    51, 53, 55,  # Drizzle: Light, moderate, dense
    56, 57,      # Freezing Drizzle
    61, 63, 65,  # Rain: Slight, moderate, heavy
    66, 67,      # Freezing Rain
    80, 81, 82,  # Rain showers: Slight, moderate, violent
    95, 96, 99,  # Thunderstorm
}

# Supported cities with live Open-Meteo feeds in products/farmer/live_feeds/weather_feed.py
ALLOWLISTED_WEATHER_CITIES = frozenset({
    "pune", "solapur", "latur", "nashik", "akola",
    "पुणे", "सोलापूर", "लातूर", "नाशिक", "अकोला",
})


@dataclass
class NormalizedWeather:
    location: str
    temperature_c: Optional[float]
    relative_humidity_pct: Optional[float]
    rainfall_mm: float
    rain_probability_pct: float
    wind_speed_kmh: float
    condition_text: str
    wmo_code: Optional[int]
    is_rain_forecast: bool
    is_live_api: bool
    is_available: bool

    @property
    def rainfall_mm_24h(self) -> float:
        return self.rainfall_mm

    @property
    def is_rain_imminent(self) -> bool:
        return self.is_rain_forecast

    @property
    def condition(self) -> str:
        if self.condition_text:
            return self.condition_text
        if self.wmo_code in (65, 82):
            return "Rain (heavy)"
        if self.wmo_code in (61, 63, 80, 81):
            return "Rain (moderate)"
        return "Normal"


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def normalize_weather_payload(weather_data: Any) -> NormalizedWeather:
    """
    Parses heterogeneous weather dictionaries into a clean NormalizedWeather contract.
    Handles Open-Meteo format (rainfall_mm_24h, WMO code), IMD format, and test mocks.
    """
    if not isinstance(weather_data, dict):
        return NormalizedWeather(
            location="Unknown",
            temperature_c=None,
            relative_humidity_pct=None,
            rainfall_mm=0.0,
            rain_probability_pct=0.0,
            wind_speed_kmh=0.0,
            condition_text="",
            wmo_code=None,
            is_rain_forecast=False,
            is_live_api=False,
            is_available=False,
        )

    # 1. Rainfall extraction across schemas
    rainfall_mm = 0.0
    if weather_data.get("rainfall_mm_24h") is not None:
        rainfall_mm = _safe_float(weather_data["rainfall_mm_24h"])
    elif weather_data.get("rainfall_mm") is not None:
        rainfall_mm = _safe_float(weather_data["rainfall_mm"])
    elif weather_data.get("precipitation_mm") is not None:
        rainfall_mm = _safe_float(weather_data["precipitation_mm"])

    # 2. Rain Probability
    rain_prob = _safe_float(weather_data.get("rain_probability", 0.0))

    # 3. WMO Code & Condition parsing
    condition_raw = str(weather_data.get("condition", ""))
    wmo_code: Optional[int] = None
    wmo_match = re.search(r"wmo\s*(?:weather\s*code)?\s*(\d+)", condition_raw, re.IGNORECASE)
    if wmo_match:
        wmo_code = int(wmo_match.group(1))
    elif weather_data.get("weathercode") is not None:
        try:
            wmo_code = int(weather_data["weathercode"])
        except (ValueError, TypeError):
            wmo_code = None
    elif weather_data.get("weather_code") is not None:
        try:
            wmo_code = int(weather_data["weather_code"])
        except (ValueError, TypeError):
            wmo_code = None

    # 4. Determine if rain is likely
    is_wmo_rain = wmo_code in WMO_RAIN_CODES if wmo_code is not None else False
    is_text_rain = any(
        w in condition_raw.lower()
        for w in ("rain", "पाऊस", "barish", "drizzle", "shower", "thunderstorm")
    )
    is_precip_high = rainfall_mm >= 2.5 or rain_prob >= 50.0

    is_rain = is_precip_high or is_wmo_rain or is_text_rain

    return NormalizedWeather(
        location=str(weather_data.get("location", "Unknown")),
        temperature_c=_safe_float(weather_data.get("temperature_c")) if weather_data.get("temperature_c") is not None else None,
        relative_humidity_pct=_safe_float(weather_data.get("relative_humidity_pct")) if weather_data.get("relative_humidity_pct") is not None else None,
        rainfall_mm=rainfall_mm,
        rain_probability_pct=rain_prob,
        wind_speed_kmh=_safe_float(weather_data.get("wind_speed_kmh", 0.0)),
        condition_text=condition_raw,
        wmo_code=wmo_code,
        is_rain_forecast=is_rain,
        is_live_api=bool(weather_data.get("is_live_api", False)),
        is_available=bool(weather_data.get("available", True)),
    )


# Alias for contract nomenclature
normalize_weather_contract = normalize_weather_payload
