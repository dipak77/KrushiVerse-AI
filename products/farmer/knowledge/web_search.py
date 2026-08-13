"""Web & open-web retrieval tools (DuckDuckGo, Wikipedia) with offline fallbacks."""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import quote_plus

import httpx

from apps.farmer_client_app.config import settings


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
        clean_q = re.sub(r"\b(kay ahe|kon ahet|mhanje kay|kay aahe|काय आहे|कोण आहेत|म्हणजे काय|माहिती)\b", "", query, flags=re.I).strip()
        search_term = clean_q if len(clean_q) > 2 else query

        cache_key = f"{search_term}::{max_results}"
        now = time.time()
        if cache_key in self._cache:
            ts, hits = self._cache[cache_key]
            if now - ts < self.cache_ttl:
                return hits

        results: list[dict] = []
        results.extend(self._duckduckgo_instant(search_term, max_results=max_results))
        if len(results) < max_results:
            results.extend(self._wikipedia_search(search_term, max_results=max_results - len(results)))
        if len(results) < 2:
            results.extend(self._offline_web_stubs(query, max_results=max_results))

        # Deduplicate by URL/title
        seen = set()
        unique = []
        for r in results:
            key = (r.get("url") or r.get("title") or "").lower()
            if key and key not in seen:
                seen.add(key)
                unique.append(r)
        unique = unique[:max_results]
        self._cache[cache_key] = (now, unique)
        return unique

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self.timeout,
            headers={"User-Agent": "KrushiVerse-AI-RAG/10 (+https://github.com/local; educational)"},
            follow_redirects=True,
        )

    def _duckduckgo_instant(self, query: str, max_results: int = 5) -> list[dict]:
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
                    })
                for topic in data.get("RelatedTopics", [])[: max_results + 2]:
                    if isinstance(topic, dict) and topic.get("Text"):
                        out.append({
                            "title": (topic.get("Text") or "")[:80],
                            "snippet": topic.get("Text"),
                            "url": topic.get("FirstURL") or "https://duckduckgo.com/",
                            "source": "DuckDuckGo Related",
                            "provider": "duckduckgo",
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
                                })
        except Exception as e:
            out.append({
                "title": "DuckDuckGo unavailable",
                "snippet": f"Live web search failed ({type(e).__name__}); using local+fallback knowledge.",
                "url": "",
                "source": "web_error",
                "provider": "duckduckgo",
            })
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
                        })
                    if out:
                        break
        except Exception:
            pass
        return out[:max_results]

    def _offline_web_stubs(self, query: str, max_results: int = 3) -> list[dict]:
        """Curated open-source pointers when network is unavailable."""
        q = query.lower()
        
        # Specific ICAR / SAU Agricultural Advisories for Common Queries
        if any(k in q for k in ("कापूस", "cotton")) and any(k in q for k in ("अळी", "बोंड", "निंबोळी", "bollworm")):
            agri_snippet = "ICAR-CICR Cotton Advisory: 5% Neem Seed Kernel Extract (NSKE @ 50 ml/10L water or 500 ml/200L water/acre) for early bollworm control. Install 5 pheromone traps/acre."
        elif any(k in q for k in ("सोयाबीन", "soybean")):
            agri_snippet = "ICAR-IISR Soybean Advisory: For flower stage, apply 19:19:19 NPK @ 50g/15L water. For stem fly/girdle beetle, spray Thiamethoxam 12.6% + Lambda-cyhalothrin 9.5% ZC @ 2.5 ml/10L."
        elif any(k in q for k in ("तीळ", "sesame")):
            agri_snippet = "ICAR-IIOR Sesame Advisory: Provide light irrigation at flowering & capsule formation stage. Avoid waterlogging to prevent root rot."
        else:
            agri_snippet = f"For query '{query}': consult ICAR institute package-of-practices, IPM guides, and SAU advisories (public educational sources)."

        stubs = [
            {
                "title": "ICAR Open Agricultural Knowledge Hub",
                "snippet": agri_snippet,
                "url": "https://icar.org.in",
                "source": "ICAR-CICR Package of Practices",
                "provider": "offline_catalog",
            },
            {
                "title": "Agmarknet mandi prices",
                "snippet": "Daily Indian mandi arrivals and modal prices — open government market intelligence.",
                "url": "https://agmarknet.gov.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
            },
            {
                "title": "IMD weather & agromet advisories",
                "snippet": "India Meteorological Department district forecasts and agro-met advisories for irrigation/pest timing.",
                "url": "https://mausam.imd.gov.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
            },
            {
                "title": "data.gov.in agriculture datasets",
                "snippet": "Government open datasets for crops, production, and schemes usable for RAG grounding.",
                "url": "https://data.gov.in",
                "source": "Open Source Catalog (offline)",
                "provider": "offline_catalog",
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
        docs = []
        for i, h in enumerate(hits):
            docs.append({
                "id": f"web_{i}_{abs(hash(h.get('url') or h.get('title') or i)) % 10_000_000}",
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
