"""Demo jobs that run after step 1 (company analysis). Each job reports live and returns a deliverable.

A job gets a `Ctx` and returns {"result": {...}, "summary": str, "roi": (manual_minutes, times_per_month)}.
Rules that keep results honest: the LLM only picks from sources we actually found (ids are checked in code),
links come from search results, prices are never invented.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Awaitable, Callable
from urllib.parse import urlparse

from . import kb as KBM
from .config import settings
from .catalog import BY_ID, llm_catalog
from .events import RunChannel
from .live import Heartbeat, Live
from .llm import LLM, LLMError, source
from .tools.search import Hit, find_competitors, is_directory, web_search
from .tools.web import Page, pages_digest, read_site

log = logging.getLogger("slimmekoppen.jobs")


@dataclass
class Ctx:
    ch: RunChannel
    llm: LLM
    state: dict[str, Any]
    pages: list[Page]
    run_id: str

    @property
    def lang(self) -> str:
        return self.state.get("lang") or "nl"

    def L(self, nl: str, de: str) -> str:
        return de if self.lang == "de" else nl

    @property
    def profile(self) -> dict[str, Any]:
        return self.state.get("profile") or {}

    @property
    def company(self) -> str:
        p = self.profile
        return p.get("bedrijfsnaam") or (urlparse(self.state["website"]).hostname or "").removeprefix("www.")

    def profile_json(self, limit: int = 3500) -> str:
        p = {k: v for k, v in self.profile.items() if k not in ("zoektermen_concurrenten",)}
        return json.dumps(p, ensure_ascii=False)[:limit]

    def live(self, watch: dict[str, tuple[str, str]]) -> dict[str, Any]:
        """kwargs for llm.json: stream the answer and log each finished value of the watched keys."""
        lv = Live(lambda m: self.ch.emit("log", m), {k: self.L(*v) for k, v in watch.items()})
        return {"on_text": lv.on_text}

    async def step(self, key: str, nl: str, de: str) -> None:
        await self.ch.step(key, self.L(nl, de))

    async def done(self, nl: str, de: str) -> None:
        await self.ch.step_done(self.L(nl, de))

    async def log(self, nl: str, de: str | None = None) -> None:
        await self.ch.emit("log", self.L(nl, de if de is not None else nl))

    async def fact(self, nl: str, de: str | None = None) -> None:
        await self.ch.emit("fact", self.L(nl, de if de is not None else nl))


Job = Callable[[Ctx], Awaitable[dict[str, Any]]]


# ------------------------------------------------------------------ helpers
def _domain(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


def _strs(v: Any, n: int = 10) -> list[str]:
    return [str(x).strip() for x in (v or []) if isinstance(x, (str, int, float)) and str(x).strip()][:n]


def _cell(v: Any) -> str:
    if v is None or str(v).strip().lower() in ("", "null", "none", "n/a", "onbekend", "unbekannt"):
        return "—"
    return str(v).replace("|", "/").replace("\n", " ")


def _num(v: Any) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = re.sub(r"[^\d,.\-]", "", v)
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None
    return None


async def search_many(ctx: Ctx, queries: list[str], *, news: bool = False, freshness: str | None = None,
                      per: int = 8, label: str = "Web") -> list[dict[str, Any]]:
    """Run searches concurrently, log each, return de-duplicated hits with ids h1..hn."""
    qs = [q for q in queries if q][:6]

    async def one(q: str) -> list[Hit]:
        hits = await web_search(q, ctx.lang, news=news, freshness=freshness, count=per)
        await ctx.log(f"{label} “{q}”: {len(hits)} resultaten", f"{label} „{q}“: {len(hits)} Ergebnisse")
        return hits

    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for hits in await asyncio.gather(*(one(q) for q in qs)):
        for h in hits:
            key = h.url.rstrip("/").lower()
            if not h.url or key in seen:
                continue
            seen.add(key)
            out.append({"id": f"h{len(out) + 1}", "title": h.title, "url": h.url, "snippet": h.snippet[:300], "age": h.age})
    return out


async def read_pages(urls: list[str], budget: float = 12, per_page: int = 1800) -> dict[str, str]:
    async def one(u: str) -> tuple[str, str]:
        try:
            pages = await asyncio.wait_for(read_site(u, max_pages=1, budget_s=budget), timeout=budget + 3)
        except Exception:  # noqa: BLE001
            return u, ""
        return u, pages[0].text[:per_page] if pages else ""

    return dict(await asyncio.gather(*(one(u) for u in urls)))


def keep_known(items: list[dict[str, Any]], known: set[str], key: str = "id") -> list[dict[str, Any]]:
    return [i for i in items if isinstance(i, dict) and i.get(key) in known]


def link(title: str, url: str) -> str:
    return f"[{_cell(title)[:110]}]({url})" if url else _cell(title)


def _filled(v: Any) -> bool:
    return bool(v) if isinstance(v, (list, dict, str)) else v is not None


def _unwrap(data: dict[str, Any], need: tuple[str, ...]) -> dict[str, Any]:
    """Models sometimes wrap the answer ({"offerte": {...}}) or capitalise keys. Find the object that holds our keys."""
    low = {str(k).lower(): v for k, v in data.items()}
    if any(k in low for k in need):
        return low
    for v in data.values():
        if isinstance(v, dict):
            inner = _unwrap(v, need)
            if any(k in inner for k in need):
                return {**low, **inner}
    return low


async def ask(ctx: Ctx, prompt: str, need: tuple[str, ...], watch: dict[str, tuple[str, str]] | None = None,
              **kw: Any) -> dict[str, Any]:
    """LLM JSON that must contain `need` (non-empty). Unwraps wrappers and asks once more when keys are missing.
    `watch`: keys whose values are logged live while the answer streams in (keeps the console moving)."""
    data: dict[str, Any] = {}
    for attempt in range(2):
        if attempt:
            await ctx.log("Antwoord was onvolledig — ik vraag het nog een keer…", "Antwort war unvollständig – ich frage noch einmal…")
        if watch:
            kw.update(ctx.live(watch))
        extra = "" if attempt == 0 else (
            "\n\nLET OP: je vorige antwoord miste " + ", ".join(f'"{k}"' for k in need)
            + ". Geef exact het gevraagde JSON-object op het hoogste niveau, met die sleutels gevuld, zonder commentaar.")
        data = _unwrap(await ctx.llm.json(prompt + extra, **kw), need)
        missing = [k for k in need if not _filled(data.get(k))]
        if not missing:
            return data
        log.warning("LLM answer missing %s (got keys %s), attempt %d", missing, list(data)[:12], attempt + 1)
    return data


# ------------------------------------------------------------------ 0. profile + recommendations (step 1)
RECOMMEND = """Hieronder het profiel van {bedrijf}. Kies welke demo's het meest indruk maken en echt waarde hebben
voor DIT bedrijf. Beoordeel alle demo's uit de catalogus.

Profiel:
{profiel}

Catalogus:
{catalogus}

Geef JSON (kort houden):
{{
  "samenvatting": str,                 // 2 zinnen: wat doet dit bedrijf, voor wie, en waar zit de grootste winst met een digitale medewerker
  "scores": {{"<demo-id>": number}},    // ALLE demo-id's, 0-100 relevantie voor dit bedrijf; minstens 3 boven 80
  "top": [{{"id": str, "titel": str, "pitch": str}}]   // alleen de 6 hoogst scorende
}}
- titel: korte, persoonlijke titel (max 7 woorden), bv. "Vind schoolbesturen die nu glazenwassers zoeken".
- pitch: 1 zin (max 22 woorden), specifiek voor dit bedrijf (noem hun diensten, regio of klanten). Geen beloftes over resultaten."""


def _profile_public(p: dict[str, Any]) -> dict[str, Any]:
    keep = ("bedrijfsnaam", "sector", "plaats", "omschrijving", "diensten", "doelgroep", "usps", "toon", "aanspreekvorm",
            "contact", "openingstijden", "prijzen")
    return {k: p.get(k) for k in keep}


# ------------------------------------------------------------------ website scan (when the site is too thin for demos)
SITE_REVIEW = """Je bent een nuchtere webadviseur voor mkb-bedrijven. Hieronder staat wat we op de website van {bedrijf}
({website}) konden lezen, plus een automatische controle van wat er wel en niet op staat. Er staat te weinig op de
site om een digitale medewerker zinnig werk te laten doen (informatiescore {score}/100).

Gelezen tekst:
{bronnen}

Controle (true = aanwezig):
{checks}

