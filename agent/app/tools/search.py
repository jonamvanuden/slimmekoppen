"""Web search for competitor research. Brave Search API if a key is set, else DuckDuckGo's HTML page."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from ..config import settings
from .web import UA

log = logging.getLogger(__name__)

# Directories, marketplaces and socials are not competitors.
NOT_COMPETITORS = re.compile(
    r"(google|bing|duckduckgo|facebook|instagram|linkedin|twitter|x\.com|youtube|tiktok|pinterest|wikipedia|"
    r"marktplaats|bol\.com|amazon|trustpilot|kiyoh|werkspot|thuisbezorgd|tripadvisor|yelp|kvk\.nl|"
    r"openingstijden|telefoonboek|detelefoongids|indeed|glassdoor|startpagina|gouden-gids|goudengids)",
    re.I,
)


@dataclass
class Hit:
    title: str
    url: str
    snippet: str
    age: str = ""


def _domain(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


async def _brave(client: httpx.AsyncClient, q: str) -> list[Hit]:
    r = await client.get(
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": q, "country": "nl", "search_lang": "nl", "count": 10},
        headers={"X-Subscription-Token": settings.brave_api_key, "Accept": "application/json"},
    )
    r.raise_for_status()
    return [
        Hit(i.get("title", ""), i.get("url", ""), re.sub("<[^>]+>", "", i.get("description", "")))
        for i in r.json().get("web", {}).get("results", [])
    ]


async def _ddg(client: httpx.AsyncClient, q: str) -> list[Hit]:
    r = await client.post("https://html.duckduckgo.com/html/", data={"q": q, "kl": "nl-nl"})
    r.raise_for_status()
    hits = []
    for m in re.finditer(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>',
        r.text,
        flags=re.S,
    ):
        href = unescape(m.group(1))
        if "uddg=" in href:  # DDG redirect wrapper
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        strip = lambda s: unescape(re.sub("<[^>]+>", "", s)).strip()  # noqa: E731
        hits.append(Hit(strip(m.group(2)), href, strip(m.group(3))))
    return hits


async def find_competitors(queries: list[str], own_url: str, limit: int = 4) -> list[Hit]:
    own = _domain(own_url)
    found: dict[str, Hit] = {}
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as client:
        for q in queries[:3]:
            try:
                hits = await (_brave(client, q) if settings.brave_api_key else _ddg(client, q))
            except httpx.HTTPError as e:
                log.warning("search failed for %r: %s", q, e)
                continue
            for h in hits:
                d = _domain(h.url)
                if not d or d == own or d in found or NOT_COMPETITORS.search(d):
                    continue
                found[d] = h
                if len(found) >= limit:
                    return list(found.values())
    return list(found.values())


async def web_search(query: str, lang: str = "nl", *, news: bool = False, freshness: str | None = None,
                     count: int = 10) -> list[Hit]:
    """One search, Brave if configured (web or news), else DuckDuckGo HTML (web only). Never raises."""
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as client:
        try:
            if settings.brave_api_key:
                params = {"q": query, "count": count, "country": "de" if lang == "de" else "nl", "search_lang": lang}
                if freshness:
                    params["freshness"] = freshness
                r = await client.get(
                    f"https://api.search.brave.com/res/v1/{'news' if news else 'web'}/search", params=params,
                    headers={"X-Subscription-Token": settings.brave_api_key, "Accept": "application/json"},
                )
                r.raise_for_status()
                data = r.json()
                items = data.get("results") if news else (data.get("web") or {}).get("results")
                return [Hit(re.sub("<[^>]+>", "", i.get("title", "")), i.get("url", ""),
                            unescape(re.sub("<[^>]+>", "", i.get("description", ""))), i.get("page_age") or i.get("age") or "")
                        for i in items or [] if i.get("url")]
            if news:
                return []
            return (await _ddg(client, query))[:count]
        except (httpx.HTTPError, ValueError) as e:
            log.warning("web_search %r failed: %s", query, e)
            return []


def is_directory(url: str) -> bool:
    return bool(NOT_COMPETITORS.search(_domain(url)))
