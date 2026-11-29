"""Public business opportunities.

- TenderNed (NL): open publication web service (TNS), no key.
  GET https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties?search=..&publicatieDatumVanaf=YYYY-MM-DD&page=0&size=50
- TED (EU, incl. Germany): Search API v3, anonymous.
  POST https://api.ted.europa.eu/v3/notices/search  {"query": <expert query>, "fields": [...], "limit": n}
- Brave Search: web + news for private projects, new developments and requests for suppliers.

Everything returns the same `Opportunity` shape so the agent can rank them together.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx

from ..config import settings
from .web import UA

log = logging.getLogger(__name__)

TNS = "https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties"
TED = "https://api.ted.europa.eu/v3/notices/search"


@dataclass
class Opportunity:
    id: str
    source: str  # "TenderNed" | "TED" | "Web" | "Nieuws"
    title: str
    url: str
    buyer: str = ""
    place: str = ""
    published: str = ""
    deadline: str = ""  # ISO date
    kind: str = ""  # e.g. "Aankondiging opdracht", "Vooraankondiging", "Project", "Nieuws"
    value: str = ""
    summary: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def days_left(self) -> int | None:
        if not self.deadline:
            return None
        try:
            return (date.fromisoformat(self.deadline[:10]) - date.today()).days
        except ValueError:
            return None

    def compact(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("extra", None)
        d["summary"] = (d["summary"] or "")[:420]
        d["days_left"] = self.days_left()
        return d


# ------------------------------------------------------------------ TenderNed
def _tns_open(p: dict[str, Any], today: date) -> bool:
    kind = ((p.get("typePublicatie") or {}).get("omschrijving") or "").lower()
    status = ((p.get("publicatiestatus") or {}).get("code") or "PUB")
    if status != "PUB" or any(w in kind for w in ("gegund", "rectificatie", "intrekking", "resultaat")):
        return False
    closing = (p.get("sluitingsDatum") or "")[:10]
    if closing:
        try:
            return date.fromisoformat(closing) >= today
        except ValueError:
            return False
    # no deadline: only early-stage notices (prior information / market consultation) that are recent
    pub = (p.get("publicatieDatum") or "")[:10]
    recent = bool(pub) and date.fromisoformat(pub) >= today - timedelta(days=60)
    return recent and any(w in kind for w in ("voor", "markt", "consultatie", "aankondiging"))


async def tenderned(client: httpx.AsyncClient, keyword: str, days_back: int = 150) -> tuple[list[Opportunity], int]:
    since = (date.today() - timedelta(days=days_back)).isoformat()
    try:
        r = await client.get(TNS, params={"search": keyword, "publicatieDatumVanaf": since, "page": 0, "size": 60})
        r.raise_for_status()
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning("tenderned %r failed: %s", keyword, e)
        return [], 0
    today = date.today()
    out = []
    for p in data.get("content") or []:
        if not _tns_open(p, today):
            continue
        pid = str(p.get("publicatieId") or "")
        out.append(Opportunity(
            id=f"tn-{pid}",
            source="TenderNed",
            title=(p.get("aanbestedingNaam") or "").strip(),
            url=(p.get("link") or {}).get("href") or f"https://www.tenderned.nl/aankondigingen/overzicht/{pid}",
            buyer=p.get("opdrachtgeverNaam") or "",
            published=(p.get("publicatieDatum") or "")[:10],
            deadline=(p.get("sluitingsDatum") or "")[:10],
            kind=(p.get("typePublicatie") or {}).get("omschrijving") or "",
            summary=re.sub(r"\s+", " ", p.get("opdrachtBeschrijving") or "").strip(),
            extra={"type": (p.get("typeOpdracht") or {}).get("omschrijving"), "europees": p.get("europees"),
                   "procedure": (p.get("procedure") or {}).get("omschrijving")},
        ))
    return out, int(data.get("totalElements") or 0)


# ------------------------------------------------------------------ TED (EU)
TED_FIELDS = ["publication-number", "notice-title", "buyer-name", "place-of-performance",
              "deadline-receipt-tender-date-lot", "publication-date", "notice-type", "classification-cpv"]


def _pick(v: Any, langs: tuple[str, ...]) -> str:
    """TED returns multilingual objects ({'nld': '..', 'eng': ['..']}) or lists; pick a readable string."""
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return _pick(v[0], langs) if v else ""
    if isinstance(v, dict):
        for l in (*langs, "eng", "ENG"):
            if l in v:
                return _pick(v[l], langs)
        return _pick(next(iter(v.values()), ""), langs)
    return str(v or "")


def _ted_queries(country: str, keywords: list[str], cpvs: list[str]) -> list[str]:
    today = date.today().strftime("%Y%m%d")
    words = " OR ".join(f'"{k}"' if " " in k else k for k in keywords[:6])
    cpv = " ".join(c for c in cpvs[:5] if re.fullmatch(r"\d{8}", c))
    base = f"buyer-country={country} AND notice-type IN (cn-standard cn-social cn-desg pin-cfc-standard pin-cfc-social)"
    qs = []
    if cpv and words:
        qs.append(f"{base} AND (classification-cpv IN ({cpv}) OR FT~({words})) AND deadline-receipt-tender-date-lot>={today}")
    if cpv:
        qs.append(f"{base} AND classification-cpv IN ({cpv}) AND deadline-receipt-tender-date-lot>={today}")
    if words:
        qs.append(f"{base} AND FT~({words}) AND deadline-receipt-tender-date-lot>={today}")
    return qs


async def ted(client: httpx.AsyncClient, country: str, keywords: list[str], cpvs: list[str],
              lang: str = "nld") -> tuple[list[Opportunity], int, str]:
    """Tries a precise query first and simpler ones if the API rejects the syntax. Returns (items, total, query)."""
    langs = (lang, lang.upper())
    for q in _ted_queries(country, keywords, cpvs):
        try:
            r = await client.post(TED, json={"query": q, "fields": TED_FIELDS, "limit": 40, "page": 1,
                                             "scope": "ACTIVE", "paginationMode": "PAGE_NUMBER", "checkQuerySyntax": False})
            if r.status_code >= 400:
                log.warning("TED %s for %s: %s", r.status_code, q, r.text[:300])
                continue
            data = r.json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("TED failed: %s", e)
            continue
        out = []
        for n in data.get("notices") or []:
            num = _pick(n.get("publication-number"), langs)
            deadline = _pick(n.get("deadline-receipt-tender-date-lot"), langs)[:10]
            out.append(Opportunity(
                id=f"ted-{num}",
                source="TED",
                title=_pick(n.get("notice-title"), langs).strip(),
                url=f"https://ted.europa.eu/{'de' if country == 'DEU' else 'nl'}/notice/-/detail/{num}",
                buyer=_pick(n.get("buyer-name"), langs),
                place=_pick(n.get("place-of-performance"), langs),
                published=_pick(n.get("publication-date"), langs)[:10],
                deadline=deadline,
                kind=_pick(n.get("notice-type"), langs),
                extra={"cpv": n.get("classification-cpv")},
            ))
        return out, int(data.get("totalNoticeCount") or data.get("total") or len(out)), q
    return [], 0, ""


# ------------------------------------------------------------------ Brave (private projects, requests, news)
SKIP_DOMAINS = re.compile(
    r"(indeed|linkedin|glassdoor|nationalevacaturebank|werkzoeken|monsterboard|stepstone|jobs?\.|vacature|"
    r"facebook|instagram|youtube|tiktok|pinterest|wikipedia|marktplaats|bol\.com|amazon|kvk\.nl|"
    r"tenderned\.nl|ted\.europa\.eu)",  # tenders come from the APIs directly
    re.I,
)


async def brave(client: httpx.AsyncClient, query: str, lang: str, news: bool = False) -> list[Opportunity]:
    if not settings.brave_api_key:
        return []
    endpoint = "news/search" if news else "web/search"
    params = {"q": query, "count": 10, "freshness": "pm" if news else "py",
              "country": "de" if lang == "de" else "nl", "search_lang": lang}
    try:
        r = await client.get(f"https://api.search.brave.com/res/v1/{endpoint}", params=params,
                             headers={"X-Subscription-Token": settings.brave_api_key, "Accept": "application/json"})
        r.raise_for_status()
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning("brave %r failed: %s", query, e)
        return []
    items = data.get("results") if news else (data.get("web") or {}).get("results")
    out = []
    for it in items or []:
        url = it.get("url") or ""
        host = (urlparse(url).hostname or "").removeprefix("www.")
        if not url or SKIP_DOMAINS.search(host + urlparse(url).path):
            continue
        out.append(Opportunity(
            id=f"{'nw' if news else 'web'}-{abs(hash(url)) % 10**9}",
            source="Nieuws" if news else "Web",
            title=re.sub("<[^>]+>", "", it.get("title") or "").strip(),
            url=url,
            buyer=host,
            published=(it.get("page_age") or it.get("age") or "")[:10],
            kind="Nieuws" if news else "Webpagina",
            summary=re.sub("<[^>]+>", "", it.get("description") or "").strip(),
        ))
    return out


async def gather_opportunities(
    *, lang: str, keywords: list[str], cpvs: list[str], web_queries: list[str], news_queries: list[str], on_log=None
) -> tuple[list[Opportunity], dict[str, Any]]:
    """Runs all sources concurrently. `on_log(str)` receives progress lines for the live log."""
    stats: dict[str, Any] = {"tenderned_total": 0, "ted_total": 0, "web": 0}
    found: dict[str, Opportunity] = {}

    async def say(msg: str) -> None:
        if on_log:
            await on_log(msg)

    async with httpx.AsyncClient(headers={"User-Agent": UA, "Accept": "application/json"}, timeout=20) as client:
        async def tn(k: str):
            items, total = await tenderned(client, k)
            stats["tenderned_total"] += total
            await say(f"TenderNed “{k}”: {total} publicaties, {len(items)} nog open")
            return items

        async def eu():
            country = "DEU" if lang == "de" else "NLD"
            items, total, q = await ted(client, country, keywords, cpvs, "deu" if lang == "de" else "nld")
            stats["ted_total"] = total
            stats["ted_query"] = q
            await say(f"TED (EU-aanbestedingen, {country}): {len(items)} lopende aankondigingen" if q else
                      "TED (EU-aanbestedingen): niet bereikbaar, ik ga verder met de andere bronnen")
            return items

        async def web(q: str, news: bool):
            items = await brave(client, q, lang, news)
            await say(f"{'Nieuws' if news else 'Web'} “{q}”: {len(items)} resultaten")
            return items

        tasks = []
        if lang != "de":  # TenderNed is Dutch only
            tasks += [tn(k) for k in keywords[:5]]
        tasks.append(eu())
        tasks += [web(q, False) for q in web_queries[:4]]
        tasks += [web(q, True) for q in news_queries[:3]]
        for batch in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(batch, Exception):
                log.warning("source failed: %s", batch)
                continue
            for o in batch:
                key = o.url.rstrip("/").lower()
                if o.title and key not in found:
                    found[key] = o
    stats["web"] = sum(1 for o in found.values() if o.source in ("Web", "Nieuws"))
    return list(found.values()), stats


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")