Schrijf een eerlijke websitescan. Gebruik alleen feiten uit de gelezen tekst; verzin niets over het bedrijf.
Geef JSON:
{{
  "samenvatting": str,          // 2-3 zinnen: wat de website nu over het bedrijf vertelt (of dat er bijna niets te lezen is)
  "sterk": [str],               // 0-3 dingen die al goed zijn — alleen als ze er echt staan
  "verbeterpunten": [{{"punt": str, "waarom": str, "voorbeeld": str}}]   // 3-6, belangrijkste eerst; voorbeeld = concrete tekst of sectie om toe te voegen
}}"""

IMPROVE: dict[str, tuple[tuple[str, str], tuple[str, str]]] = {
    "readable": (("Laat je website ook zonder browser lezen", "Je site blokkeert automatische lezers of toont pas tekst na JavaScript. Zoekmachines en AI-assistenten zien dan minder van je bedrijf."),
                 ("Website auch ohne Browser lesbar machen", "Ihre Seite blockiert automatische Leser oder zeigt Text erst nach JavaScript. Suchmaschinen und KI-Assistenten sehen dann weniger von Ihrem Unternehmen.")),
    "content": (("Schrijf meer over wat je doet", "Er staat weinig tekst op de site. Bezoekers (en een digitale medewerker) kunnen niet zien wat je precies doet."),
                ("Mehr darüber schreiben, was Sie tun", "Auf der Seite steht wenig Text. Besucher (und ein digitaler Mitarbeiter) sehen nicht, was Sie genau machen.")),
    "services": (("Zet je diensten of producten op een rij", "Een aparte pagina of sectie per dienst maakt duidelijk waarvoor klanten bij je terechtkunnen."),
                 ("Leistungen oder Produkte auflisten", "Eine eigene Seite oder ein Abschnitt pro Leistung zeigt klar, wofür Kunden zu Ihnen kommen.")),
    "description": (("Vertel in twee zinnen wat je doet en voor wie", "Bovenaan de homepage hoort direct te staan wat je bedrijf doet, voor welke klanten en waar."),
                    ("In zwei Sätzen sagen, was Sie tun und für wen", "Ganz oben auf der Startseite sollte stehen, was Ihr Unternehmen macht, für welche Kunden und wo.")),
    "contact": (("Maak contact opnemen makkelijk", "Telefoonnummer, e-mailadres en adres horen op elke pagina, bijvoorbeeld in de footer."),
                ("Kontakt leicht machen", "Telefonnummer, E-Mail und Adresse gehören auf jede Seite, zum Beispiel in den Footer.")),
    "location": (("Noem je vestigingsplaats en werkgebied", "Lokale klanten zoeken op plaatsnaam; zonder werkgebied weten ze niet of je bij hen komt."),
                 ("Standort und Einsatzgebiet nennen", "Lokale Kunden suchen nach Ortsnamen; ohne Einsatzgebiet wissen sie nicht, ob Sie zu ihnen kommen.")),
    "prices": (("Geef een indicatie van prijzen", "Een vanaf-prijs of prijsvoorbeeld filtert aanvragen en wekt vertrouwen."),
               ("Preisindikation angeben", "Ein Ab-Preis oder Preisbeispiel filtert Anfragen und schafft Vertrauen.")),
    "proof": (("Laat zien wat klanten van je vinden", "Reviews, referenties of projectfoto's met een korte beschrijving overtuigen nieuwe klanten."),
              ("Zeigen, was Kunden von Ihnen halten", "Bewertungen, Referenzen oder Projektfotos mit kurzer Beschreibung überzeugen neue Kunden.")),
    "about": (("Voeg een 'over ons'-pagina toe", "Wie zit er achter het bedrijf, sinds wanneer en waarom? Dat maakt je herkenbaar en betrouwbaar."),
              ("Eine 'Über uns'-Seite ergänzen", "Wer steckt hinter dem Unternehmen, seit wann und warum? Das macht Sie greifbar und vertrauenswürdig.")),
    "cta": (("Maak de volgende stap duidelijk", "Een knop als 'Vraag een offerte aan' of 'Plan een afspraak' op elke pagina levert meer aanvragen op."),
            ("Den nächsten Schritt klar machen", "Ein Button wie 'Angebot anfordern' oder 'Termin vereinbaren' auf jeder Seite bringt mehr Anfragen.")),
}


async def website_review(ctx: Ctx) -> dict[str, Any]:
    """The site is too thin: a scan of what it says and what's missing (no demos)."""
    q = ctx.state.get("quality") or {}
    i = 1 if ctx.lang == "de" else 0
    missing = [c["key"] for c in q.get("checks", []) if not c["ok"]]
    blob = pages_digest(ctx.pages, 1500, 9000) if ctx.pages else ""
    if not blob:
        blob = ctx.L(f"(niets leesbaar{': ' + q['blocked'] if q.get('blocked') else ''})",
                     f"(nichts lesbar{': ' + q['blocked'] if q.get('blocked') else ''})")
    checks = "\n".join(f"- {c['label']}: {str(c['ok']).lower()}" for c in q.get("checks", []))
    try:
        r = await ask(ctx, SITE_REVIEW.format(bedrijf=ctx.company, website=ctx.state["website"], score=q.get("score", 0),
                                              bronnen=source("website", blob, 9500), checks=checks),
                      need=("samenvatting", "verbeterpunten"), watch={"punt": ("Verbeterpunt: {v}", "Verbesserung: {v}")},
                      max_tokens=1200)
    except LLMError:
        r = {}
    improvements = [{"point": str(x.get("punt") or ""), "why": str(x.get("waarom") or ""), "example": str(x.get("voorbeeld") or "")}
                    for x in (r.get("verbeterpunten") or []) if isinstance(x, dict) and x.get("punt")][:6]
    if not improvements:  # LLM unavailable: the checks themselves say what to fix
        improvements = [{"point": IMPROVE[k][i][0], "why": IMPROVE[k][i][1], "example": ""} for k in missing if k in IMPROVE][:6]
    summary = str(r.get("samenvatting") or "") or ctx.L(
        f"Op {ctx.state['website']} staat te weinig informatie om een goed beeld van het bedrijf te krijgen.",
        f"Auf {ctx.state['website']} steht zu wenig, um ein gutes Bild vom Unternehmen zu bekommen.")
    return {"summary": summary, "good": _strs(r.get("sterk"), 3), "improvements": improvements}


def review_markdown(ctx: Ctx, review: dict[str, Any]) -> str:
    L, q = ctx.L, ctx.state.get("quality") or {}
    out = [f"## {L('Websitescan', 'Website-Check')}: {ctx.company}", "",
           f"**{L('Informatiescore', 'Informations-Score')}: {q.get('score', 0)}/100** — "
           + L("te weinig informatie voor een digitale medewerker.", "zu wenig Informationen für einen digitalen Mitarbeiter."), "",
           review["summary"], ""]
    out += [f"- {'✓' if c['ok'] else '✗'} {c['label']}" for c in q.get("checks", [])]
    if review["good"]:
        out += ["", f"### {L('Wat al goed is', 'Was schon gut ist')}", *[f"- {x}" for x in review["good"]]]
    out += ["", f"### {L('Wat ontbreekt', 'Was fehlt')}"]
    for n, x in enumerate(review["improvements"], 1):
        out += [f"{n}. **{x['point']}** — {x['why']}" + (f" *{L('Bijvoorbeeld', 'Zum Beispiel')}: {x['example']}*" if x["example"] else "")]
    return "\n".join(out)


async def site_review_job(ctx: Ctx) -> dict[str, Any]:
    """A demo was asked for a site that is too thin: scan instead of a made-up result."""
    await ctx.step("site_review", "Website beoordelen", "Website prüfen")
    await ctx.log("Te weinig informatie op de website voor deze demo — ik maak een websitescan in plaats van te gokken.",
                  "Zu wenig Informationen auf der Website für diese Demo – ich erstelle einen Website-Check statt zu raten.")
    review = await website_review(ctx)
    await ctx.done(f"{len(review['improvements'])} verbeterpunten", f"{len(review['improvements'])} Verbesserungspunkte")
    return {"result": {"kind": "site_review", "title": ctx.L(f"Websitescan: {ctx.company}", f"Website-Check: {ctx.company}"),
                       "markdown": review_markdown(ctx, review), "data": {"quality": ctx.state.get("quality"), "review": review}},
            "summary": review["summary"], "roi": None, "no_roi": True}


