"""
Weather Specialist Tool for KrushiVerse-AI LangGraph Orchestrator.

Invariants:
1. Accommodates Open-Meteo HTTP 6.0s timeout with a minimum 8.0s tool budget.
2. Normalizes contracts via weather_contract.py (rainfall_mm_24h, WMO codes).
3. Restricts calls to allowlisted cities; never invents forecast numbers.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict

from core.agents.langgraph_orchestrator.state import ToolResult, ToolWorkerInput
from core.agents.langgraph_orchestrator.weather_contract import (
    ALLOWLISTED_WEATHER_CITIES,
    normalize_weather_contract,
)
from products.farmer.live_feeds.weather_feed import weather_feed

logger = logging.getLogger("WeatherTool")


async def run_weather_tool(inp: ToolWorkerInput) -> ToolResult:
    """Executes live weather query via Open-Meteo with bounded execution."""
    if not inp.get("enable_live_feeds", True):
        return ToolResult(
            status="unavailable",
            data={"reason": "Live feeds disabled via RequestOptions"},
            evidence_class="unavailable",
            error_code="LIVE_FEEDS_DISABLED",
        )

    # Resolve city
    payload = inp.get("payload") or {}
    entities = payload.get("entities") or {}
    locations = entities.get("locations") or []
    farm = inp.get("farm_profile") or {}

    city = None
    for loc in locations:
        cl = str(loc).lower().strip()
        if cl in ALLOWLISTED_WEATHER_CITIES:
            city = cl
            break

    if not city and farm and farm.get("known", True):
        dist = str(farm.get("location", {}).get("district", "")).lower().strip()
        if dist in ALLOWLISTED_WEATHER_CITIES:
            city = dist

    if not city:
        from core.agents.langgraph_orchestrator.planner_node import resolve_allowlisted_city
        city = resolve_allowlisted_city(locations, farm, payload.get("query") or "")
    if not city:
        return ToolResult(status="unavailable", evidence_class="unavailable", error_code="MISSING_LOCATION")

    # Budget calculation
    deadline = inp.get("deadline_monotonic")
    timeout = 8.0
    if deadline is not None:
        rem = deadline - time.monotonic() - 0.3
        timeout = min(8.0, rem)
        if timeout <= 0:
            return ToolResult(status="unavailable", evidence_class="unavailable", error_code="WEATHER_TIMEOUT")

    try:
        raw_weather = await asyncio.wait_for(
            asyncio.to_thread(weather_feed.get_weather, city),
            timeout=timeout,
        )
        if not raw_weather or not raw_weather.get("available", True):
            return ToolResult(
                status="unavailable",
                data={"city": city, "status": "unavailable"},
                evidence_class="unavailable",
                error_code="WEATHER_API_UNAVAILABLE",
            )

        from dataclasses import asdict, is_dataclass

        norm = normalize_weather_contract(raw_weather)
        norm_dict = asdict(norm) if is_dataclass(norm) else dict(norm)
        norm_dict["rainfall_mm_24h"] = norm.rainfall_mm_24h
        norm_dict["is_rain_imminent"] = norm.is_rain_imminent
        norm_dict["condition"] = norm.condition
        return ToolResult(
            status="ok",
            data=norm_dict,
            evidence_class="live_api",
            citations=[{
                "id": "open_meteo_live",
                "title": f"Open-Meteo Live Forecast ({city.title()})",
                "source": "Open-Meteo",
                "score": 1.0,
            }],
        )
    except asyncio.TimeoutError:
        logger.warning("Weather tool timed out for city %s after %.2fs", city, timeout)
        return ToolResult(
            status="unavailable",
            data={"city": city, "status": "timeout"},
            evidence_class="unavailable",
            error_code="WEATHER_TIMEOUT",
        )
    except Exception as e:
        logger.error("Weather tool failed for city %s: %s", city, e)
        return ToolResult(
            status="unavailable",
            data={"city": city, "error": str(e)},
            evidence_class="unavailable",
            error_code=type(e).__name__,
        )
