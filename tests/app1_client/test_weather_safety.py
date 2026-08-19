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