async def profile_job(ctx: Ctx) -> dict[str, Any]:
    q = ctx.state.get("quality") or {"ok": True}
    if not q.get("ok", True):
        await ctx.step("recommend", "Website beoordelen", "Website prüfen")
        await ctx.ch.emit("warn", ctx.L(
            f"Informatiescore {q.get('score')}/100 (minimaal {q.get('min_score')}): te weinig om een digitale medewerker zinnig werk te laten doen. Geen demo's — wel een websitescan.",
            f"Informations-Score {q.get('score')}/100 (mindestens {q.get('min_score')}): zu wenig für sinnvolle Arbeit eines digitalen Mitarbeiters. Keine Demos – dafür ein Website-Check."))
        review = await website_review(ctx)
        await ctx.done(f"{len(review['improvements'])} verbeterpunten", f"{len(review['improvements'])} Verbesserungspunkte")
        return {"result": {"kind": "profile", "title": ctx.company, "markdown": review_markdown(ctx, review),
                           "data": {"profile": _profile_public(ctx.profile), "summary": review["summary"],
                                    "pages": [{"url": pg.url, "title": pg.title} for pg in ctx.pages], "recommendations": [],
                                    "quality": q, "review": review}},
                "summary": review["summary"], "roi": None}
    await ctx.step("recommend", "Passende demo's kiezen", "Passende Demos auswählen")
    await ctx.log("Bekijken welke digitale medewerkers voor dit bedrijf het meeste opleveren…",
                  "Prüfen, welche digitalen Mitarbeiter diesem Unternehmen am meisten bringen…")
    try:
        data = await ctx.llm.json(RECOMMEND.format(bedrijf=ctx.company, profiel=ctx.profile_json(), catalogus=llm_catalog()),
                                  max_tokens=1100, fast=True, **ctx.live({'titel': ('Idee: {v}', 'Idee: {v}')}))
    except LLMError:
        data = {}
    recs: dict[str, dict[str, Any]] = {}
    scores = data.get("scores") if isinstance(data.get("scores"), dict) else {}
    for i, v in scores.items():
        if i in BY_ID:
            recs[i] = {"id": i, "score": int(_num(v) or 50), "title": "", "pitch": ""}
    for r in (data.get("top") or []) + (data.get("aanbevelingen") or []):  # "aanbevelingen": older answer format
        if isinstance(r, dict) and r.get("id") in BY_ID:
            rec = recs.setdefault(r["id"], {"id": r["id"], "score": int(_num(r.get("score")) or 75), "title": "", "pitch": ""})
            rec["title"] = rec["title"] or str(r.get("titel") or "")[:90]
            rec["pitch"] = rec["pitch"] or str(r.get("pitch") or "")[:260]
    for i, d in enumerate(BY_ID):  # anything the model skipped still shows, lower down
        recs.setdefault(d, {"id": d, "score": 40 - i, "title": "", "pitch": ""})
    if ctx.lang == "de":  # the model sometimes keeps the Dutch word in German titles
        for r in recs.values():
            for k in ("title", "pitch"):
                r[k] = re.sub(r"(?i)\bmedewerker(s)?\b", lambda m: "Mitarbeiter", r[k])
    ordered = sorted(recs.values(), key=lambda r: -r["score"])
    for r in ordered[:3]:
        await ctx.fact(f"Topmatch: {r['title'] or BY_ID[r['id']]['title'][0]}",
                       f"Top-Treffer: {r['title'] or BY_ID[r['id']]['title'][1]}")
    await ctx.done(f"{sum(1 for r in ordered if r['score'] >= 70)} demo's passen goed",
                   f"{sum(1 for r in ordered if r['score'] >= 70)} Demos passen gut")
    p = ctx.profile
    profile = _profile_public(p)
    return {
        "result": {
            "kind": "profile", "title": ctx.company,
            "markdown": f"## {ctx.company}\n\n{data.get('samenvatting') or p.get('omschrijving') or ''}",
            "data": {"profile": profile, "summary": data.get("samenvatting") or p.get("omschrijving") or "",
                     "pages": [{"url": pg.url, "title": pg.title} for pg in ctx.pages], "recommendations": ordered,
                     "quality": ctx.state.get("quality")},
        },
        "summary": data.get("samenvatting") or "",
        "roi": None,
    }


# ------------------------------------------------------------------ 1. hidden revenue
HR_PLAN = """{bedrijf} wil omzet vinden die concurrenten laten liggen. Profiel:
{profiel}

Maak zoekopdrachten (in de taal van de markt, {taal}) die ECHTE mensen of organisaties vinden die nu iets nodig hebben:
- mensen die om een aanbeveling vragen ("wie kan een goede … aanraden in <plaats>", fora, Reddit, buurtgroepen)
- openbare klachten over aanbieders in deze markt (gemiste afspraken, lange wachttijden, slechte service)
- onvervulde vraag ("geen … te vinden", "wachtlijst", "niemand die … doet")

Geef JSON: {{"markt": str, "regio": str, "zoekopdrachten": [str], "nieuws": [str]}}
- zoekopdrachten: 5 stuks, concreet, met regio waar zinvol. nieuws: 1-2 zoekopdrachten naar actuele vraag/trends."""

HR_DISTILL = """Je bent salesstrateeg voor {bedrijf} ({markt}, regio {regio}).
Hieronder zoekresultaten en paginafragmenten. Haal er CONCRETE commerciële kansen uit: een klacht over een concurrent,
iemand die om een aanbeveling vraagt, een groep met onvervulde vraag, een trend die nu klanten oplevert.

{bronnen}

Regels: alleen kansen die echt in een bron staan (gebruik de id). Geen algemene marktpraat.
Geef JSON:
{{
  "samenvatting": str,                        // 2 zinnen
  "kansen": [{{"id": str, "type": "klacht" | "aanbeveling" | "onvervulde vraag" | "trend",
              "wat": str,                     // wat er staat, in eigen woorden (1-2 zinnen)
              "potentie": "hoog" | "middel" | "laag",
              "actie": str}}]                 // concrete actie voor deze week (reageren, aanbod, campagne…)
}}
Max 8 kansen, beste eerst. Liever 3 echte dan 8 vage."""


async def hidden_revenue(ctx: Ctx) -> dict[str, Any]:
    await ctx.step("market", "Markt afbakenen", "Markt eingrenzen")
    plan = await ctx.llm.json(HR_PLAN.format(bedrijf=ctx.company, profiel=ctx.profile_json(), taal="Duits" if ctx.lang == "de" else "Nederlands"),
                              max_tokens=600, fast=True, **ctx.live({'markt': ('Markt: {v}', 'Markt: {v}'), 'regio': ('Regio: {v}', 'Region: {v}')}))
    await ctx.fact(f"Markt: {plan.get('markt', '—')} · regio {plan.get('regio', '—')}",
                   f"Markt: {plan.get('markt', '—')} · Region {plan.get('regio', '—')}")
    await ctx.done("Zoekplan klaar", "Suchplan fertig")

    await ctx.step("signals", "Signalen zoeken", "Signale suchen")
    hits = await search_many(ctx, _strs(plan.get("zoekopdrachten"), 5), freshness="py")
    hits += [dict(h, id=f"n{i + 1}") for i, h in enumerate(await search_many(ctx, _strs(plan.get("nieuws"), 2), news=True,
                                                                               freshness="pm", label="Nieuws" if ctx.lang != "de" else "News"))]
    hits = [h for h in hits if not is_directory(h["url"])][:40]
    texts = await read_pages([h["url"] for h in hits[:8]], budget=9, per_page=1500)
    await ctx.log(f"{len(hits)} bronnen, {sum(1 for t in texts.values() if t)} pagina's gelezen",
                  f"{len(hits)} Quellen, {sum(1 for t in texts.values() if t)} Seiten gelesen")
    await ctx.done(f"{len(hits)} signalen verzameld", f"{len(hits)} Signale gesammelt")

    await ctx.step("distill", "Kansen destilleren", "Chancen herausarbeiten")
    blob = "\n\n".join(f"[{h['id']}] {h['title']} — {h['url']}\n{h['snippet']}\n{texts.get(h['url'], '')[:1200]}" for h in hits)
    data = await ask(ctx, HR_DISTILL.format(bedrijf=ctx.company, markt=plan.get("markt", ""), regio=plan.get("regio", ""),
                                                bronnen=source("zoekresultaten", blob, 24000)), need=('kansen',), watch={'wat': ('Kans: {v}', 'Chance: {v}')}, max_tokens=2200)
    by = {h["id"]: h for h in hits}
    kansen = keep_known(data.get("kansen") or [], set(by))[:8]
    await ctx.done(f"{len(kansen)} concrete kansen", f"{len(kansen)} konkrete Chancen")

    L = ctx.L
    out = [f"## {L('Omzet die blijft liggen bij', 'Umsatz, der liegen bleibt bei')} {plan.get('markt') or ctx.company}", "",
           data.get("samenvatting", ""), "",
           f"*{L(f'{len(hits)} bronnen doorzocht', f'{len(hits)} Quellen durchsucht')} → {len(kansen)} {L('kansen', 'Chancen')}.*"]
    type_label = {"klacht": L("Klacht over aanbieder", "Beschwerde über Anbieter"), "aanbeveling": L("Vraagt om aanbeveling", "Sucht Empfehlung"),
                  "onvervulde vraag": L("Onvervulde vraag", "Ungedeckte Nachfrage"), "trend": L("Trend", "Trend")}
    for k in kansen:
        h = by[k["id"]]
        out += ["", f"#### {type_label.get(k.get('type'), k.get('type', ''))} · {L('potentie', 'Potenzial')} {k.get('potentie', '—')}",
                f"{k.get('wat', '')}", "", f"**{L('Bron', 'Quelle')}:** {link(h['title'], h['url'])}", "",
                f"**{L('Actie', 'Aktion')}:** {k.get('actie', '')}"]
    if not kansen:
        out += ["", L("Vandaag geen harde signalen gevonden. Een digitale medewerker zoekt dit elke week opnieuw en meldt nieuwe kansen.",
                      "Heute keine harten Signale gefunden. Ein digitaler Mitarbeiter sucht wöchentlich neu und meldet neue Chancen.")]
    return {"result": {"kind": "report", "title": L(f"{len(kansen)} kansen die je concurrenten laten liggen", f"{len(kansen)} Chancen, die Ihre Konkurrenz liegen lässt"),
                       "markdown": "\n".join(out)}, "summary": data.get("samenvatting", ""), "roi": (240, 2)}


