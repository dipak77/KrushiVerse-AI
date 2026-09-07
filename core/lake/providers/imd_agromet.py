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
    """India Meteorological Department (IMD) Agromet Advisory Service.

    F09: this provider performs a REAL HTTP fetch against the IMD endpoint.
    When the network is unavailable (or the endpoint does not serve machine
    advisories), it returns [] — provider unavailable. It NEVER invents a
    dated 48-hour forecast template labeled as IMD output.
    """

    def __init__(self, timeout_sec: float = 8.0):
        super().__init__(
            provider_id="imd_agromet",
            authority="India Meteorological Department (IMD Mausam)",
            domain="weather_advisory",
            timeout_sec=timeout_sec,
        )
        self.endpoint = "https://agromet.imd.gov.in/api/advisories"

    def fetch_knowledge(self, crop: str, pest_or_topic: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch district weather advisories; [] when unreachable."""
        crop_clean = crop.strip().lower()
        if not crop_clean:
            return []
        try:
            import urllib.parse

            url = self.endpoint + "?" + urllib.parse.urlencode({"crop": crop_clean})
            req = urllib.request.Request(url, headers={"User-Agent": "KrushiVerse-AI/3.0"})
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                import json as _json

                data = _json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            logger.warning("IMD Agromet live fetch unavailable for %s: %s", crop, exc)
            return []
        items: List[Dict[str, Any]] = []
        bulletins = data.get("bulletins") or data.get("advisories") or []
        for b in bulletins[:5]:
            if not isinstance(b, dict):
                continue
            text = str(b.get("text") or b.get("advisory") or "").strip()
            if not text:
                continue
            items.append({
                "crop": crop_clean,
                "title": str(b.get("title") or f"IMD Agromet Advisory for {crop_clean}"),
                "pest": "weather_spray_window",
                "authority": self.authority,
                "content": text,
                "lang": "mr",
                "source_url": str(b.get("url") or self.endpoint),
                "provider_id": self.provider_id,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "acquisition_mode": "live_api",
                "district": b.get("district"),
                "issued_at": b.get("issued_at") or b.get("issue_time"),
                "valid_until": b.get("valid_until") or b.get("validity"),
            })
        return items
