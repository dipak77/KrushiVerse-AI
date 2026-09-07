"""
AGMARKNET Mandi Price & Market Trends Provider.

Fetches agricultural market arrivals, minimum/maximum/modal prices from
APMC mandis across Maharashtra and India, translating them into structured
economic package-of-practice advisories for farmers.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import urllib.request
import urllib.parse
import json

from core.lake.providers.base import BaseDataProvider

logger = logging.getLogger("AgmarknetProvider")


class AgmarknetProvider(BaseDataProvider):
    """AGMARKNET Directorate of Marketing & Inspection API Client."""

    def __init__(self, api_key: Optional[str] = None, timeout_sec: float = 8.0):
        super().__init__(
            provider_id="agmarknet_api",
            authority="AGMARKNET Directorate of Marketing & Inspection",
            domain="mandi_prices",
            timeout_sec=timeout_sec,
        )
        self.api_key = api_key or os.environ.get("DATA_GOV_IN_API_KEY", "")
        self.base_url = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

    def fetch_knowledge(self, crop: str, pest_or_topic: Optional[str] = None) -> List[Dict[str, Any]]:
        """Queries AGMARKNET for latest mandi modal prices and arrivals for target crop."""
        crop_clean = crop.capitalize()
        # If no API key is provided, return structured market guidance template
        if not self.api_key:
            logger.info("DATA_GOV_IN_API_KEY not configured; skipping live AGMARKNET network fetch.")
            return []

        params = {
            "api-key": self.api_key,
            "format": "json",
            "filters[commodity]": crop_clean,
            "filters[state]": "Maharashtra",
            "limit": 5,
        }
        url = f"{self.base_url}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "KrushiVerse-AI/3.0"})

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            records = data.get("records", [])
            items = []
            for r in records:
                market = r.get("market", "APMC")
                commodity = r.get("commodity", crop_clean)
                variety = r.get("variety", "")
                modal_price = r.get("modal_price", "N/A")
                date = r.get("arrival_date", datetime.now(timezone.utc).strftime("%d/%m/%Y"))
                content = (
                    f"{crop_clean} बाजार भाव ({market} कृषी उत्पन्न बाजार समिती): "
                    f"दिनांक: {date}, सरासरी/मोडल दर: ₹{modal_price} प्रति क्विंटल. "
                    f"शेतकऱ्यांनी प्रतवारी (Grading) करून शेतमाल विक्रीसाठी आणावा जेणेकरून चांगला दर मिळेल."
                )
                items.append({
                    "crop": crop.lower(),
                    "title": f"AGMARKNET {crop_clean} Market Price Update - {market}",
                    "pest": "mandi_price",
                    "authority": self.authority,
                    "content": content,
                    "lang": "mr",
                    "source_url": "https://agmarknet.gov.in",
                    "provider_id": self.provider_id,
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "acquisition_mode": "live_api",
                    # F10: market/commodity/variety/date identity — records for
                    # different markets must never collide downstream.
                    "market": market,
                    "commodity": commodity,
                    "variety": variety,
                    "arrival_date": date,
                    "modal_price": modal_price,
                })
            return items
        except Exception as exc:
            logger.warning("AGMARKNET API request failed for %s: %s", crop, exc)
            return []