# ------------------------------------------------------------------ 2. quote factory
QF_INQUIRY = """Bedenk een realistische, specifieke offerteaanvraag die {bedrijf} morgen zou kunnen krijgen. Profiel:
{profiel}

Kies een typische klant en een opdracht die past bij hun echte diensten (met aantallen, locatie, wensen, gewenste
startdatum). Schrijf het zoals een klant het mailt (60-120 woorden). Gebruik een fictieve naam.
Geef JSON: {{"klant": str, "bedrijf_klant": str | null, "onderwerp": str, "aanvraag": str}}"""

QF_QUOTE = """Stel een professionele offerte op namens {bedrijf}.

Profiel (incl. prijzen die op de website staan):
{profiel}

Aanvraag:
{aanvraag}

Regels:
- 3 tot 8 regels (posten) passend bij de aanvraag en de echte diensten van het bedrijf, zoals een vakman ze
  zou opsplitsen (bv. voorbereiding/inmeten, materiaal, arbeid per onderdeel, afvoer, oplevering).
- prijs_per_eenheid ALLEEN invullen als die prijs (of een duidelijke vanaf-prijs) op de website staat; anders null.
  Verzin NOOIT een prijs. Zet bij null in "toelichting" wat de ondernemer moet invullen.
- Aanspreekvorm "{aanspreekvorm}".
Geef JSON:
{{
  "titel": str, "inleiding": str,
  "regels": [{{"omschrijving": str, "aantal": number, "eenheid": str, "prijs_per_eenheid": number | null, "bron": str | null, "toelichting": str | null}}],
  "voorwaarden": [str], "geldigheid_dagen": number, "afsluiting": str
}}"""


