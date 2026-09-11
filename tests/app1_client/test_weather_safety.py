from __future__ import annotations

import httpx

from products.farmer.live_feeds.weather_feed import WeatherFeedProvider


class _Response:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {
            "current": {
                "time": "2026-08-19T12:00",
                "temperature_2m": 28.0,
                "relative_humidity_2m": 72,
                "weather_code": 3,
                "wind_speed_10m": 11.0,
            },
            "daily": {"precipitation_sum": [4.5]},
        }


def test_weather_uses_live_measurements(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: _Response())

    result = WeatherFeedProvider().get_weather("Pune")

    assert result["is_live_api"] is True
    assert result["relative_humidity_pct"] == 72
    assert result["rainfall_mm_24h"] == 4.5


def test_weather_failure_does_not_invent_measurements(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "get", fail)

    result = WeatherFeedProvider().get_weather("Pune")

    assert result["available"] is False
    assert result["temperature_c"] is None
    assert result["relative_humidity_pct"] is None


def test_weather_error_state_is_localized(monkeypatch):
    """F11: the unavailable-data state must speak the requested language,
    never Marathi-only, and must name the city that failed."""
    import factory.weather_service as ws

    monkeypatch.setattr(ws, "fetch_open_meteo", lambda lat, lon: (_ for _ in ()).throw(RuntimeError("net down")))

    en = ws.build_weather_chat_response("weather?", city="Pune", language="en")
    assert "currently unavailable" in en["answer"]
    assert "पुणे" in en["answer"]  # resolved city name stays localized
    assert en["mode"] == "weather_error"

    hi = ws.build_weather_chat_response("weather?", city="Pune", language="hi")
    assert "उपलब्ध नहीं" in hi["answer"]

    mr = ws.build_weather_chat_response("weather?", city="Pune", language="mr")
    assert "उपलब्ध नाही" in mr["answer"]


def test_weather_default_city_is_disclosed_not_silent(monkeypatch):
    """F11: an unspecified city falls back to Pune ONLY with an explicit
    disclosure, never displayed as if user-selected."""
    import factory.weather_service as ws

    loc = ws.resolve_location("weather update")
    assert loc.source == "default"
    assert loc.ask_city_hint is True

    # Narrative path with a stubbed successful fetch must carry the hint.
    days = [{"date": "2026-09-10", "max_temp": 30, "min_temp": 22,
             "precipitation": 0.0, "precip_prob": 10, "wind_max": 12,
             "weathercode": 2}]
    monkeypatch.setattr(ws, "fetch_open_meteo", lambda lat, lon: {"days": days, "current": {}})
    en = ws.build_weather_chat_response("weather update", language="en")
    assert "not specified" in en["answer"]
    assert "Pune" in en["answer"]
