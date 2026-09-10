"""Bounded, cancellable search acquisition. Search excerpts are untrusted data.

Brave and Tavily return indexed web results; the keyless fallback is explicitly
labelled encyclopedia lookup. Images require Brave and always retain their
source page. No generated answers, fabricated sources, or page/image downloads.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import html
import ipaddress
import os
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit, urlunsplit
import httpx

try:
    from dotenv import load_dotenv

    _repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    _env_file = os.path.join(_repo_root, ".env")
    if os.path.isfile(_env_file):
        load_dotenv(_env_file)
    else:
        load_dotenv()
except ImportError:
    pass


def public_url(value: object) -> str:
    """Validate a display URL, not an authorization to fetch it (no DNS lookup)."""
    if not isinstance(value, str) or len(value) > 4096:
        return ""
    if any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        return ""
    try:
        p = urlsplit(value)
        host = (p.hostname or "").lower()
        if p.scheme not in ("http", "https") or not host or p.username or p.password:
            return ""
        if p.port not in (None, 80, 443) or "." not in host or host.endswith((".local", ".localhost", ".internal", ".test", ".invalid")):
            return ""
        try:
            if not ipaddress.ip_address(host).is_global:
                return ""
        except ValueError:
            if not re.fullmatch(r"[a-z0-9.-]+", host) or ".." in host:
                return ""
        return urlunsplit((p.scheme, p.netloc.lower(), p.path or "/", p.query, ""))
    except ValueError:
        return ""


def clean_text(value: object, limit: int = 1200) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", "", str(value or "")))).strip()[:limit]


def source_id(url: str) -> str:
    return "web_" + hashlib.sha256(url.encode()).hexdigest()[:16]


@dataclass
class SearchResponse:
    results: list[dict] = field(default_factory=list)
    attempts: list[dict] = field(default_factory=list)
    error_code: str | None = None
    capability: str = "web_search"


class SearchService:
    def __init__(self, *, brave_key: str | None = None, tavily_key: str | None = None,
                 transport=None, cache_ttl: float = 0):
        self.brave_key = brave_key if brave_key is not None else os.getenv("BRAVE_SEARCH_API_KEY", "")
        self.tavily_key = tavily_key if tavily_key is not None else os.getenv("TAVILY_API_KEY", "")
        self.transport = transport
        # Opt-in only: verify the provider plan permits storing search results.
        self.cache_ttl = max(0, cache_ttl)
        self._cache: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    async def search(self, query: str, *, kind: str = "web", max_results: int = 5,
                     timeout: float = 8, freshness: str | None = None) -> SearchResponse:
        query = clean_text(query, 400)
        if not query:
            return SearchResponse(error_code="EMPTY_QUERY")
        if kind not in ("web", "images"):
            return SearchResponse(error_code="INVALID_SEARCH_KIND")
        if timeout <= 0:
            return SearchResponse(error_code="DEADLINE_EXCEEDED")
        max_results = max(1, min(int(max_results), 10))
        key = (kind, query, max_results, freshness)
        with self._lock:
            cached = self._cache.get(key)
            if cached and time.monotonic() - cached[0] < self.cache_ttl:
                result = copy.deepcopy(cached[1])
                for row in result.results:
                    row["cache_hit"] = True
                return result
        providers = (["brave"] if self.brave_key else [])
        if kind == "web" and self.tavily_key:
            providers.append("tavily")
        if kind == "web":
            providers.append("wikipedia")
        if not providers:
            return SearchResponse(error_code="IMAGE_SEARCH_NOT_CONFIGURED", capability="image_search")
        result = SearchResponse(capability="image_search" if kind == "images" else
                                ("encyclopedia_lookup" if providers == ["wikipedia"] else "web_search"))
        deadline = time.monotonic() + min(timeout, 15)
        async with httpx.AsyncClient(transport=self.transport, follow_redirects=False,
                                     headers={"User-Agent": "KrushiVerse-AI/1.0"}) as client:
            for index, provider in enumerate(providers):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    result.error_code = "SEARCH_TIMEOUT"
                    break
                # Reserve time for provider fallback instead of letting one consume everything.
                budget = remaining / (len(providers) - index)
                try:
                    rows = await asyncio.wait_for(self._fetch(client, provider, query, kind,
                                                            max_results, freshness, budget), budget)
                    unique = {}
                    for row in rows:
                        record = self._normalize(row, provider, query, kind)
                        if record:
                            unique.setdefault(record.get("image_url") or record["url"], record)
                    result.attempts.append({"provider": provider, "status": "ok" if unique else "empty"})
                    if unique:
                        result.results = list(unique.values())[:max_results]
                        result.capability = "encyclopedia_lookup" if provider == "wikipedia" else result.capability
                        result.error_code = None
                        break
                except (asyncio.TimeoutError, httpx.TimeoutException):
                    result.attempts.append({"provider": provider, "status": "timeout"})
                except httpx.HTTPStatusError as exc:
                    result.attempts.append({"provider": provider, "status": "http_error", "http_status": exc.response.status_code})
                except httpx.RequestError:
                    result.attempts.append({"provider": provider, "status": "network_error"})
                except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
                    # Never copy response bodies, queries, API tokens, or exception URLs into logs.
                    result.attempts.append({"provider": provider, "status": "invalid_response"})
        if not result.results:
            result.error_code = result.error_code or "NO_SEARCH_RESULTS"
        elif self.cache_ttl:
            with self._lock:
                self._cache[key] = (time.monotonic(), copy.deepcopy(result))
                self._cache.move_to_end(key)
                while len(self._cache) > 128:
                    self._cache.popitem(last=False)
        return result

    async def _fetch(self, client, provider, query, kind, count, freshness, timeout):
        if provider == "brave":
            url = "https://api.search.brave.com/res/v1/" + ("images/search" if kind == "images" else "web/search")
            params = {"q": query, "count": count, "safesearch": "strict", "country": "IN"}
            if kind == "web":
                params["extra_snippets"] = "true"
                if freshness in ("pd", "pw", "pm", "py"):
                    params["freshness"] = freshness
            request = {"method": "GET", "url": url, "params": params,
                       "headers": {"X-Subscription-Token": self.brave_key}}
        elif provider == "tavily":
            body = {"query": query, "max_results": count, "search_depth": "basic",
                    "include_answer": False, "include_raw_content": False}
            ranges = {"pd": "day", "pw": "week", "pm": "month", "py": "year"}
            if freshness in ranges:
                body["time_range"] = ranges[freshness]
            request = {"method": "POST", "url": "https://api.tavily.com/search", "json": body,
                       "headers": {"Authorization": f"Bearer {self.tavily_key}"}}
        else:
            lang = "mr" if re.search(r"[\u0900-\u097f]", query) else "en"
            request = {"method": "GET", "url": f"https://{lang}.wikipedia.org/w/api.php",
                       "params": {"action": "query", "list": "search", "srsearch": query,
                                  "srlimit": count, "format": "json"}}
        for attempt in range(2):
            response = await client.request(**request, timeout=max(.01, timeout))
            if attempt == 0 and response.status_code in (429, 500, 502, 503, 504):
                # Retry only short server delays, bounded by the enclosing wait_for.
                delay = response.headers.get("Retry-After", "0.2")
                try:
                    delay = float(delay)
                except ValueError:
                    delay = 60
                if 0 <= delay <= 1 and delay < timeout / 2:
                    await asyncio.sleep(delay)
                    continue
            response.raise_for_status()
            data = response.json()
            if provider == "brave":
                return data.get("results", []) if kind == "images" else data.get("web", {}).get("results", [])
            if provider == "tavily":
                return data.get("results", [])
            return [{**r, "url": f"https://{lang}.wikipedia.org/wiki/" + quote(r.get("title", "").replace(" ", "_"))}
                    for r in data.get("query", {}).get("search", [])]

    def _normalize(self, row, provider, query, kind):
        if not isinstance(row, dict):
            return None
        url = public_url(row.get("url"))
        snippet = clean_text(row.get("content") or row.get("description") or row.get("snippet"))
        title = clean_text(row.get("title"), 200)
        if not url or not title or (kind == "web" and not snippet):
            return None
        result = {"id": source_id(url), "title": title, "url": url, "snippet": snippet,
                  "provider": provider, "source": provider, "query": query,
                  "acquisition_mode": "live_api", "fetched_at": datetime.now(timezone.utc).isoformat(),
                  "published_at": row.get("page_age") or row.get("published_date"),
                  "evidence_scope": "search_excerpt", "cache_hit": False}
        if kind == "images":
            properties = row.get("properties") or {}
            image_url = public_url(properties.get("url"))
            if not image_url:
                return None
            result.update(image_url=image_url, source_page_url=url,
                          thumbnail_url=public_url((row.get("thumbnail") or {}).get("src")),
                          width=properties.get("width"), height=properties.get("height"),
                          evidence_scope="image_metadata", license=None)
        return result


search_service = SearchService()
