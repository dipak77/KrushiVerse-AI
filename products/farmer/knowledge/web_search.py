"""Web & open-web retrieval tools (DuckDuckGo, Wikipedia) with offline fallbacks."""

from __future__ import annotations

import re
import asyncio
import time
from typing import Any
from urllib.parse import quote_plus

import httpx

from products.farmer.config import settings


class WebSearchProvider:
    """
    Multi-backend web search for advanced RAG.
    Uses free/open endpoints — no API key required for core paths.
    """

    def __init__(self, timeout: float = 8.0):
        self.timeout = timeout
        self._cache: dict[str, tuple[float, list[dict]]] = {}
        self.cache_ttl = getattr(settings, "WEB_CACHE_TTL_SEC", 300)

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        """Compatibility for synchronous RAG callers; graph callers use async HTTP."""
        from products.farmer.knowledge.search_service import search_service
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(search_service.search(query, max_results=max_results, timeout=self.timeout)).results
        raise RuntimeError("Use await search_service.search() inside async execution")

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self.timeout,
            headers={"User-Agent": "KrushiVerse-AI-RAG/10 (+https://github.com/local; educational)"},
            follow_redirects=True,
        )

    def _duckduckgo_instant(self, query: str, max_results: int = 5) -> list[dict]:
        """Live DuckDuckGo Instant Answer API. Returns [] on ANY failure —
        prod-grace: a network error must never become a fake citation record
        (previously an error appended a 'DuckDuckGo unavailable' entry with an
        empty URL that flowed into evidence as if it were a source)."""
        out: list[dict] = []
        try:
            with self._client() as client:
                r = client.get(
                    "https://api.duckduckgo.com/",
                    params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
                )
                if r.status_code != 200:
                    return out
                data = r.json()
                if data.get("AbstractText"):
                    out.append({
                        "title": data.get("Heading") or query,
                        "snippet": data.get("AbstractText"),
                        "url": data.get("AbstractURL") or "https://duckduckgo.com/",
                        "source": "DuckDuckGo Instant Answer",
                        "provider": "duckduckgo",
                        "acquisition_mode": "live_api",
                    })
                for topic in data.get("RelatedTopics", [])[: max_results + 2]:
                    if isinstance(topic, dict) and topic.get("Text"):
                        out.append({
                            "title": (topic.get("Text") or "")[:80],
                            "snippet": topic.get("Text"),
                            "url": topic.get("FirstURL") or "https://duckduckgo.com/",
                            "source": "DuckDuckGo Related",
                            "provider": "duckduckgo",
                            "acquisition_mode": "live_api",
                        })
                    elif isinstance(topic, dict) and "Topics" in topic:
                        for t in topic["Topics"][:2]:
                            if t.get("Text"):
                                out.append({
                                    "title": t.get("Text", "")[:80],
                                    "snippet": t.get("Text"),
                                    "url": t.get("FirstURL") or "https://duckduckgo.com/",
                                    "source": "DuckDuckGo Related",
                                    "provider": "duckduckgo",
                                    "acquisition_mode": "live_api",
                                })
        except Exception:
            return []
        return out[:max_results]

    def _wikipedia_search(self, query: str, max_results: int = 3) -> list[dict]:
        out: list[dict] = []
        agri_words = ["पिक", "खत", "कीड", "रोग", "फवारणी", "पेरणी", "बियाणे", "शेत", "crop", "farm", "soil", "agri"]
        search_q = f"{query} agriculture India" if any(k in query.lower() for k in agri_words) else query
        try:
            with self._client() as client:
                for lang in ("mr", "en"):
                    r = client.get(
                        f"https://{lang}.wikipedia.org/w/api.php",
                        params={
                            "action": "query",
                            "list": "search",
                            "srsearch": search_q if lang == "en" else query,
                            "srlimit": max_results,
                            "format": "json",
                            "utf8": 1,
                        },
                    )
                    if r.status_code != 200:
                        continue
                    hits = r.json().get("query", {}).get("search", [])
                    for h in hits:
                        title = h.get("title", "")
                        snippet = re.sub(r"<[^>]+>", "", h.get("snippet", ""))
                        out.append({
                            "title": title,
                            "snippet": snippet,
                            "url": f"https://{lang}.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}",
                            "source": f"Wikipedia ({lang})",
                            "provider": "wikipedia",
                            "acquisition_mode": "live_api",
                        })
                    if out:
                        break
        except Exception:
            pass
        return out[:max_results]

    def _offline_web_stubs(self, query: str, max_results: int = 3) -> list[dict]:
        """Curated open-source pointers when network is unavailable.

        Prod-grace: these are POINTERS (titles/URLs), never advisory content.
        A previous version embedded invented crop-specific dosage numbers
        labeled as ICAR advisories — fabricated authority. Stubs carry
        acquisition_mode=curated_static + is_synthetic_stub so evidence
        filters can exclude them from live-grounded answers.
        """
        stubs = [
            {
                "title": "ICAR Open Agricultural Knowledge Hub",
                "snippet": "ICAR institute package-of-practices portal (offline pointer — open for current advisories).",
                "url": "https://icar.org.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
                "acquisition_mode": "curated_static",
                "is_synthetic_stub": True,
            },
            {
                "title": "Agmarknet mandi prices",
                "snippet": "Daily Indian mandi arrivals and modal prices — open government market intelligence.",
                "url": "https://agmarknet.gov.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
                "acquisition_mode": "curated_static",
                "is_synthetic_stub": True,
            },
            {
                "title": "IMD weather & agromet advisories",
                "snippet": "India Meteorological Department district forecasts and agro-met advisories for irrigation/pest timing.",
                "url": "https://mausam.imd.gov.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
                "acquisition_mode": "curated_static",
                "is_synthetic_stub": True,
            },
            {
                "title": "data.gov.in agriculture datasets",
                "snippet": "Government open datasets for crops, production, and schemes usable for RAG grounding.",
                "url": "https://data.gov.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
                "acquisition_mode": "curated_static",
                "is_synthetic_stub": True,
            },
        ]
        q = query.lower()
        ranked = stubs
        if any(k in q for k in ("price", "mandi", "market", "भाव")):
            ranked = [stubs[1], stubs[0], stubs[3]]
        elif any(k in q for k in ("weather", "rain", "हवामान", "पाऊस")):
            ranked = [stubs[2], stubs[0], stubs[1]]
        elif any(k in q for k in ("scheme", "subsidy", "योजना")):
            ranked = [stubs[3], stubs[0], stubs[1]]
        return ranked[:max_results]

    def to_rag_docs(self, hits: list[dict]) -> list[dict]:
        from products.farmer.knowledge.search_service import public_url, source_id
        docs = []
        for i, h in enumerate(hits):
            url = public_url(h.get("url"))
            if not url or h.get("acquisition_mode") != "live_api" or h.get("is_synthetic_stub") or not h.get("snippet"):
                continue
            docs.append({
                "id": source_id(url),
                "category": "Web",
                "title": h.get("title") or "Web result",
                "content": f"{h.get('title', '')}. {h.get('snippet', '')} Source: {h.get('source')} URL: {h.get('url', '')}",
                "metadata": h,
                "source": h.get("source", "web"),
                "url": h.get("url", ""),
                "provider": h.get("provider", "web"),
            })
        return docs


web_search_provider = WebSearchProvider()
