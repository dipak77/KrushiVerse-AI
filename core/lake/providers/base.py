"""Base classes and interfaces for Verified Agronomic Data Providers."""

from __future__ import annotations

import abc
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("DataProvider")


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
        }
        """
        raise NotImplementedError

    def is_available(self) -> bool:
        """Health check probe for the provider endpoint."""
        return True
