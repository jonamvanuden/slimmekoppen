"""Website reading: Crawl4AI (headless browser, clean markdown) with an HTTPX fallback."""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Awaitable, Callable
from urllib.parse import urljoin, urldefrag, urlparse

import httpx

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (compatible; SlimmeKoppenDemo/1.0; +https://slimmekoppenzonderkoppijn.nl/bot)"

# Pages that tell us most about a small business, best first.
PRIORITY = [
    ("prijs", 9), ("prijz", 9), ("tarie", 9), ("pricing", 9), ("kosten", 8),
    ("dienst", 8), ("service", 8), ("aanbod", 8), ("product", 7), ("assortiment", 7), ("oplossing", 6),
    ("over", 7), ("about", 7), ("wie-zijn", 7), ("werkwijze", 6), ("team", 4),
    ("contact", 5), ("faq", 5), ("veelgestelde", 5), ("voorwaarden", 3), ("offerte", 6),
]
SKIP = re.compile(
    r"\.(pdf|jpe?g|png|gif|svg|webp|zip|mp4|mp3|docx?|xlsx?)$|/(wp-admin|wp-login|login|account|cart|winkelwagen|checkout|privacy|cookie)",
    re.I,
)


@dataclass
class Page:
    url: str
    title: str
    text: str
    links: list[str] = field(default_factory=list)


def _same_site(a: str, b: str) -> bool:
    ha = (urlparse(a).hostname or "").removeprefix("www.")
    hb = (urlparse(b).hostname or "").removeprefix("www.")
    return ha == hb


def pick_links(base: str, links: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    scored: list[tuple[int, int, str]] = []
    for i, href in enumerate(links):
        url = urldefrag(urljoin(base, href))[0].rstrip("/")
        if not url.startswith("http") or not _same_site(base, url) or SKIP.search(url):
            continue
        if url in seen or url == base.rstrip("/"):
            continue
        seen.add(url)
        path = urlparse(url).path.lower()
        if path.count("/") > 3:  # deep blog/product pages rarely help
            continue
        score = max((s for k, s in PRIORITY if k in path), default=0)
        scored.append((-score, i, url))
    scored.sort()
    return [u for _, _, u in scored[:limit]]


# ---------------------------------------------------------------- HTTPX fallback
class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):  # type: ignore[override]
        if tag in ("script", "style", "noscript", "svg", "template"):
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        elif tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div", "section"):
            self.parts.append("\n")

    def handle_endtag(self, tag):  # type: ignore[override]
        if tag in ("script", "style", "noscript", "svg", "template") and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):  # type: ignore[override]
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def html_to_page(url: str, html: str) -> Page:
    p = _TextParser()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.parts))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return Page(url=url, title=p.title.strip(), text=text, links=p.links)


async def _fetch_httpx(client: httpx.AsyncClient, url: str) -> Page | None:
    try:
        r = await client.get(url)
        if r.status_code >= 400 or "html" not in r.headers.get("content-type", ""):
            return None
        return html_to_page(str(r.url), r.text[:2_000_000])
    except httpx.HTTPError:
        return None


# ---------------------------------------------------------------- Crawl4AI
_crawler = None
_crawler_lock = asyncio.Lock()


async def _get_crawler():
    global _crawler
    async with _crawler_lock:
        if _crawler is None:
            from crawl4ai import AsyncWebCrawler, BrowserConfig  # heavy import, only when needed

            c = AsyncWebCrawler(config=BrowserConfig(headless=True, user_agent=UA, verbose=False))
            await c.start()
            _crawler = c
        return _crawler


async def close_crawler() -> None:
    global _crawler
    if _crawler is not None:
        try:
            await _crawler.close()
        finally:
            _crawler = None


async def _fetch_crawl4ai(url: str) -> Page | None:
    from crawl4ai import CacheMode, CrawlerRunConfig

    crawler = await _get_crawler()
    res = await crawler.arun(
        url=url,
        config=CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=20_000,
            excluded_tags=["nav", "footer", "script", "style", "form"],
            remove_overlay_elements=True,
            verbose=False,
        ),
    )
    if not getattr(res, "success", False):
        return None
    md = res.markdown
    text = getattr(md, "fit_markdown", None) or getattr(md, "raw_markdown", None) or str(md or "")
    links = [l.get("href", "") for l in (res.links or {}).get("internal", []) if isinstance(l, dict)]
    title = (res.metadata or {}).get("title") or ""
    return Page(url=getattr(res, "redirected_url", None) or url, title=title, text=text, links=links)


# ---------------------------------------------------------------- public API
OnPage = Callable[[Page], Awaitable[None]]


async def read_site(start_url: str, max_pages: int = 5, on_page: OnPage | None = None) -> list[Page]:
    """Homepage + the most informative internal pages. Never raises; returns what it could read."""
    use_c4a = True

    async def fetch(url: str, client: httpx.AsyncClient) -> Page | None:
        nonlocal use_c4a
        if use_c4a:
            try:
                page = await asyncio.wait_for(_fetch_crawl4ai(url), timeout=35)
                if page and len(page.text) > 200:
                    return page
            except Exception as e:  # noqa: BLE001 — browser missing, timeout, etc.
                log.warning("crawl4ai failed for %s: %s — falling back to httpx", url, e)
                use_c4a = False
        return await _fetch_httpx(client, url)

    pages: list[Page] = []
    async with httpx.AsyncClient(headers={"User-Agent": UA}, follow_redirects=True, timeout=15) as client:
        home = await fetch(start_url, client)
        if not home:
            return []
        pages.append(home)
        if on_page:
            await on_page(home)

        for url in pick_links(home.url, home.links, max_pages - 1):
            page = await fetch(url, client)
            if page and len(page.text) > 150:
                pages.append(page)
                if on_page:
                    await on_page(page)
    return pages


def pages_digest(pages: list[Page], per_page: int = 3500, total: int = 14000) -> str:
    out, used = [], 0
    for p in pages:
        chunk = f"## {p.title or p.url}\nURL: {p.url}\n{p.text[:per_page]}"
        if used + len(chunk) > total:
            break
        out.append(chunk)
        used += len(chunk)
    return "\n\n".join(out)
