"""Base classes and interfaces for Verified Agronomic Data Providers."""

from __future__ import annotations

import abc
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("DataProvider")

# F09: every acquired record carries an explicit acquisition mode. A template
# must never gain authority from a provider class name, and nonempty output
# must never count as a live fetch.
ACQUISITION_MODES = ("live_api", "published_document", "curated_static", "synthetic")
LIVE_MODE = "live_api"


class BaseDataProvider(abc.ABC):
    """Abstract base class for Tier-1 agronomic data sources."""

    def __init__(self, provider_id: str, authority: str, domain: str, timeout_sec: float = 10.0):
        self.provider_id = provider_id
        self.authority = authority
        self.domain = domain
        self.timeout_sec = timeout_sec

    @abc.abstractmethod
    def fetch_knowledge(self, crop: str, pest_or_topic: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetches raw package-of-practice, price, or weather advisory data for crop.

        Returns a list of candidate knowledge items with schema:
        {
            "crop": str,
            "title": str,
            "pest": str,
            "authority": str,
            "content": str,
            "lang": "en" | "mr" | "hi",
            "source_url": str,
            "provider_id": str,
            "fetched_at": str,
            "acquisition_mode": "live_api" | "published_document" | "curated_static" | "synthetic",
        }

        Unavailable providers (no credentials, no network, endpoint down)
        return [] — never a fabricated "live-looking" record. Static guidance
        is labeled curated_static with no invented dates or forecasts.
        """
        raise NotImplementedError

    def is_available(self) -> bool:
        """Health check probe for the provider endpoint."""
        return True
