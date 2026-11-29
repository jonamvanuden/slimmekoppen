"""Website reading: Crawl4AI (headless browser, clean markdown) with an HTTPX fallback."""

from __future__ import annotations

import asyncio
from collections import Counter
import logging
import re
import time
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Awaitable, Callable
from urllib.parse import urljoin, urldefrag, urlparse

import httpx

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (compatible; SlimmeKoppenDemo/1.0; +https://slimmekoppenzonderkoppijn.nl/bot)"

# Pages that tell us most about a small business, best first (Dutch, German, English).
PRIORITY = [
    ("prijs", 9), ("prijz", 9), ("tarie", 9), ("pricing", 9), ("preis", 9), ("price", 9), ("kosten", 8),
    ("menu", 9), ("speisekarte", 9), ("menukaart", 9), ("kaart", 7), ("karte", 7), ("gerecht", 7), ("gericht", 7),
    ("dienst", 8), ("service", 8), ("aanbod", 8), ("leistung", 8), ("angebot", 8), ("product", 7), ("produkt", 7),
    ("assortiment", 7), ("sortiment", 7), ("oplossing", 6), ("loesung", 6), ("lösung", 6),
    ("over", 7), ("about", 7), ("wie-zijn", 7), ("ueber", 7), ("uber-uns", 7), ("über", 7), ("werkwijze", 6), ("team", 4),
    ("contact", 5), ("kontakt", 5), ("faq", 5), ("veelgestelde", 5), ("openingstijden", 5), ("oeffnungszeiten", 5),
    ("öffnungszeiten", 5), ("voorwaarden", 3), ("offerte", 6), ("bestellen", 6), ("order", 5), ("reserv", 5),
]
# Pagination and archives fill the page budget with near-duplicates ("/reviews/0", "/reviews/1", "/blog/page/7").
LOW = re.compile(r"/(page/)?\d+$|[?&]page=|/(reviews?|bewertung\w*|recensie\w*|blog|news|nieuws|aktuelles|tag|category|categorie)(/|$)", re.I)
# A PDF is worth reading when it is a menu or price list (restaurants often only have the menu as PDF).
PDF_WORTH = re.compile(r"(menu|speisekarte|karte|kaart|preis|prijs|price|tarie|angebot|aanbod|leistung)", re.I)
SKIP = re.compile(
    r"\.(pdf|jpe?g|png|gif|svg|webp|zip|mp4|mp3|docx?|xlsx?)$|/(wp-admin|wp-login|login|account|cart|winkelwagen|checkout|privacy|cookie|datenschutz|impressum)",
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
        if LOW.search(url):
            score -= 6
        scored.append((-score, i, url))
    scored.sort()
    out: list[str] = []
    per_section: Counter = Counter()
    for neg, _, url in scored:
        section = (urlparse(url).path.strip("/").split("/") or [""])[0]
        if -neg < 0 and per_section[section] >= 2:  # at most two pages of the same archive
            continue
        per_section[section] += 1
        out.append(url)
        if len(out) >= limit:
            break
    return out


def pick_pdfs(base: str, links: list[str], limit: int = 2) -> list[str]:
    """Menu / price-list PDFs on the same site."""
    out: list[str] = []
    for href in links:
        url = urldefrag(urljoin(base, href))[0]
        if url.lower().endswith(".pdf") and _same_site(base, url) and PDF_WORTH.search(url) and url not in out:
            out.append(url)
    return out[:limit]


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


async def _fetch_httpx(client: httpx.AsyncClient, url: str, why: list[str] | None = None) -> Page | None:
    try:
        try:
            r = await client.get(url)
        except httpx.ConnectError as e:
            if "CERTIFICATE_VERIFY_FAILED" not in str(e):
                raise
            # many small business sites serve an incomplete certificate chain: browsers cope, Python doesn't.
            # We only read public text here, so retry once without verification.
            log.info("incomplete TLS chain for %s, retrying unverified", url)
            async with httpx.AsyncClient(headers=client.headers, follow_redirects=True, timeout=client.timeout, verify=False) as c2:
                r = await c2.get(url)
        if r.status_code >= 400:
            if why is not None:
                why.append(f"HTTP {r.status_code}")
            return None
        if "html" not in r.headers.get("content-type", ""):
            if why is not None:
                why.append(r.headers.get("content-type", "geen html"))
            return None
        return html_to_page(str(r.url), r.text[:800_000])
    except httpx.HTTPError as e:
        if why is not None:
            why.append(type(e).__name__)
        log.info("fetch %s failed: %r", url, e)
        return None


async def _fetch_pdf(client: httpx.AsyncClient, url: str) -> Page | None:
    try:
        r = await client.get(url)
        if r.status_code >= 400 or len(r.content) > 8 * 1024 * 1024:
            return None
        from .documents import document_to_text  # Docling: heavy, only when a menu/price PDF exists

        text = await asyncio.wait_for(document_to_text("menu.pdf", r.content), timeout=40)
        name = urlparse(url).path.rsplit("/", 1)[-1]
        return Page(url=url, title=f"PDF: {name}", text=text, links=[]) if len(text) > 150 else None
    except Exception as e:  # noqa: BLE001
        log.info("pdf %s not read: %r", url, e)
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
            page_timeout=15_000,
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


OnStatus = Callable[[str], Awaitable[None]]

# A page with less readable text than this over plain HTTP is probably rendered by JavaScript.
THIN = 400


async def read_site(
    start_url: str,
    max_pages: int = 5,
    on_page: OnPage | None = None,
    on_status: OnStatus | None = None,
    budget_s: float = 30,
    info: dict[str, Any] | None = None,
    read_pdfs: bool = False,
) -> list[Page]:
    """Homepage + the most informative internal pages (up to `max_pages`), fast.

    Plain HTTP first (≈1 s per page, 8 at a time), following links two levels deep when the homepage alone
    doesn't link to enough pages. The headless browser (Crawl4AI) is only used when the homepage turns out
    to be a JavaScript app (then at most 3 pages at a time). Never raises; returns what it could read within
    `budget_s` seconds. `info` (optional) receives diagnostics: {"blocked": "HTTP 403" | None, "browser": bool}.
    """
    t0 = time.monotonic()
    left = lambda: max(3.0, budget_s - (time.monotonic() - t0))  # noqa: E731
    info = info if info is not None else {}

    async def browser(url: str, timeout: float) -> Page | None:
        try:
            page = await asyncio.wait_for(_fetch_crawl4ai(url), timeout=timeout)
            return page if page and len(page.text) > 150 else None
        except Exception as e:  # noqa: BLE001 — browser missing, timeout, etc.
            log.warning("crawl4ai failed for %s: %s", url, e)
            return None

    pages: list[Page] = []
    async with httpx.AsyncClient(
        headers={"User-Agent": UA, "Accept-Language": "nl,en;q=0.8"},
        follow_redirects=True,
        timeout=httpx.Timeout(8.0, connect=5.0),
    ) as client:
        why: list[str] = []
        home = await _fetch_httpx(client, start_url, why)
        js_site = home is None or len(home.text) < THIN
        info["blocked"] = why[0] if why else None
        info["browser"] = js_site
        if js_site:
            log.info("read_site %s: plain HTTP gave %s", start_url, why or f"{len(home.text) if home else 0} chars")
            if on_status:
                await on_status(
                    f"Website antwoordt niet gewoon ({why[0]}) — openen in een echte browser…" if why
                    else "Website wordt met JavaScript opgebouwd — openen in een echte browser…"
                )
            rendered = await browser(start_url, min(25.0, left()))
            if rendered:
                home = rendered
        if not home:
            return []
        pages.append(home)
        if on_page:
            await on_page(home)

        gate = asyncio.Semaphore(3 if js_site else 8)  # be polite to small business servers

        async def one(url: str) -> Page | None:
            async with gate:
                page = await _fetch_httpx(client, url)
                if js_site and (page is None or len(page.text) < THIN):
                    page = await browser(url, min(15.0, left()))
            if page and len(page.text) > 150 and on_page:
                await on_page(page)
            return page

        seen = {home.url.rstrip("/"), start_url.rstrip("/")}
        frontier = home.links
        all_links: list[str] = list(home.links)
        for _level in range(2):  # homepage links first, then links found on those pages
            room = max_pages - len(pages)
            links = [u for u in pick_links(home.url, frontier, room + len(seen)) if u not in seen][:room]
            if not links or time.monotonic() - t0 > budget_s - 2:
                break
            seen.update(links)
            tasks = [asyncio.create_task(one(u)) for u in links]
            done, pending = await asyncio.wait(tasks, timeout=left())
            for t in pending:  # out of time: go on with what we have
                t.cancel()
            frontier = []
            for t in tasks:  # keep priority order
                if t in done and not t.cancelled() and t.exception() is None:
                    page = t.result()
                    if page and len(page.text) > 150:
                        pages.append(page)
                        frontier.extend(urljoin(page.url, h) for h in page.links)  # relative to the page they're on
            all_links.extend(frontier)
            if pending:
                break

        pdfs = [u for u in pick_pdfs(home.url, all_links) if u not in seen] if read_pdfs else []
        if pdfs and time.monotonic() - t0 < budget_s + 30:
            if on_status:
                await on_status(f"{len(pdfs)} pdf('s) gevonden (menukaart/prijslijst) — lezen…")
            for page in await asyncio.gather(*(_fetch_pdf(client, u) for u in pdfs)):
                if page:
                    pages.append(page)
                    if on_page:
                        await on_page(page)
    log.info("read_site %s: %d pages in %.1fs (browser=%s)", start_url, len(pages), time.monotonic() - t0, js_site)
    return pages


def pages_digest(pages: list[Page], per_page: int = 3500, total: int = 14000) -> str:
    """Text of the pages for a prompt. With many pages every page gets a fair share instead of the first few taking it all."""
    out, used = [], 0
    per_page = max(600, min(per_page, total // max(1, len(pages)) - 60))
    for p in pages:
        chunk = f"## {p.title or p.url}\nURL: {p.url}\n{p.text[:per_page]}"
        if used + len(chunk) > total:
            break
        out.append(chunk)
        used += len(chunk)
    return "\n\n".join(out)
