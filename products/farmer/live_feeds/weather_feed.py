from datetime import datetime, timezone
from typing import Any, Dict

import httpx

# Live weather via Open-Meteo with explicit fallback labeling (acquisition_mode)
# No random synthetic fallback — unavailable returns nulls with acquisition_mode="unavailable"
class WeatherFeedProvider:
    """Live weather data provider using Open-Meteo API with honest source provenance.
    acquisition_mode: "live_api" when Open-Meteo succeeds, "unavailable" on failure (no synthetic random).
    """

    def __init__(self):
        self.city_coordinates = {
            "pune": (18.5204, 73.8567),
            "solapur": (17.6599, 75.9064),
            "latur": (18.4088, 76.5604),
            "nashik": (19.9975, 73.7898),
            "akola": (20.7002, 77.0082),
        }

    def get_weather(self, location: str = "Pune") -> Dict[str, Any]:
        loc_clean = (location or "Pune").strip()
        coordinates = self.city_coordinates.get(loc_clean.lower())
        if coordinates is None:
            return self._unavailable(loc_clean, "unsupported_location")

        try:
            response = httpx.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": coordinates[0],
                    "longitude": coordinates[1],
                    "current": (
                        "temperature_2m,relative_humidity_2m,weather_code,"
                        "wind_speed_10m"
                    ),
                    "daily": "precipitation_sum",
                    "timezone": "Asia/Kolkata",
                    "forecast_days": 1,
                },
                timeout=6.0,
                follow_redirects=True,
            )
            response.raise_for_status()
            payload = response.json()
            current = payload.get("current") or {}
            precipitation = (payload.get("daily") or {}).get("precipitation_sum") or []
            required = ("temperature_2m", "relative_humidity_2m", "wind_speed_10m")
            if not all(current.get(field) is not None for field in required):
                raise ValueError("Open-Meteo response omitted required current measurements")
            rain_24h = precipitation[0] if precipitation else None
            alerts = []
            if rain_24h is not None and float(rain_24h) > 20:
                alerts.append(
                    "Moderate to heavy rain is forecast; verify local conditions before spraying."
                )
            return {
                "location": loc_clean,
                "timestamp": current.get("time") or datetime.now(timezone.utc).isoformat(),
                "source": "Open-Meteo live API",
                "provider": "open-meteo",
                "acquisition_mode": "live_api",
                "disclaimer": None,
                "temperature_c": current["temperature_2m"],
                "relative_humidity_pct": current["relative_humidity_2m"],
                "rainfall_mm_24h": rain_24h,
                "wind_speed_kmh": current["wind_speed_10m"],
                "condition": f"WMO weather code {current.get('weather_code')}",
                "weather_alerts": alerts,
                "is_live_api": True,
                "available": True,
            }
        except Exception as exc:
            return self._unavailable(loc_clean, type(exc).__name__)

    @staticmethod
    def _unavailable(location: str, reason: str) -> Dict[str, Any]:
        return {
            "location": location.capitalize(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": None,
            "provider": "unavailable",
            "acquisition_mode": "unavailable",
            "disclaimer": "Live weather unavailable — no synthetic fallback; not live telemetry",
            "temperature_c": None,
            "relative_humidity_pct": None,
            "rainfall_mm_24h": None,
            "wind_speed_kmh": None,
            "condition": "Weather data unavailable",
            "weather_alerts": ["Live weather is unavailable; no weather-based action was generated."],
            "is_live_api": False,
            "available": False,
            "unavailable_reason": reason,
        }

weather_feed = WeatherFeedProvider()

