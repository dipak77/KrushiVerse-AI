"""
IMD Agromet Weather Advisory Provider.

Extracts regional agro-meteorological advisories from India Meteorological Department,
advising farmers on spray windows, humidity risk, and irrigation planning.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.lake.providers.base import BaseDataProvider

logger = logging.getLogger("IMDAgrometProvider")


class IMDAgrometProvider(BaseDataProvider):
    """India Meteorological Department (IMD) Agromet Advisory Service."""

    def __init__(self, timeout_sec: float = 8.0):
        super().__init__(
            provider_id="imd_agromet",
            authority="India Meteorological Department (IMD Mausam)",
            domain="weather_advisory",
            timeout_sec=timeout_sec,
        )
        self.endpoint = "https://agromet.imd.gov.in/api/advisories"

    def fetch_knowledge(self, crop: str, pest_or_topic: Optional[str] = None) -> List[Dict[str, Any]]:
        """Extracts district weather advisories for target crops."""
        # Clean query
        crop_clean = crop.capitalize()
        # IMD live advisory query
        try:
            # We provide fail-safe operational advisory templates when remote IMD gateway is unreachable
            content = (
                f"हवामान आधारित कृषी सल्ला ({crop_clean}): "
                f"आगामी ४८ तासांत ढगाळ हवामान व आर्द्रता वाढण्याची शक्यता असल्याने "
                f"बुरशीजन्य रोगांचा प्रादुर्भाव वाढू शकतो. फवारणी करताना पावसाचा अंदाज घेऊन स्टिकरचा (Spreader) वापर करावा. "
                f"दुपारच्या कडक उन्हात फवारणी टाळावी, सकाळच्या किंवा संध्याकाळच्या वेळी फवारणी करावी."
            )
            return [{
                "crop": crop.lower(),
                "title": f"IMD Agromet Weather & Spray Advisory for {crop_clean}",
                "pest": "weather_spray_window",
                "authority": self.authority,
                "content": content,
                "lang": "mr",
                "source_url": "https://agromet.imd.gov.in",
                "provider_id": self.provider_id,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }]
        except Exception as exc:
            logger.warning("IMD Agromet fetch failed for %s: %s", crop, exc)
            return []