async def quote_factory(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    own = "\n\n".join(x for x in (ctx.state.get("user_text"), ctx.state.get("doc_text")) if x).strip()[:6000]
    await ctx.step("inquiry", "Klantaanvraag opstellen", "Kundenanfrage erstellen")
    if own:
        inq = {"klant": L("Klant", "Kunde"), "bedrijf_klant": None, "onderwerp": L("Offerteaanvraag", "Angebotsanfrage"), "aanvraag": own}
        await ctx.log("Ingevoerde aanvraag gebruikt", "Eingegebene Anfrage verwendet")
    else:
        inq = await ctx.llm.json(QF_INQUIRY.format(bedrijf=ctx.company, profiel=ctx.profile_json()), max_tokens=500, temperature=0.7, **ctx.live({'klant': ('Klant: {v}', 'Kunde: {v}'), 'onderwerp': ('Aanvraag: {v}', 'Anfrage: {v}')}))
        await ctx.fact(f"Voorbeeldaanvraag van {inq.get('klant')}: {inq.get('onderwerp')}",
                       f"Beispielanfrage von {inq.get('klant')}: {inq.get('onderwerp')}")
    await ctx.done("Aanvraag ligt klaar", "Anfrage liegt vor")

    await ctx.step("analyze", "Aanvraag analyseren", "Anfrage analysieren")
    prices = ctx.profile.get("prijzen") or []
    await ctx.log(f"{len(prices)} prijs/prijzen van de website beschikbaar", f"{len(prices)} Preis(e) von der Website verfügbar")
    await ctx.done("Analyse klaar", "Analyse fertig")

    await ctx.step("execute", "Offerte opstellen", "Angebot erstellen")
    q = await ask(ctx, QF_QUOTE.format(bedrijf=ctx.company, profiel=ctx.profile_json(5000), aanvraag=source("aanvraag", inq.get("aanvraag", ""), 3000),
                                           aanspreekvorm=ctx.profile.get("aanspreekvorm") or "u"), need=('regels',), watch={'omschrijving': ('Offerteregel: {v}', 'Position: {v}')}, max_tokens=1800)
    vat = 0.19 if ctx.lang == "de" else 0.21
    lines = []
    for r in q.get("regels") or []:
        price = _num(r.get("prijs_per_eenheid"))
        lines.append({"omschrijving": str(r.get("omschrijving") or "").strip() or "—", "aantal": _num(r.get("aantal")) or 1,
                      "eenheid": r.get("eenheid") or L("st", "Stk."), "prijs": price if price and price > 0 else None,
                      "bron": r.get("bron"), "toelichting": r.get("toelichting")})
    known = sum(1 for x in lines if x["prijs"] is not None)
    await ctx.fact(f"{len(lines)} offerteregels · {known} met prijs van de website · {len(lines) - known} in te vullen",
                   f"{len(lines)} Positionen · {known} mit Preis von der Website · {len(lines) - known} auszufüllen")
    await ctx.done("Offerte klaar ter controle", "Angebot bereit zur Prüfung")

    sub = sum(x["aantal"] * x["prijs"] for x in lines if x["prijs"] is not None)
    p = ctx.profile
    data = {
        "company": {"name": ctx.company, "website": ctx.state["website"], **(p.get("contact") or {})},
        "customer": {"name": inq.get("klant"), "company": inq.get("bedrijf_klant")},
        "inquiry": inq, "title": q.get("titel") or L("Offerte", "Angebot"), "intro": q.get("inleiding", ""),
        "lines": lines, "vat_rate": vat, "terms": _strs(q.get("voorwaarden")), "valid_days": int(_num(q.get("geldigheid_dagen")) or 30),
        "closing": q.get("afsluiting", ""), "number": f"{date.today():%Y}-{ctx.run_id[:4].upper()}", "date": date.today().isoformat(),
    }
    md = [f"## {data['title']}", "", f"> {inq.get('aanvraag', '')}", "", data["intro"], "",
          f"| {L('Omschrijving', 'Beschreibung')} | {L('Aantal', 'Menge')} | {L('Prijs', 'Preis')} |", "|---|---:|---:|"]
    for x in lines:
        md.append(f"| {_cell(x['omschrijving'])} | {x['aantal']:g} {_cell(x['eenheid'])} | {('€ %.2f' % x['prijs']) if x['prijs'] is not None else L('*invullen*', '*ausfüllen*')} |")
    md.append(f"\n{L('Subtotaal bekende posten', 'Zwischensumme bekannte Positionen')}: € {sub:,.2f}")
    return {"result": {"kind": "quote_doc", "title": data["title"], "markdown": "\n".join(md), "data": data},
            "summary": inq.get("onderwerp", ""), "roi": (45, 20)}


# ------------------------------------------------------------------ 3. competitor intelligence
CI = """Je bent marktanalist voor {bedrijf}. Profiel:
{profiel}

Concurrenten met hun websitetekst en wat er online over ze te vinden is:
{bronnen}

Analyseer elke concurrent. Gebruik alleen wat in de bronnen staat; onbekend = null. Bij klachten/nieuws: geef de bron-id.
Geef JSON:
{{
  "samenvatting": str,
  "concurrenten": [{{"id": str, "naam": str, "positionering": str, "diensten": [str], "prijzen": str | null,
                    "garanties": str | null, "klachten": [{{"tekst": str, "bron": str}}], "nieuws": [{{"tekst": str, "bron": str}}],
                    "zwakte": str}}],
  "winnen": [{{"titel": str, "uitleg": str, "eerste_stap": str}}]    // precies 3 concrete manieren om ze te verslaan
}}"""


async def competitors(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("competitors", "Concurrenten zoeken", "Wettbewerber suchen")
    p = ctx.profile
    queries = _strs(p.get("zoektermen_concurrenten"), 3) or [f"{p.get('sector') or ''} {p.get('plaats') or ''}".strip()]
    for q in queries:
        await ctx.log(f"Zoeken: “{q}”", f"Suche: „{q}“")
    found = await find_competitors(queries, ctx.state["website"], limit=5)
    if not found:
        await ctx.done("Geen concurrenten gevonden", "Keine Wettbewerber gefunden")
        return {"result": {"kind": "report", "title": L("Geen concurrenten gevonden", "Keine Wettbewerber gefunden"),
                           "markdown": L("Ik kon via zoeken geen duidelijke concurrenten vinden. Probeer het met een andere website.",
                                         "Über die Suche wurden keine klaren Wettbewerber gefunden.")}, "summary": "", "roi": (300, 4)}
    sites: dict[str, str] = {}

    async def read(h: Hit) -> None:
        pages = await read_site(h.url, max_pages=3, budget_s=12)
        sites[h.url] = pages_digest(pages, 1500, 3200)
        await ctx.ch.emit("source", h.title or h.url, url=h.url, words=sum(len(x.text.split()) for x in pages))

    await asyncio.gather(*(read(h) for h in found))
    await ctx.done(f"{len(found)} concurrenten gelezen", f"{len(found)} Wettbewerber gelesen")

    await ctx.step("intel", "Klachten & nieuws verzamelen", "Beschwerden & News sammeln")
    names = [re.split(r"[|\-–—:]", h.title)[0].strip() or _domain(h.url) for h in found]
    rev = await search_many(ctx, [L(f"{n} ervaringen klachten", f"{n} Erfahrungen Beschwerden") for n in names], per=5)
    news = await search_many(ctx, names[:3], news=True, freshness="py", per=4, label=L("Nieuws", "News"))
    for i, h in enumerate(news):
        h["id"] = f"n{i + 1}"
    await ctx.done(f"{len(rev) + len(news)} vermeldingen gevonden", f"{len(rev) + len(news)} Erwähnungen gefunden")

    await ctx.step("execute", "Vergelijken", "Vergleichen")
    blocks = []
    for i, h in enumerate(found):
        blocks.append(f"### C{i + 1}: {names[i]} ({h.url})\n{sites.get(h.url, '')}")
    blocks.append("### Online vermeldingen\n" + "\n".join(f"[{x['id']}] {x['title']} — {x['url']}: {x['snippet']}" for x in rev + news))
    data = await ask(ctx, CI.format(bedrijf=ctx.company, profiel=ctx.profile_json(), bronnen=source("concurrenten", "\n\n".join(blocks), 26000)), need=('concurrenten',), watch={'naam': ('Concurrent: {v}', 'Wettbewerber: {v}'), 'titel': ('Manier om te winnen: {v}', 'Weg zu gewinnen: {v}')},
                              max_tokens=3200)
    srcs = {x["id"]: x for x in rev + news}
    comps = (data.get("concurrenten") or [])[:5]
    await ctx.done("Analyse klaar", "Analyse fertig")

    out = [f"## {L('Concurrentie-inlichtingen', 'Wettbewerbsanalyse')}: {ctx.company}", "", data.get("samenvatting", ""), "",
           f"| {L('Concurrent', 'Wettbewerber')} | {L('Positionering', 'Positionierung')} | {L('Prijzen', 'Preise')} | {L('Garanties', 'Garantien')} |",
           "|---|---|---|---|"]
    for c, h in zip(comps, found):
        out.append(f"| {link(c.get('naam') or h.title, h.url)} | {_cell(c.get('positionering'))} | {_cell(c.get('prijzen'))} | {_cell(c.get('garanties'))} |")
    for c, h in zip(comps, found):
        out += ["", f"#### {c.get('naam') or h.title}", f"{L('Diensten', 'Leistungen')}: {', '.join(_strs(c.get('diensten'), 6)) or '—'}"]
        for k in c.get("klachten") or []:
            s = srcs.get(k.get("bron"))
            if s:
                out.append(f"- {L('Klacht', 'Beschwerde')}: {k.get('tekst')} ({link(s['title'], s['url'])})")
        for k in c.get("nieuws") or []:
            s = srcs.get(k.get("bron"))
            if s:
                out.append(f"- {L('Nieuws', 'News')}: {k.get('tekst')} ({link(s['title'], s['url'])})")
        if c.get("zwakte"):
            out.append(f"- **{L('Zwakke plek', 'Schwachstelle')}:** {c['zwakte']}")
    out += ["", f"### {L('Drie manieren om ze te verslaan', 'Drei Wege, sie zu schlagen')}"]
    for i, w in enumerate((data.get("winnen") or [])[:3], 1):
        out += ["", f"**{i}. {w.get('titel', '')}** — {w.get('uitleg', '')}", f"*{L('Eerste stap', 'Erster Schritt')}:* {w.get('eerste_stap', '')}"]
    return {"result": {"kind": "report", "title": L(f"{len(comps)} concurrenten doorgelicht", f"{len(comps)} Wettbewerber durchleuchtet"),
                       "markdown": "\n".join(out)}, "summary": data.get("samenvatting", ""), "roi": (300, 4)}


# ------------------------------------------------------------------ 4. own digital employee (knowledge base + chat)
OA_SUGGEST = """Je bent een kritische klant van {bedrijf}. Profiel:
{profiel}
Bedenk 5 lastige maar realistische vragen die klanten stellen (prijs, levertijd, garantie, uitzonderingen, regio,
vergelijking). Kort, in spreektaal. Geef JSON: {{"vragen": [str], "begroeting": str}}   // begroeting: 1 zin als chatassistent"""


async def own_agent(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("crawl", "Website grondig lezen", "Website gründlich lesen")

    async def on_page(pg: Page) -> None:
        await ctx.ch.emit("source", pg.title or pg.url, url=pg.url, words=len(pg.text.split()))

    if len(ctx.pages) >= 10:  # step 1 already read the site (up to MAX_PAGES pages): no need to crawl again
        pages = list(ctx.pages)
        await ctx.log(f"{len(pages)} pagina's uit stap 1 hergebruikt", f"{len(pages)} Seiten aus Schritt 1 wiederverwendet")
    else:
        async with Heartbeat(ctx.ch):
            deeper = await read_site(ctx.state["website"], max_pages=max(settings.max_pages, 14), on_page=on_page, budget_s=45,
                                     read_pdfs=True)
        have = {p.url for p in deeper}
        pages = deeper + [p for p in ctx.pages if p.url not in have]
    await ctx.done(f"{len(pages)} pagina's gelezen", f"{len(pages)} Seiten gelesen")

    await ctx.step("kb", "Kennisbank bouwen", "Wissensbasis aufbauen")
    chunks = KBM.chunk_pages(pages)
    p = ctx.profile
    form = p.get("aanspreekvorm") or ("Sie" if ctx.lang == "de" else "u")
    kb = KBM.KB(id=ctx.run_id, company=ctx.company, lang=ctx.lang, tone=p.get("toon") or "", form=form,
                contact=p.get("contact") or {}, chunks=chunks)
    KBM.put(kb)
    await ctx.fact(f"{len(chunks)} kennisblokken uit {len(pages)} pagina's", f"{len(chunks)} Wissensblöcke aus {len(pages)} Seiten")
    await ctx.done("Kennisbank klaar", "Wissensbasis fertig")

    await ctx.step("activate", "Assistent activeren", "Assistent aktivieren")
    try:
        sug = await ctx.llm.json(OA_SUGGEST.format(bedrijf=ctx.company, profiel=ctx.profile_json()), max_tokens=500, fast=True)
    except LLMError:
        sug = {}
    await ctx.log("Getest met een eerste vraag…", "Mit einer ersten Frage getestet…")
    first_q = (_strs(sug.get("vragen"), 5) or [L("Wat doen jullie precies?", "Was machen Sie genau?")])[0]
    try:
        first = await KBM.answer(kb, ctx.llm, first_q, [])
    except LLMError:
        first = None
    await ctx.done("Je digitale medewerker staat klaar", "Ihr digitaler Mitarbeiter ist bereit")
    greeting = sug.get("begroeting") or L(f"Hoi! Ik ben de digitale medewerker van {ctx.company}. Waarmee kan ik helpen?",
                                          f"Hallo! Ich bin der digitale Mitarbeiter von {ctx.company}. Wie kann ich helfen?")
    return {"result": {"kind": "agent", "title": L(f"De digitale medewerker van {ctx.company}", f"Der digitale Mitarbeiter von {ctx.company}"),
                       "markdown": L(f"Kennisbank met {len(chunks)} blokken uit {len(pages)} pagina's.",
                                     f"Wissensbasis mit {len(chunks)} Blöcken aus {len(pages)} Seiten."),
                       "data": {"kb_id": kb.id, "pages": len(pages), "chunks": len(chunks), "greeting": greeting,
                                "suggestions": _strs(sug.get("vragen"), 5),
                                "first": {"q": first_q, **first} if first else None,
                                "page_list": [{"url": x.url, "title": x.title} for x in pages[:20]]}},
            "summary": L("klantvragen beantwoorden via chat", "Kundenfragen per Chat beantworten"), "roi": (6, 300)}


# ------------------------------------------------------------------ 5. partners
PA_TYPES = """{bedrijf} zoekt zakenpartners: bedrijven met DEZELFDE klanten maar andere, niet-concurrerende diensten.
Profiel:
{profiel}
Voorbeeld: voor een keukenmonteur → architecten, projectontwikkelaars, interieurontwerpers, renovatiebedrijven.
Geef JSON: {{"regio": str, "types": [{{"type": str, "waarom": str, "zoekopdracht": str}}]}}   // 4-5 types, zoekopdracht met regio"""

PA_WRITE = """Schrijf voor {bedrijf} samenwerkingsvoorstellen aan deze potentiële partners.
Profiel {bedrijf}:
{profiel}

Gevonden bedrijven (id, type, website-tekst):
{bronnen}

Kies de 5-6 beste (echte bedrijven, geen gidsen of concurrenten). Per partner: waarom de klanten overlappen,
een concreet samenwerkingsidee (bv. doorverwijzing, gezamenlijk pakket) en een korte persoonlijke mail (max 110 woorden,
noem iets specifieks uit hun website, aanspreekvorm {vorm}).
Geef JSON: {{"samenvatting": str, "partners": [{{"id": str, "naam": str, "overlap": str, "idee": str, "onderwerp": str, "mail": str}}]}}"""


async def partners(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("partner_types", "Partnertypes bepalen", "Partnertypen bestimmen")
    plan = await ctx.llm.json(PA_TYPES.format(bedrijf=ctx.company, profiel=ctx.profile_json()), max_tokens=700, fast=True, **ctx.live({'type': ('Soort partner: {v}', 'Partnertyp: {v}')}))
    types = [t for t in plan.get("types") or [] if isinstance(t, dict) and t.get("zoekopdracht")][:5]
    for t in types:
        await ctx.fact(f"{t.get('type')}: {t.get('waarom', '')}")
    await ctx.done(f"{len(types)} soorten partners", f"{len(types)} Partnertypen")

    await ctx.step("partner_search", "Partners zoeken", "Partner suchen")
    cands: list[dict[str, Any]] = []
    own = _domain(ctx.state["website"])
    for t, hits in zip(types, await asyncio.gather(*(web_search(t["zoekopdracht"], ctx.lang, count=8) for t in types))):
        await ctx.log(f"Zoeken: “{t['zoekopdracht']}” → {len(hits)}", f"Suche: „{t['zoekopdracht']}“ → {len(hits)}")
        n = 0
        for h in hits:
            if is_directory(h.url) or _domain(h.url) == own or any(_domain(c["url"]) == _domain(h.url) for c in cands):
                continue
            cands.append({"id": f"p{len(cands) + 1}", "type": t.get("type"), "title": h.title, "url": h.url, "snippet": h.snippet})
            n += 1
            if n >= 3:
                break
    texts = await read_pages([c["url"] for c in cands[:14]], budget=10, per_page=1200)
    for c in cands[:14]:
        if texts.get(c["url"]):
            await ctx.ch.emit("source", c["title"][:80] or c["url"], url=c["url"])
    await ctx.done(f"{len(cands)} kandidaten gevonden", f"{len(cands)} Kandidaten gefunden")

    await ctx.step("execute", "Voorstellen schrijven", "Vorschläge schreiben")
    blob = "\n\n".join(f"[{c['id']}] ({c['type']}) {c['title']} — {c['url']}\n{c['snippet']}\n{texts.get(c['url'], '')[:900]}" for c in cands[:14])
    data = await ask(ctx, PA_WRITE.format(bedrijf=ctx.company, profiel=ctx.profile_json(), bronnen=source("kandidaten", blob, 20000),
                                              vorm=ctx.profile.get("aanspreekvorm") or "u"), need=('partners',), watch={'naam': ('Partner: {v}', 'Partner: {v}'), 'idee': ('Idee: {v}', 'Idee: {v}')}, max_tokens=3000)
    by = {c["id"]: c for c in cands}
    ps = keep_known(data.get("partners") or [], set(by))[:6]
    await ctx.done(f"{len(ps)} voorstellen klaar", f"{len(ps)} Vorschläge fertig")
    out = [f"## {L('Nieuwe zakenpartners voor', 'Neue Geschäftspartner für')} {ctx.company}", "", data.get("samenvatting", "")]
    for x in ps:
        c = by[x["id"]]
        out += ["", f"#### {link(x.get('naam') or c['title'], c['url'])} · {c['type']}",
                f"**{L('Overlap', 'Überschneidung')}:** {x.get('overlap', '')}", "", f"**{L('Idee', 'Idee')}:** {x.get('idee', '')}", "",
                f"**{L('Onderwerp', 'Betreff')}:** {x.get('onderwerp', '')}", "", x.get("mail", ""), "", "---"]
    return {"result": {"kind": "report", "title": L(f"{len(ps)} zakenpartners met voorstel", f"{len(ps)} Geschäftspartner mit Vorschlag"),
                       "markdown": "\n".join(out), "copy_text": "\n\n".join(f"{x.get('onderwerp')}\n{x.get('mail')}" for x in ps)},
            "summary": data.get("samenvatting", ""), "roi": (240, 1)}


# ------------------------------------------------------------------ 7. procurement
PR_PLAN = """Welke producten, materialen en diensten koopt {bedrijf} waarschijnlijk regelmatig in? Profiel:
{profiel}
Geef JSON: {{"inkoop": [{{"categorie": str, "voorbeeldproduct": str, "waarom": str, "zoekopdracht": str}}]}}
- 5 categorieën met de grootste uitgaven. zoekopdracht: om leveranciers met openbare prijzen te vinden (bv. "… prijs groothandel")."""

PR_CMP = """Je bent inkoper voor {bedrijf}. Hieronder zoekresultaten en webshop-fragmenten per inkoopcategorie.
{bronnen}

Haal per categorie 2-4 leveranciers met een OPENBARE prijs uit de bronnen (exact overnemen, met eenheid). Geen prijs in
de bron = prijs null. Gebruik de bron-id. Geef daarna advies.
Geef JSON:
{{
  "samenvatting": str,
  "categorieen": [{{"categorie": str, "aanbod": [{{"id": str, "leverancier": str, "product": str, "prijs": str | null, "eenheid": str | null}}],
                   "tip": str}}],
  "nodig_voor_besparing": [str]      // welke gegevens van het bedrijf nodig zijn om echte besparing te berekenen
}}"""


async def procurement(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("purchases", "Inkoop in kaart brengen", "Einkauf erfassen")
    plan = await ctx.llm.json(PR_PLAN.format(bedrijf=ctx.company, profiel=ctx.profile_json()), max_tokens=700, fast=True, **ctx.live({'categorie': ('Inkoopcategorie: {v}', 'Einkaufskategorie: {v}')}))
    cats = [c for c in plan.get("inkoop") or [] if isinstance(c, dict) and c.get("zoekopdracht")][:5]
    for c in cats:
        await ctx.fact(f"{c.get('categorie')}: {c.get('voorbeeldproduct')}")
    await ctx.done(f"{len(cats)} inkoopcategorieën", f"{len(cats)} Einkaufskategorien")

    await ctx.step("suppliers", "Leveranciers & prijzen zoeken", "Lieferanten & Preise suchen")
    hits_all: list[dict[str, Any]] = []
    for c, hits in zip(cats, await asyncio.gather(*(web_search(c["zoekopdracht"], ctx.lang, count=8) for c in cats))):
        await ctx.log(f"Zoeken: “{c['zoekopdracht']}” → {len(hits)}", f"Suche: „{c['zoekopdracht']}“ → {len(hits)}")
        for h in hits[:5]:
            hits_all.append({"id": f"s{len(hits_all) + 1}", "cat": c.get("categorie"), "title": h.title, "url": h.url, "snippet": h.snippet})
    texts = await read_pages([h["url"] for h in hits_all if not is_directory(h["url"])][:15], budget=10, per_page=1400)
    await ctx.log(f"{sum(1 for t in texts.values() if t)} webshops en prijslijsten gelezen",
                  f"{sum(1 for t in texts.values() if t)} Shops und Preislisten gelesen")
    await ctx.done(f"{len(hits_all)} leveranciers gevonden", f"{len(hits_all)} Lieferanten gefunden")

    await ctx.step("execute", "Vergelijken", "Vergleichen")
    blob = "\n\n".join(f"[{h['id']}] ({h['cat']}) {h['title']} — {h['url']}\n{h['snippet']}\n{texts.get(h['url'], '')[:1000]}" for h in hits_all)
    data = await ask(ctx, PR_CMP.format(bedrijf=ctx.company, bronnen=source("leveranciers", blob, 24000)), need=('categorieen',), watch={'categorie': ('Categorie: {v}', 'Kategorie: {v}'), 'leverancier': ('Leverancier: {v}', 'Lieferant: {v}')}, max_tokens=2600)
    by = {h["id"]: h for h in hits_all}
    await ctx.done("Vergelijking klaar", "Vergleich fertig")
    out = [f"## {L('Inkoopscan', 'Einkaufsanalyse')}: {ctx.company}", "", data.get("samenvatting", ""), "",
           L("*Prijzen zijn openbare webprijzen. Echte besparing berekenen we zodra je huidige inkoopprijzen bekend zijn.*",
             "*Preise sind öffentliche Webpreise. Echte Einsparungen berechnen wir, sobald Ihre aktuellen Einkaufspreise bekannt sind.*")]
    n_offers = 0
    for c in data.get("categorieen") or []:
        offers = keep_known(c.get("aanbod") or [], set(by))
        if not offers:
            continue
        out += ["", f"#### {c.get('categorie', '')}", f"| {L('Leverancier', 'Lieferant')} | {L('Product', 'Produkt')} | {L('Prijs', 'Preis')} |", "|---|---|---:|"]
        for o in offers:
            n_offers += 1
            out.append(f"| {link(o.get('leverancier') or by[o['id']]['title'], by[o['id']]['url'])} | {_cell(o.get('product'))} | "
                       f"{_cell(o.get('prijs'))}{(' / ' + o['eenheid']) if o.get('eenheid') and o.get('prijs') else ''} |")
        if c.get("tip"):
            out.append(f"\n*{L('Tip', 'Tipp')}:* {c['tip']}")
    if data.get("nodig_voor_besparing"):
        out += ["", f"#### {L('Om je echte besparing te berekenen', 'Um Ihre echte Einsparung zu berechnen')}", *[f"- {x}" for x in _strs(data['nodig_voor_besparing'])]]
    return {"result": {"kind": "report", "title": L(f"{n_offers} alternatieve aanbiedingen gevonden", f"{n_offers} alternative Angebote gefunden"),
                       "markdown": "\n".join(out)}, "summary": data.get("samenvatting", ""), "roi": (180, 2)}


# ------------------------------------------------------------------ 8. campaign
CA = """Maak een complete marketingcampagne voor {bedrijf}. Profiel:
{profiel}

Actuele marktontwikkelingen (nieuws, met id):
{nieuws}

Regels: gebruik alleen echte diensten en prijzen uit het profiel (anders "prijs op aanvraag"). Verwijs bij marktfeiten
naar de nieuws-id. Concreet, geen clichés.
Geef JSON:
{{
  "inzicht": str, "idee": str, "doelgroep": str, "bron_ids": [str],
  "landing": {{"kop": str, "subkop": str, "secties": [{{"titel": str, "tekst": str}}], "bewijs": [str], "cta": str}},
  "posts": [{{"kanaal": "LinkedIn" | "Instagram" | "Facebook", "tekst": str}}],   // precies 5
  "salesmail": {{"onderwerp": str, "tekst": str}},
  "aanbod": {{"naam": str, "inhoud": [str], "prijs": str, "geldig_tot": str}}
}}"""


async def campaign(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("market_news", "Markt & nieuws lezen", "Markt & News lesen")
    p = ctx.profile
    sector = p.get("sector") or ""
    news = await search_many(ctx, [f"{sector} {p.get('plaats') or ''}".strip(), L(f"{sector} trends 2026", f"{sector} Trends 2026")],
                             news=True, freshness="pm", per=6, label=L("Nieuws", "News"))
    await ctx.done(f"{len(news)} actuele berichten", f"{len(news)} aktuelle Meldungen")
    await ctx.step("execute", "Campagne maken", "Kampagne erstellen")
    nblob = "\n".join(f"[{n['id']}] {n['title']} ({n['age']}) — {n['url']}: {n['snippet']}" for n in news) or "(geen)"
    data = await ask(ctx, CA.format(bedrijf=ctx.company, profiel=ctx.profile_json(4500), nieuws=source("nieuws", nblob, 6000)), need=('idee', 'landing', 'posts'), watch={'idee': ('Idee: {v}', 'Idee: {v}'), 'kop': ('Landingspagina: {v}', 'Landingpage: {v}'), 'onderwerp': ('Salesmail: {v}', 'Sales-Mail: {v}'), 'naam': ('Aanbod: {v}', 'Angebot: {v}')},
                              max_tokens=3000, temperature=0.6)
    await ctx.fact(f"Idee: {data.get('idee', '')}", f"Idee: {data.get('idee', '')}")
    await ctx.done("Campagne klaar", "Kampagne fertig")
    by = {n["id"]: n for n in news}
    lp = data.get("landing") or {}
    out = [f"## {L('Campagne', 'Kampagne')}: {data.get('idee', '')}", "", f"**{L('Inzicht', 'Insight')}:** {data.get('inzicht', '')}", "",
           f"**{L('Doelgroep', 'Zielgruppe')}:** {data.get('doelgroep', '')}"]
    refs = [by[i] for i in _strs(data.get("bron_ids")) if i in by]
    if refs:
        out += ["", f"*{L('Gebaseerd op', 'Basierend auf')}:* " + " · ".join(link(r["title"], r["url"]) for r in refs)]
    out += ["", "### " + L("Social posts", "Social Posts")]
    for i, ps in enumerate((data.get("posts") or [])[:5], 1):
        out += ["", f"**{i}. {ps.get('kanaal', '')}**", ps.get("tekst", "")]
    sm = data.get("salesmail") or {}
    out += ["", "### " + L("Salesmail", "Sales-Mail"), f"**{L('Onderwerp', 'Betreff')}:** {sm.get('onderwerp', '')}", "", sm.get("tekst", "")]
    of = data.get("aanbod") or {}
    out += ["", "### " + L("Aanbod", "Angebot"), f"**{of.get('naam', '')}** — {of.get('prijs', '')}", *[f"- {x}" for x in _strs(of.get("inhoud"))],
            f"*{of.get('geldig_tot', '')}*"]
    return {"result": {"kind": "campaign", "title": L("Je campagne staat klaar", "Ihre Kampagne ist fertig"), "markdown": "\n".join(out),
                       "data": {"landing": lp, "company": ctx.company, "idea": data.get("idee", "")}},
            "summary": data.get("idee", ""), "roi": (480, 2)}


# ------------------------------------------------------------------ 9. next market
NM_PLAN = """Welke 3 aangrenzende markten kan {bedrijf} betreden die ze nu niet expliciet bedienen?
(aangrenzende sectoren, nieuwe regio's of klantsegmenten). Profiel:
{profiel}
Geef JSON: {{"markten": [{{"naam": str, "soort": "sector" | "regio" | "segment", "waarom": str, "zoekopdrachten": [str]}}]}}
- zoekopdrachten: 2 per markt om ECHTE voorbeeldorganisaties in die markt te vinden (bv. "kinderopvang Amersfoort", "VvE beheer Utrecht")."""

NM_WRITE = """Schrijf voor {bedrijf} een markttoetredingsvoorstel per markt. Profiel:
{profiel}

Markten en gevonden organisaties (id):
{bronnen}

Per markt: kies 3 echte voorbeeldklanten uit de bronnen (id), waardepropositie, eerste aanbod, kanaal, plan voor de
eerste 30 dagen, risico. Geef JSON:
{{"samenvatting": str, "markten": [{{"naam": str, "waarom": str, "voorbeeldklanten": [{{"id": str, "naam": str, "waarom": str}}],
  "propositie": str, "aanbod": str, "kanaal": str, "plan_30_dagen": [str], "risico": str}}]}}"""


async def next_market(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("markets", "Markten verkennen", "Märkte erkunden")
    plan = await ctx.llm.json(NM_PLAN.format(bedrijf=ctx.company, profiel=ctx.profile_json()), max_tokens=800, fast=True, **ctx.live({'naam': ('Markt: {v}', 'Markt: {v}')}))
    mkts = [m for m in plan.get("markten") or [] if isinstance(m, dict)][:3]
    for m in mkts:
        await ctx.fact(f"{m.get('naam')} ({m.get('soort')}): {m.get('waarom', '')}")
    await ctx.done(f"{len(mkts)} kansrijke markten", f"{len(mkts)} aussichtsreiche Märkte")

    await ctx.step("customers", "Voorbeeldklanten zoeken", "Beispielkunden suchen")
    cands: list[dict[str, Any]] = []
    qs = [(m.get("naam"), q) for m in mkts for q in _strs(m.get("zoekopdrachten"), 2)]
    for (mname, q), hits in zip(qs, await asyncio.gather(*(web_search(q, ctx.lang, count=8) for _, q in qs))):
        await ctx.log(f"Zoeken: “{q}” → {len(hits)}", f"Suche: „{q}“ → {len(hits)}")
        for h in hits:
            if is_directory(h.url) or any(_domain(c["url"]) == _domain(h.url) for c in cands):
                continue
            cands.append({"id": f"k{len(cands) + 1}", "markt": mname, "title": h.title, "url": h.url, "snippet": h.snippet})
    await ctx.done(f"{len(cands)} organisaties gevonden", f"{len(cands)} Organisationen gefunden")

    await ctx.step("execute", "Plan schrijven", "Plan schreiben")
    blob = "\n".join(f"[{c['id']}] ({c['markt']}) {c['title']} — {c['url']}: {c['snippet']}" for c in cands[:45])
    data = await ask(ctx, NM_WRITE.format(bedrijf=ctx.company, profiel=ctx.profile_json(), bronnen=source("markten", blob, 18000)), need=('markten',), watch={'naam': ('Markt: {v}', 'Markt: {v}'), 'propositie': ('Propositie: {v}', 'Angebot: {v}')},
                              max_tokens=3000)
    by = {c["id"]: c for c in cands}
    await ctx.done("Plan klaar", "Plan fertig")
    out = [f"## {L('Je volgende markt', 'Ihr nächster Markt')}", "", data.get("samenvatting", "")]
    for m in (data.get("markten") or [])[:3]:
        out += ["", f"### {m.get('naam', '')}", m.get("waarom", ""), "", f"**{L('Voorbeeldklanten', 'Beispielkunden')}:**"]
        for v in keep_known(m.get("voorbeeldklanten") or [], set(by))[:3]:
            out.append(f"- {link(v.get('naam') or by[v['id']]['title'], by[v['id']]['url'])} — {v.get('waarom', '')}")
        out += ["", f"**{L('Propositie', 'Wertversprechen')}:** {m.get('propositie', '')}", "",
                f"**{L('Eerste aanbod', 'Erstes Angebot')}:** {m.get('aanbod', '')} · **{L('Kanaal', 'Kanal')}:** {m.get('kanaal', '')}", "",
                f"**{L('Eerste 30 dagen', 'Erste 30 Tage')}:**", *[f"{i}. {x}" for i, x in enumerate(_strs(m.get('plan_30_dagen'), 6), 1)],
                "", f"*{L('Risico', 'Risiko')}:* {m.get('risico', '')}"]
    return {"result": {"kind": "report", "title": L("3 nieuwe markten met voorbeeldklanten", "3 neue Märkte mit Beispielkunden"),
                       "markdown": "\n".join(out)}, "summary": data.get("samenvatting", ""), "roi": (480, 1)}


# ------------------------------------------------------------------ 10. no admin
NA_DESIGN = """Breng de waarschijnlijke werkprocessen van {bedrijf} in kaart. Profiel:
{profiel}

Geef JSON:
{{
  "processen": [{{"naam": str, "hoe_vaak": str, "minuten_per_keer": number, "repeterend": str, "automatiseerbaar": number}}],   // 6, automatiseerbaar 0-100
  "automatiseringen": [{{"naam": str, "trigger": str, "stappen": [str], "resultaat": str, "uren_per_maand": number}}],         // 3, grootste winst eerst
  "demo": {{"automatisering": str, "invoer_soort": str,                                                                      // de eerste automatisering
           "voorbeelden": [{{"van": str, "onderwerp": str, "inhoud": str}}]}}                                                // 4 realistische, fictieve inkomende items, inhoud max 40 woorden
}}"""

NA_RUN = """Voer deze automatisering uit voor {bedrijf}: "{auto}". Stappen: {stappen}
Profiel: {profiel}

Verwerk ELK voorbeeld hieronder alsof je de digitale medewerker bent die dit werk echt doet:
{voorbeelden}

Geef JSON: {{"uitvoer": [{{"nr": number, "categorie": str, "kerngegevens": str, "actie_gedaan": str, "concept": str}}],
            "samenvatting": str}}    // concept: het concrete resultaat (bv. antwoord, boekingsregel, planning) in max 60 woorden"""


async def no_admin(ctx: Ctx) -> dict[str, Any]:
    L = ctx.L
    await ctx.step("workflows", "Werkprocessen afleiden", "Arbeitsabläufe ableiten")
    d = await ask(ctx, NA_DESIGN.format(bedrijf=ctx.company, profiel=ctx.profile_json()), need=('processen', 'automatiseringen'), watch={'naam': ('Gevonden: {v}', 'Gefunden: {v}'), 'invoer_soort': ('Voorbeelden maken van: {v}', 'Beispiele erstellen für: {v}'), 'onderwerp': ('Voorbeeld: {v}', 'Beispiel: {v}')}, max_tokens=2000)
    procs = [x for x in d.get("processen") or [] if isinstance(x, dict)][:8]
    for x in sorted(procs, key=lambda x: -(_num(x.get("automatiseerbaar")) or 0))[:3]:
        await ctx.fact(f"{x.get('naam')}: {x.get('hoe_vaak')} · ~{_num(x.get('minuten_per_keer')) or 0:g} min · {int(_num(x.get('automatiseerbaar')) or 0)}% automatiseerbaar",
                       f"{x.get('naam')}: {x.get('hoe_vaak')} · ~{_num(x.get('minuten_per_keer')) or 0:g} Min. · {int(_num(x.get('automatiseerbaar')) or 0)} % automatisierbar")
    await ctx.done(f"{len(procs)} processen gevonden", f"{len(procs)} Abläufe gefunden")

    await ctx.step("design", "Automatiseringen ontwerpen", "Automatisierungen entwerfen")
    autos = [a for a in d.get("automatiseringen") or [] if isinstance(a, dict)][:3]
    for a in autos:
        await ctx.fact(f"{a.get('naam')} → {_num(a.get('uren_per_maand')) or 0:g} uur/maand", f"{a.get('naam')} → {_num(a.get('uren_per_maand')) or 0:g} Std./Monat")
    await ctx.done("3 automatiseringen ontworpen", "3 Automatisierungen entworfen")

    await ctx.step("demo", "Eén automatisering uitvoeren", "Eine Automatisierung ausführen")
    demo = d.get("demo") or {}
    samples = [s for s in demo.get("voorbeelden") or [] if isinstance(s, dict)][:5]
    first = autos[0] if autos else {"naam": demo.get("automatisering", ""), "stappen": []}
    await ctx.log(f"{len(samples)} voorbeelden van “{demo.get('invoer_soort', '')}” verwerken…", f"{len(samples)} Beispiele „{demo.get('invoer_soort', '')}“ verarbeiten…")
    blob = "\n\n".join(f"[{i}] Van: {s.get('van')}\nOnderwerp: {s.get('onderwerp')}\n{s.get('inhoud')}" for i, s in enumerate(samples, 1))
    run = await ask(ctx, NA_RUN.format(bedrijf=ctx.company, auto=first.get("naam", ""), stappen="; ".join(_strs(first.get("stappen"), 8)),
                                           profiel=ctx.profile_json(2000), voorbeelden=source("voorbeelden", blob, 8000)), need=('uitvoer',), watch={'actie_gedaan': ('Gedaan: {v}', 'Erledigt: {v}')}, max_tokens=2600)
    outp = [o for o in run.get("uitvoer") or [] if isinstance(o, dict)]
    await ctx.done(f"{len(outp)} items verwerkt", f"{len(outp)} Vorgänge verarbeitet")

    hours = sum(_num(a.get("uren_per_maand")) or 0 for a in autos)
    out = [f"## {L('Je bedrijf zonder administratie', 'Ihr Unternehmen ohne Verwaltungsaufwand')}", "",
           L(f"Ik zie ongeveer **{hours:g} uur per maand** aan werk dat een digitale medewerker kan overnemen.",
             f"Ich sehe etwa **{hours:g} Stunden pro Monat** an Arbeit, die ein digitaler Mitarbeiter übernehmen kann."), "",
           f"### {L('Je werkprocessen', 'Ihre Arbeitsabläufe')}", f"| {L('Proces', 'Ablauf')} | {L('Hoe vaak', 'Wie oft')} | Min. | {L('Automatiseerbaar', 'Automatisierbar')} |", "|---|---|---:|---:|"]
    for x in procs:
        out.append(f"| {_cell(x.get('naam'))} | {_cell(x.get('hoe_vaak'))} | {_num(x.get('minuten_per_keer')) or 0:g} | {int(_num(x.get('automatiseerbaar')) or 0)}% |")
    out += ["", f"### {L('Ontworpen automatiseringen', 'Entworfene Automatisierungen')}"]
    for a in autos:
        out += ["", f"**{a.get('naam')}** — {L('trigger', 'Auslöser')}: {a.get('trigger', '')} · {_num(a.get('uren_per_maand')) or 0:g} {L('uur/maand', 'Std./Monat')}",
                *[f"{i}. {s}" for i, s in enumerate(_strs(a.get("stappen"), 8), 1)], f"→ {a.get('resultaat', '')}"]
    out += ["", f"### {L('Live uitgevoerd', 'Live ausgeführt')}: {first.get('naam', '')}", run.get("samenvatting", ""), "",
            f"| # | {L('Binnengekomen', 'Eingang')} | {L('Categorie', 'Kategorie')} | {L('Gedaan', 'Erledigt')} | {L('Resultaat', 'Ergebnis')} |", "|---:|---|---|---|---|"]
    for o in outp:
        i = int(_num(o.get("nr")) or 0)
        s = samples[i - 1] if 1 <= i <= len(samples) else {}
        out.append(f"| {i} | {_cell(s.get('onderwerp'))} | {_cell(o.get('categorie'))} | {_cell(o.get('actie_gedaan'))} | {_cell(o.get('concept'))} |")
    out += ["", L("*Voorbeelddata is fictief en door de digitale medewerker gegenereerd om de werking te laten zien.*",
                  "*Die Beispieldaten sind fiktiv und wurden zur Demonstration erzeugt.*")]
    return {"result": {"kind": "report", "title": L(f"{hours:g} uur per maand terug", f"{hours:g} Stunden pro Monat zurück"),
                       "markdown": "\n".join(out)}, "summary": first.get("naam", ""), "roi": (20, int(max(10, hours * 3)))}


JOBS: dict[str, Job] = {
    "profile": profile_job,
    "hidden_revenue": hidden_revenue,
    "quote_factory": quote_factory,
    "competitors": competitors,
    "own_agent": own_agent,
    "partners": partners,
    "procurement": procurement,
    "campaign": campaign,
    "next_market": next_market,
    "no_admin": no_admin,
}
