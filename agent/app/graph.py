"""The digital employee as a LangGraph state machine.

intake → [read_document] → research_company → [research_competitors] → analyze → execute → review ⟲ → finalize

Every node reports what it is doing through the run's channel, which the visitor watches live.
"""

from __future__ import annotations

import asyncio
from datetime import date
import json
import logging
import re
import time
from typing import Any, TypedDict
from urllib.parse import urlparse

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from . import prompts as P
from .config import settings
from .events import RunChannel
from .i18n import TASK_LABELS as TASK_LABELS_I18N, VAT as VAT_BY_LANG
from .llm import LLM, LLMError, source
from .tools.documents import document_to_text
from .tools.reviews import find_place_reviews
from .tools.tenders import gather_opportunities
from . import profiles as PROFILES
from .jobs import JOBS, Ctx, site_review_job
from .quality import assess as assess_quality
from .live import Heartbeat, Live
from .tools.search import find_competitors, web_search
from .tools.web import Page, pages_digest, read_site

VAT = 0.21


# Fixed words in delivered results, per language
T: dict[str, dict[str, str]] = {
    "nl": {
        "reply_for": "Antwoord namens {c}", "subject": "Onderwerp", "internal_notes": "Interne notities (niet meesturen)",
        "quote": "Offerte", "quote_for": "Offerte namens {c}", "desc": "Omschrijving", "qty": "Aantal", "unit_price": "Prijs p/e",
        "total": "Totaal", "subtotal": "Subtotaal", "vat": "Btw {p}%", "total_incl": "Totaal incl. btw",
        "indicative": "Indicatieve prijs: niet gevonden op de website, graag controleren.", "terms": "Voorwaarden",
        "valid": "Deze offerte is {d} dagen geldig.", "assumptions": "Aannames (intern)", "unit": "st",
        "overview": "overzicht", "document": "Document", "processed": "verwerkt", "key_data": "Kerngegevens", "field": "Veld",
        "value": "Waarde", "parties": "Partijen", "role": "Rol", "name": "Naam", "dates": "Datums", "date": "Datum",
        "lines": "Regels", "price": "Prijs", "amounts": "Bedragen", "amount": "Bedrag", "todo": "Wat moet er gebeuren",
        "attention": "Let op", "research": "Onderzoek: {c} en concurrenten",
        "reviews_of": "Reviews van {c}", "google_score": "**Google-score: {r} ★** uit {t} reviews · hieronder de {n} meest relevante",
        "avg": "**{n} reviews · gemiddeld {a} ★**", "stars": "Sterren", "count": "Aantal", "happy": "Waar klanten blij mee zijn",
        "better": "Waar het beter kan", "theme": "Thema", "how_often": "Hoe vaak", "says": "Klant zegt", "do": "Wat ik zou doen",
        "drafts": "Conceptantwoorden", "drafts_sub": "*Klaar om te plaatsen — eerst de reviews die aandacht nodig hebben.*",
        "urgent": "**reageer vandaag**", "customer": "Klant", "answer": "Antwoord", "no_answer": "(geen antwoord gegenereerd)",
        "maps": "Bekijk de reviews op Google Maps", "reviews_title": "Reviewanalyse en {n} antwoorden",
        "opp_title": "{n} kansen voor {c}", "opp_result_title": "{n} actuele opdrachten en kansen",
        "opp_searched": "Doorzocht: TenderNed ({tn} publicaties), TED ({ted} EU-aankondigingen) en {web} web- en nieuwsresultaten → {cand} kandidaten → {n} passend.",
        "opp_deadline": "sluit {d}", "opp_days": "nog {n} dagen", "opp_match": "match {s}%", "opp_why": "Waarom", "opp_next": "Volgende stap",
        "opp_tenders": "Openbare aanbestedingen", "opp_projects": "Projecten, aanvragen en nieuws",
        "opp_none": "Vandaag geen open opdracht gevonden die goed past. Een digitale medewerker houdt dit dagelijks bij en meldt nieuwe kansen zodra ze verschijnen.",
        "opp_first_mail": "Eerste mail voor: {c}",
    },
    "de": {
        "reply_for": "Antwort im Namen von {c}", "subject": "Betreff", "internal_notes": "Interne Notizen (nicht mitsenden)",
        "quote": "Angebot", "quote_for": "Angebot im Namen von {c}", "desc": "Beschreibung", "qty": "Menge", "unit_price": "Einzelpreis",
        "total": "Gesamt", "subtotal": "Zwischensumme", "vat": "MwSt. {p} %", "total_incl": "Gesamt inkl. MwSt.",
        "indicative": "Richtpreis: nicht auf der Website gefunden, bitte prüfen.", "terms": "Bedingungen",
        "valid": "Dieses Angebot ist {d} Tage gültig.", "assumptions": "Annahmen (intern)", "unit": "Stk.",
        "overview": "Übersicht", "document": "Dokument", "processed": "verarbeitet", "key_data": "Eckdaten", "field": "Feld",
        "value": "Wert", "parties": "Parteien", "role": "Rolle", "name": "Name", "dates": "Termine", "date": "Datum",
        "lines": "Positionen", "price": "Preis", "amounts": "Beträge", "amount": "Betrag", "todo": "Was zu tun ist",
        "attention": "Achtung", "research": "Analyse: {c} und Wettbewerber",
        "reviews_of": "Bewertungen von {c}", "google_score": "**Google-Bewertung: {r} ★** aus {t} Bewertungen · unten die {n} relevantesten",
        "avg": "**{n} Bewertungen · Durchschnitt {a} ★**", "stars": "Sterne", "count": "Anzahl", "happy": "Was Kunden schätzen",
        "better": "Was besser geht", "theme": "Thema", "how_often": "Wie oft", "says": "Kunde sagt", "do": "Was ich tun würde",
        "drafts": "Antwortentwürfe", "drafts_sub": "*Bereit zum Veröffentlichen – zuerst die Bewertungen, die Aufmerksamkeit brauchen.*",
        "urgent": "**heute antworten**", "customer": "Kunde", "answer": "Antwort", "no_answer": "(keine Antwort erzeugt)",
        "maps": "Bewertungen auf Google Maps ansehen", "reviews_title": "Bewertungsanalyse und {n} Antworten",
        "opp_title": "{n} Chancen für {c}", "opp_result_title": "{n} aktuelle Aufträge und Chancen",
        "opp_searched": "Durchsucht: TED ({ted} EU-Bekanntmachungen) und {web} Web- und News-Ergebnisse → {cand} Kandidaten → {n} passend.",
        "opp_deadline": "Frist {d}", "opp_days": "noch {n} Tage", "opp_match": "Übereinstimmung {s} %", "opp_why": "Warum", "opp_next": "Nächster Schritt",
        "opp_tenders": "Öffentliche Ausschreibungen", "opp_projects": "Projekte, Anfragen und News",
        "opp_none": "Heute keinen offenen Auftrag gefunden, der gut passt. Ein digitaler Mitarbeiter prüft das täglich und meldet neue Chancen, sobald sie erscheinen.",
        "opp_first_mail": "Erste E-Mail für: {c}",
    },
}


def _t(state: State, key: str, **kw: Any) -> str:
    return T.get(state.get("lang") or "nl", T["nl"])[key].format(**kw)


class UserFacingError(RuntimeError):
    """Stops the run with a message meant for the visitor."""
log = logging.getLogger(__name__)


class State(TypedDict, total=False):
    task: str
    website: str
    user_text: str
    doc_name: str
    doc_text: str
    pages: list[dict[str, str]]
    profile: dict[str, Any]
    competitors: list[dict[str, str]]
    analysis: dict[str, Any]
    draft: dict[str, Any]
    review: dict[str, Any]
    revisions: int
    result: dict[str, Any]
    roi: dict[str, Any]
    has_upload: bool
    revise: bool
    reviews: list[dict[str, Any]]
    place: dict[str, Any]
    lang: str
    opportunities: list[dict[str, Any]]
    opp_stats: dict[str, Any]
    job_result: dict[str, Any]
    preloaded: bool
    quality: dict[str, Any]


# ------------------------------------------------------------------ helpers
def _ctx(config: RunnableConfig) -> tuple[RunChannel, LLM]:
    c = config["configurable"]
    return c["channel"], c["llm"]


def ch_l(ch: RunChannel, nl: str, de: str) -> str:
    return de if ch.lang == "de" else nl


def _company(state: State) -> str:
    p = state.get("profile") or {}
    return p.get("bedrijfsnaam") or (urlparse(state["website"]).hostname or "het bedrijf").removeprefix("www.")


def _input_block(state: State) -> str:
    parts = []
    if state.get("user_text"):
        parts.append(source("invoer van de bezoeker", state["user_text"], 6000))
    if state.get("doc_text"):
        parts.append(source(f"document {state.get('doc_name', '')}", state["doc_text"], 12000))
    return "\n".join(parts) or "(geen extra invoer)"


def _reviews_block(state: State) -> str:
    lines = []
    for i, r in enumerate(state.get("reviews") or [], 1):
        stars = f"{r['rating']}★" if r.get("rating") else "?★"
        lines.append(f"[{i}] {stars} — {r.get('author') or 'Anoniem'} ({r.get('when') or 'datum onbekend'}):\n{r.get('text') or '(geen tekst)'}")
    return source("reviews", "\n\n".join(lines), 14000)


def _profile_json(state: State) -> str:
    return json.dumps(state.get("profile") or {}, ensure_ascii=False, indent=1)[:5000]


def _num(v: Any, default: float = 0.0) -> float:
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
            return default
    return default


def eur(v: float, lang: str = "nl") -> str:
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €" if lang == "de" else f"€ {s}"


def _cell(v: Any) -> str:
    return str(v if v not in (None, "") else "—").replace("|", "/").replace("\n", " ")


# ------------------------------------------------------------------ nodes
async def intake(state: State, config: RunnableConfig) -> State:
    ch, _ = _ctx(config)
    await ch.step("intake", "Opdracht ontvangen")
    if state["task"] != "profile":
        await ch.emit("log", ch_l(ch, f"Taak: {_task_label(state)}", f"Aufgabe: {_task_label(state)}"))
    await ch.emit("log", f"Website: {state['website']}")
    if state.get("user_text"):
        words = len(state["user_text"].split())
        await ch.emit("log", f"Beschrijving/bericht ontvangen ({words} woorden)")
    if state.get("doc_name"):
        await ch.emit("log", f"Bijlage ontvangen: {state['doc_name']}")
    await ch.step_done("Opdracht is duidelijk")
    return {"revisions": 0}


async def read_document(state: State, config: RunnableConfig) -> State:
    ch, _ = _ctx(config)
    name, data = config["configurable"]["upload"]
    await ch.step("document", f"Document lezen: {name}")
    await ch.emit("log", "Document omzetten met Docling (tekst, tabellen en opmaak herkennen)…")
    try:
        text = await document_to_text(name, data)
    except Exception as e:  # noqa: BLE001
        await ch.emit("warn", f"Kon het document niet lezen: {e}")
        await ch.step_done("Document overgeslagen")
        return {"doc_text": ""}
    tables = text.count("\n|---") + text.count("\n| ---")
    await ch.emit("log", f"{len(text.split())} woorden gelezen" + (f", {tables} tabel(len) herkend" if tables else ""))
    await ch.emit("log", "Het originele bestand is direct na het lezen verwijderd.")
    await ch.step_done("Document gelezen")
    return {"doc_text": text}


async def _pages_from_search(state: State, ch: RunChannel) -> list[Page]:
    """The website itself can't be read (blocked, broken TLS, heavy JS): fall back to what search engines show about it."""
    domain = (urlparse(state["website"]).hostname or "").removeprefix("www.")
    if not domain:
        return []
    await ch.emit("log", ch_l(ch, f"Website niet leesbaar — openbare informatie over {domain} zoeken…",
                              f"Website nicht lesbar – öffentliche Informationen über {domain} suchen…"))
    lang = state.get("lang") or "nl"
    name = domain.split(".")[0]
    results = await asyncio.gather(web_search(f"site:{domain}", lang, count=10), web_search(f'"{domain}"', lang, count=10),
                                   web_search(name, lang, count=10))
    seen: set[str] = set()
    pages: list[Page] = []
    for h in [h for r in results for h in r]:
        host = (urlparse(h.url).hostname or "").removeprefix("www.")
        own = host.endswith(domain)
        if h.url in seen or not (own or domain in f"{h.title} {h.snippet}".lower() or name.lower() in host):
            continue
        seen.add(h.url)
        pages.append(Page(url=h.url, title=h.title, text=f"{h.title}\n{h.snippet}" + ("" if own else f"\n(bron: {host})"), links=[]))
        await ch.emit("source", h.title or h.url, url=h.url, words=len(h.snippet.split()))
    if pages:
        await ch.emit("fact", ch_l(ch, f"{len(pages)} zoekresultaten over {domain} gevonden", f"{len(pages)} Suchtreffer zu {domain} gefunden"))
    return pages[:12]


async def _emit_quality(ch: RunChannel, q: dict[str, Any]) -> None:
    detail = ch_l(ch, f"{q['pages']} pagina's, {q['words']} woorden", f"{q['pages']} Seiten, {q['words']} Wörter")
    if q["ok"]:
        await ch.emit("fact", ch_l(ch, f"Informatiescore {q['score']}/100 ({detail}) — genoeg om mee te werken",
                                   f"Informations-Score {q['score']}/100 ({detail}) – genug, um damit zu arbeiten"))
    else:
        await ch.emit("warn", ch_l(ch, f"Informatiescore {q['score']}/100 ({detail}) — te weinig op de website",
                                   f"Informations-Score {q['score']}/100 ({detail}) – zu wenig auf der Website"))


async def research_company(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    await ch.step("company", "Bedrijf onderzoeken")
    if state.get("preloaded") and state.get("profile"):
        cached = config["configurable"].get("pages") or []
        p = state["profile"]
        await ch.emit("log", ch_l(ch, "Bedrijfsprofiel uit stap 1 hergebruikt — niets opnieuw lezen.",
                                  "Unternehmensprofil aus Schritt 1 wiederverwendet – nichts neu lesen."))
        await ch.emit("fact", f"{p.get('bedrijfsnaam')} — {p.get('sector') or ''}" + (f", {p['plaats']}" if p.get("plaats") else ""))
        await ch.step_done(ch_l(ch, f"Profiel van {p.get('bedrijfsnaam')} klaar", f"Profil von {p.get('bedrijfsnaam')} fertig"))
        return {"pages": [{"url": x.url, "title": x.title} for x in cached]}
    await ch.emit("log", f"Website openen: {state['website']}")

    async def on_page(p: Page) -> None:
        await ch.emit("source", p.title or p.url, url=p.url, words=len(p.text.split()))

    async def on_status(msg: str) -> None:
        await ch.emit("log", msg)

    info: dict[str, Any] = {}
    async with Heartbeat(ch):  # a slow site or the browser fallback can take a while
        site_pages = await read_site(state["website"], settings.max_pages, on_page, on_status, info=info, read_pdfs=True)
    config["configurable"].setdefault("pages", []).extend(site_pages)
    pages = site_pages or await _pages_from_search(state, ch)
    lang = state.get("lang") or "nl"
    if not pages:
        await ch.emit("warn", "De website kon niet gelezen worden; ik werk verder met de beschikbare informatie.")
        profile = {"bedrijfsnaam": _company(state), "sector": "onbekend", "prijzen": [], "aanspreekvorm": "u"}
        quality = assess_quality([], profile, info, lang)
        await _emit_quality(ch, quality)
        await ch.step_done("Beperkte bedrijfsinformatie")
        return {"pages": [], "profile": profile, "quality": quality}

    await ch.emit("log", f"{len(pages)} pagina's gelezen — bedrijfsprofiel opstellen…")
    t = time.monotonic()
    try:
        profile = await llm.json(
            P.PROFILE.format(website=state["website"], pages=source("website", pages_digest(pages, 2500, 22000), 22500)),
            max_tokens=900,
            fast=True,
            on_text=Live(lambda m: ch.emit("log", m), {
                "bedrijfsnaam": ch_l(ch, "Bedrijf herkend: {v}", "Unternehmen erkannt: {v}"),
                "omschrijving": ch_l(ch, "Wat ze doen: {v}", "Was sie tun: {v}"),
                "doelgroep": ch_l(ch, "Klanten: {v}", "Kunden: {v}"),
                "toon": ch_l(ch, "Schrijfstijl: {v}", "Schreibstil: {v}"),
            }).on_text,
        )
        log.info("profile LLM %.1fs", time.monotonic() - t)
    except LLMError as e:
        await ch.emit("warn", f"Profiel opstellen lukte niet volledig ({e}).")
        profile = {"bedrijfsnaam": _company(state), "prijzen": []}

    name = profile.get("bedrijfsnaam") or _company(state)
    profile["bedrijfsnaam"] = name
    await ch.emit("fact", f"{name} — {profile.get('sector') or 'sector onbekend'}"
                  + (f", {profile['plaats']}" if profile.get("plaats") else ""))
    if profile.get("diensten"):
        await ch.emit("fact", "Aanbod: " + ", ".join(profile["diensten"][:5]))
    prices = profile.get("prijzen") or []
    await ch.emit("fact", f"{len(prices)} prijs/prijzen gevonden op de website" if prices else "Geen prijzen op de website gevonden")
    if profile.get("toon"):
        await ch.emit("fact", f"Aanspreekvorm: {profile.get('aanspreekvorm', 'u')}")
    quality = assess_quality(site_pages, profile, info, lang)
    await _emit_quality(ch, quality)
    await ch.step_done(f"Profiel van {name} klaar")
    return {
        "quality": quality,
        "pages": [{"url": p.url, "title": p.title} for p in pages],
        "profile": profile,
    }


async def research_competitors(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    await ch.step("competitors", "Concurrenten zoeken")
    p = state.get("profile") or {}
    queries = [q for q in (p.get("zoektermen_concurrenten") or []) if isinstance(q, str)][:3]
    if not queries and p.get("sector"):
        queries = [f"{p['sector']} {p.get('plaats') or ''}".strip()]
    for q in queries:
        await ch.emit("log", f"Zoeken: “{q}”")
    hits = await find_competitors(queries, state["website"]) if queries else []
    if not hits:
        await ch.emit("warn", "Geen concurrenten gevonden via zoeken.")
        await ch.step_done("Geen concurrenten gevonden")
        return {"competitors": []}

    async def read_one(h) -> dict[str, str]:
        pages = await read_site(h.url, max_pages=1, budget_s=12)
        await ch.emit("source", h.title or h.url, url=h.url, words=sum(len(x.text.split()) for x in pages))
        return {"naam": h.title, "url": h.url, "snippet": h.snippet, "tekst": pages_digest(pages, 2500, 2500)}

    comps = await asyncio.gather(*(read_one(h) for h in hits[:4]))
    await ch.step_done(f"{len(comps)} concurrenten bekeken")
    return {"competitors": list(comps)}


async def fetch_reviews(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    await ch.step("reviews", "Reviews verzamelen")
    pasted = "\n\n".join(x for x in (state.get("user_text"), state.get("doc_text")) if x).strip()
    reviews: list[dict[str, Any]] = []
    place: dict[str, Any] = {}

    if len(pasted) > 80:
        await ch.emit("log", "Geplakte reviews uit elkaar halen…")
        try:
            data = await llm.json(
                "Haal alle afzonderlijke klantreviews uit de tekst hieronder. Neem de tekst letterlijk over.\n\n"
                + source("geplakte reviews", pasted, 14000)
                + '\n\nGeef JSON: {"reviews": [{"auteur": str | null, "sterren": number | null, "tekst": str, "wanneer": str | null}]}',
                max_tokens=2500,
                fast=True,
            )
        except LLMError as e:
            raise UserFacingError(f"De geplakte reviews konden niet gelezen worden ({e}).") from e
        for r in (data.get("reviews") or [])[:25]:
            if not str(r.get("tekst") or "").strip():
                continue
            stars = int(_num(r.get("sterren"), 0)) or None
            reviews.append({"author": r.get("auteur") or "Klant", "rating": stars if stars and 1 <= stars <= 5 else None,
                            "text": str(r["tekst"]).strip(), "when": r.get("wanneer") or ""})
        place = {"name": _company(state), "source": "geplakt"}
    else:
        p = state.get("profile") or {}
        query = " ".join(x for x in (p.get("bedrijfsnaam") or _company(state), p.get("plaats") or "") if x)
        await ch.emit("log", f"Zoeken op Google Maps: “{query}”")
        found = await find_place_reviews(query, state["website"])
        if found:
            place = {"name": found.name, "address": found.address, "rating": found.rating, "total": found.total,
                     "maps_url": found.maps_url, "source": "google"}
            reviews = [{"author": r.author, "rating": r.rating, "text": r.text, "when": r.when} for r in found.reviews if r.text]
            score = f"{found.rating:.1f}".replace(".", ",") if found.rating else "?"
            await ch.emit("source", f"Google: {found.name} — {score} ★ ({found.total or 0} reviews)", url=found.maps_url or "")
            if found.total and found.total > len(reviews):
                await ch.emit("log", f"Google geeft via de openbare API de {len(reviews)} meest relevante reviews; "
                              "met toegang tot jouw Bedrijfsprofiel leest Sanne ze allemaal.")

    if not reviews:
        raise UserFacingError(
            "Ik kon geen reviews vinden. Plak een paar reviews (kopiëren uit Google Maps mag gewoon) in het tekstvak en probeer het opnieuw."
        )
    rated = [r["rating"] for r in reviews if r.get("rating")]
    avg = sum(rated) / len(rated) if rated else None
    await ch.emit("fact", f"{len(reviews)} reviews gelezen" + (f" · gemiddeld {avg:.1f} ★".replace(".", ",") if avg else ""))
    low = sum(1 for x in rated if x <= 2)
    if low:
        await ch.emit("fact", f"{low} review(s) met 1-2 sterren — die pak ik als eerste op")
    await ch.step_done("Reviews verzameld")
    return {"reviews": reviews, "place": place}


async def site_review(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    c = config["configurable"]
    ctx = Ctx(ch=ch, llm=llm, state=dict(state), pages=c.get("pages") or [], run_id=c.get("run_id") or "run")
    return {"job_result": await site_review_job(ctx)}


async def job(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    c = config["configurable"]
    ctx = Ctx(ch=ch, llm=llm, state=dict(state), pages=c.get("pages") or [], run_id=c.get("run_id") or "run")
    out = await JOBS[state["task"]](ctx)
    if state["task"] == "profile":
        PROFILES.put(ctx.run_id, state["website"], state.get("profile") or {}, ctx.pages, state.get("quality"))
    return {"job_result": out}


async def fetch_opportunities(state: State, config: RunnableConfig) -> State:
    ch, _ = _ctx(config)
    await ch.step("sources", "Bronnen doorzoeken")
    a = state.get("analysis") or {}
    p = state.get("profile") or {}
    keywords = [k for k in (a.get("zoektermen") or []) if isinstance(k, str) and k.strip()][:6]
    if not keywords:
        keywords = [x for x in (p.get("diensten") or [])[:4] if isinstance(x, str)] or [p.get("sector") or ""]
    cpvs = [re.sub(r"\D", "", str(c))[:8] for c in (a.get("cpv") or [])]

    async def on_log(msg: str) -> None:
        await ch.emit("log", msg)

    items, stats = await gather_opportunities(
        lang=state.get("lang") or "nl", keywords=keywords, cpvs=cpvs,
        web_queries=[q for q in a.get("web_zoekopdrachten") or [] if isinstance(q, str)],
        news_queries=[q for q in a.get("nieuws_zoekopdrachten") or [] if isinstance(q, str)],
        on_log=on_log,
    )
    tenders = [o for o in items if o.source in ("TenderNed", "TED")]
    for o in sorted(tenders, key=lambda o: o.days_left() if o.days_left() is not None else 999)[:4]:
        await ch.emit("source", o.title[:90], url=o.url)
    await ch.step_done(f"{len(items)} kandidaten gevonden")
    return {"opportunities": [o.compact() for o in items], "opp_stats": stats}


async def analyze(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    task = state["task"]
    label = {"inquiry": "Klantvraag analyseren", "quote": "Aanvraag analyseren",
             "document": "Gegevens uit document halen", "research": "Onderzoeksvragen bepalen",
             "reviews": "Reviews analyseren", "opportunities": "Zoekplan maken"}[task]
    await ch.step("analyze", label)
    extra: dict[str, Any] = {}
    if task == "inquiry" and not state.get("user_text") and not state.get("doc_text"):
        try:
            q = await llm.json(
                "Bedenk een realistische, lastige klantvraag die " + _company(state) + " morgen per mail kan krijgen "
                "(over prijs, beschikbaarheid, voorwaarden of een uitzondering), passend bij dit profiel:\n"
                + _profile_json(state) + '\nGeef JSON: {"van": str, "vraag": str}   // vraag: 50-100 woorden, fictieve naam',
                max_tokens=400, temperature=0.8)
            extra["user_text"] = str(q.get("vraag") or "")
            state = {**state, **extra}
            await ch.emit("fact", ch_l(ch, f"Voorbeeldvraag van {q.get('van')}: “{extra['user_text'][:140]}…”",
                                       f"Beispielanfrage von {q.get('van')}: „{extra['user_text'][:140]}…“"))
        except LLMError:
            pass
    try:
        analysis = await llm.json(
            P.ANALYZE[task].format(bedrijf=_company(state),
                                   input=_reviews_block(state) if task == "reviews" else _input_block(state),
                                   profiel=_profile_json(state)),
            max_tokens=1800 if task == "document" else 900,
        )
    except LLMError as e:
        await ch.emit("warn", str(e))
        analysis = {}

    if task == "inquiry":
        for q in (analysis.get("vragen") or [])[:5]:
            await ch.emit("fact", f"Vraag: {q}")
        if analysis.get("emotie"):
            await ch.emit("fact", f"Stemming klant: {analysis['emotie']} · urgentie: {analysis.get('urgentie', 'normaal')}")
    elif task == "quote":
        for item in (analysis.get("gevraagd") or [])[:6]:
            qty = f"{item.get('aantal')} {item.get('eenheid') or ''} " if item.get("aantal") else ""
            await ch.emit("fact", f"Gevraagd: {qty}{item.get('omschrijving')}")
    elif task == "opportunities":
        await ch.emit("fact", "Zoektermen: " + ", ".join(analysis.get("zoektermen") or []))
        if analysis.get("cpv"):
            await ch.emit("fact", "CPV-codes: " + ", ".join(analysis["cpv"]))
        await ch.emit("fact", f"Regio: {analysis.get('regio') or '—'} · ideale klant: {analysis.get('ideale_klant') or '—'}")
    elif task == "reviews":
        per = analysis.get("per_review") or []
        pos = sum(1 for x in per if x.get("sentiment") == "positief")
        neg = sum(1 for x in per if x.get("sentiment") == "negatief")
        await ch.emit("fact", f"Sentiment: {pos} positief · {len(per) - pos - neg} neutraal · {neg} negatief")
        for t in (analysis.get("sterke_punten") or [])[:2]:
            await ch.emit("fact", f"Klanten waarderen: {t.get('thema')}")
        for t in (analysis.get("verbeterpunten") or [])[:2]:
            await ch.emit("fact", f"Verbeterpunt: {t.get('thema')}")
    elif task == "document":
        await ch.emit("fact", f"Documenttype: {analysis.get('documenttype', 'onbekend')}")
        n = sum(len(analysis.get(k) or []) for k in ("velden", "datums", "regels", "bedragen", "partijen"))
        await ch.emit("fact", f"{n} gegevens gestructureerd vastgelegd")
    else:
        for q in (analysis.get("vragen") or [])[:4]:
            await ch.emit("fact", f"Onderzoeksvraag: {q}")
    for m in (analysis.get("ontbrekende_info") or [])[:3]:
        await ch.emit("log", f"Ontbreekt nog: {m}")
    await ch.step_done("Zoekplan klaar" if task == "opportunities" else "Analyse klaar")
    return {"analysis": analysis, **extra}


async def execute(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    task = state["task"]
    revising = state.get("revisions", 0) > 0
    label = {"inquiry": "Antwoord schrijven", "quote": "Offerte opstellen",
             "document": "Verwerkingsrapport maken", "research": "Rapport schrijven",
             "reviews": "Antwoorden schrijven", "opportunities": "Kansen beoordelen"}[task]
    await ch.step("execute", ("Verbeteren: " if revising else "") + label)
    p = state.get("profile") or {}
    fb = ""
    if revising and (state.get("review") or {}).get("verbeteropdracht"):
        fb = "\nFeedback van de kwaliteitscontrole, verwerk dit:\n" + state["review"]["verbeteropdracht"] + "\n"
    common = dict(
        bedrijf=_company(state),
        profiel=_profile_json(state),
        analyse=json.dumps(state.get("analysis") or {}, ensure_ascii=False)[:4000],
        input=_input_block(state),
        aanspreekvorm=p.get("aanspreekvorm") or "u",
        toon=p.get("toon") or "zakelijk en vriendelijk",
        feedback=fb,
    )

    if task == "inquiry":
        await ch.emit("log", f"Schrijven in de stijl van {common['bedrijf']} ({common['aanspreekvorm']}-vorm)…")
        draft = await llm.json(P.INQUIRY.format(**common), max_tokens=1200, temperature=0.4)
    elif task == "quote":
        await ch.emit("log", "Prijzen koppelen aan de gevraagde onderdelen…")
        draft = await llm.json(P.QUOTE.format(**common), max_tokens=1600)
        draft = compute_quote(draft, VAT_BY_LANG.get(state.get("lang") or "nl", VAT))
        n_site = sum(r["prijsbron"] == "website" for r in draft["regels"])
        await ch.emit("fact", f"{len(draft['regels'])} offerteregels · {n_site} met prijs van de website")
        await ch.emit("fact", f"Totaal {eur(draft['totaal_incl'], state.get('lang') or 'nl')} incl. btw (berekend, niet geschat)")
    elif task == "opportunities":
        cands = state.get("opportunities") or []
        draft = {"kansen": [], "samenvatting": "", "outreach": None}
        if cands:
            await ch.emit("log", f"{len(cands)} kandidaten beoordelen op vakgebied, regio en deadline…")
            a = state.get("analysis") or {}
            # tenders first, then web; keep the prompt small
            ordered = sorted(cands, key=lambda c: (c["source"] not in ("TenderNed", "TED"), c.get("days_left") is None))[:70]
            slim = [{k: c.get(k) for k in ("id", "source", "title", "buyer", "place", "deadline", "days_left", "kind", "summary")}
                    for c in ordered]
            draft = await llm.json(
                P.RANK_OPPORTUNITIES.format(
                    bedrijf=common["bedrijf"], diensten=a.get("diensten_samengevat") or "", regio=a.get("regio") or "",
                    klant=a.get("ideale_klant") or "", vandaag=date.today().isoformat(),
                    kandidaten=source("kandidaten", json.dumps(slim, ensure_ascii=False), 30000),
                    aanspreekvorm=common["aanspreekvorm"],
                ),
                max_tokens=3000,
            )
            known = {c["id"] for c in cands}
            draft["kansen"] = [k for k in draft.get("kansen") or [] if k.get("id") in known][:12]
            if draft.get("outreach") and draft["outreach"].get("id") not in known:
                draft["outreach"] = None
        n = len(draft["kansen"])
        await ch.emit("fact", f"{n} passende kansen" if n else "Geen passende kansen gevonden")
        if n:
            best = next((c for c in cands if c["id"] == draft["kansen"][0]["id"]), None)
            if best:
                await ch.emit("fact", f"Beste match ({int(_num(draft['kansen'][0].get('score'), 0))}%): {best['title'][:90]}")
    elif task == "reviews":
        await ch.emit("log", f"Per review een persoonlijk antwoord schrijven in de stijl van {common['bedrijf']}…")
        draft = await llm.json(
            P.REVIEW_REPLIES.format(**{**common, "input": _reviews_block(state)}),
            max_tokens=2200,
            temperature=0.5,
        )
        await ch.emit("fact", f"{len(draft.get('antwoorden') or [])} conceptantwoorden klaar")
    elif task == "document":
        await ch.emit("log", "Gegevens ordenen in een overzicht en vervolgacties…")
        draft = {"analysis": state.get("analysis") or {}}
    else:
        comps = state.get("competitors") or []
        cdigest = "\n\n".join(source(c["url"], f"{c['naam']}\n{c['snippet']}\n{c['tekst']}", 2600) for c in comps) or "(geen gevonden)"
        a = state.get("analysis") or {}
        await ch.emit("log", "Rapport opbouwen: positionering, vergelijking, kansen…")
        prompt = P.RESEARCH.format(
            bedrijf=common["bedrijf"], profiel=common["profiel"], focus=a.get("focus") or "algemeen",
            vragen="; ".join(a.get("vragen") or []), concurrenten=cdigest, feedback=fb,
        )
        if state.get("lang") == "de":
            for nl_h, de_h in (("## Samenvatting", "## Zusammenfassung"), ("## Zo presenteert", "## So präsentiert sich"),
                               ("zich\n", "\n"), ("## Concurrentievergelijking", "## Wettbewerbsvergleich"),
                               ("Bedrijf | Aanbod | Opvallend | Prijsindicatie", "Unternehmen | Angebot | Auffällig | Preisniveau"),
                               ("## Kansen", "## Chancen"),
                               ("## Drie taken die een digitale medewerker morgen kan overnemen",
                                "## Drei Aufgaben, die ein digitaler Mitarbeiter morgen übernehmen kann")):
                prompt = prompt.replace(nl_h, de_h)
        md = await llm.chat(prompt, max_tokens=1800)
        draft = {"markdown": md}

    await ch.step_done("Concept klaar")
    return {"draft": draft}


async def review(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    await ch.step("review", "Kwaliteitscontrole")
    await ch.emit("log", "Resultaat naast de bronnen leggen: klopt alles, mist er iets?")
    rendered = render(state)["markdown"]
    try:
        rv = await llm.json(
            P.REVIEW.format(
                taak=_task_label(state), bedrijf=_company(state), profiel=_profile_json(state),
                input=(_reviews_block(state) if state["task"] == "reviews" else _input_block(state))[:6000],
                resultaat=rendered[:6000],
            ),
            max_tokens=600,
            fast=True,
        )
    except LLMError:
        rv = {"score": 7, "problemen": []}
    score = int(_num(rv.get("score"), 7))
    for g in (rv.get("goed") or [])[:2]:
        await ch.emit("fact", g)
    for prob in (rv.get("problemen") or [])[:3]:
        await ch.emit("log", f"Aandachtspunt: {prob}")
    needs_fix = score < 7 and state.get("revisions", 0) < 1 and state["task"] != "document"
    await ch.step_done(f"Score {score}/10" + (" — ik verbeter het nog één keer" if needs_fix else " — goedgekeurd"))
    return {"review": {**rv, "score": score}, "revisions": state.get("revisions", 0) + (1 if needs_fix else 0),
            "revise": needs_fix}


def after_review(state: State) -> str:
    return "execute" if state.get("revise") else "finalize"


async def finalize(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    jr = state.get("job_result")
    if jr and (state["task"] == "profile" or jr.get("no_roi")):
        await ch.emit("result", jr["result"]["title"], result=jr["result"])
        return {"result": jr["result"]}
    await ch.step("finalize", "Opleveren & besparing berekenen")
    result = jr["result"] if jr else render(state)
    p = state.get("profile") or {}
    a = state.get("analysis") or {}
    try:
        est = await llm.json(
            P.ROI.format(
                bedrijf=_company(state), sector=p.get("sector") or "mkb", taak=_task_label(state),
                samenvatting=(jr or {}).get("summary") or a.get("samenvatting") or a.get("focus") or result["title"],
            ),
            max_tokens=250,
            fast=True,
        )
    except LLMError:
        est = {}
    defaults = ({"inquiry": (15, 120), "quote": (45, 20), "document": (20, 80), "research": (240, 2),
                 "reviews": (8, 30), "opportunities": (180, 4)}.get(state["task"])
                or tuple((jr or {}).get("roi") or (60, 10)))
    minutes = int(min(max(_num(est.get("handmatig_minuten"), defaults[0]), 3), 480))
    per_month = int(min(max(_num(est.get("aantal_per_maand"), defaults[1]), 1), 2000))
    roi = {
        "task": state["task"],
        "task_label": _task_label(state),
        "manual_minutes": minutes,
        "per_month": per_month,
        "agent_seconds": round(ch_seconds(ch)),
        "explanation": est.get("uitleg") or "",
        "hourly_rate": 45,
    }
    await ch.emit("fact", f"Handmatig kost dit ca. {minutes} min; ik deed het in {roi['agent_seconds']} sec")
    await ch.emit("result", result["title"], result=result)
    await ch.emit("roi", "Besparing", roi=roi)
    await ch.step_done("Klaar")
    return {"result": result, "roi": roi}


def _task_label(state: State) -> str:
    from .catalog import BY_ID
    t = state["task"]
    if t in BY_ID:
        return BY_ID[t]["title"][1 if state.get("lang") == "de" else 0]
    return TASK_LABELS_I18N.get(state.get("lang") or "nl", P.TASK_LABELS).get(t, t)


def ch_seconds(ch: RunChannel) -> float:
    return time.monotonic() - ch.started


# ------------------------------------------------------------------ deterministic parts
def compute_quote(draft: dict[str, Any], vat_rate: float = VAT) -> dict[str, Any]:
    rows = []
    for r in draft.get("regels") or []:
        qty = _num(r.get("aantal"), 1) or 1
        unit = _num(r.get("prijs_per_eenheid"), 0)
        rows.append({
            "omschrijving": str(r.get("omschrijving") or "").strip() or "Onderdeel",
            "aantal": qty,
            "eenheid": r.get("eenheid") or "st",
            "prijs_per_eenheid": round(unit, 2),
            "totaal": round(qty * unit, 2),
            "prijsbron": "website" if r.get("prijsbron") == "website" else "indicatief",
        })
    subtotal = round(sum(r["totaal"] for r in rows), 2)
    vat = round(subtotal * vat_rate, 2)
    return {**draft, "regels": rows, "subtotaal": subtotal, "btw": vat, "btw_pct": round(vat_rate * 100),
            "totaal_incl": round(subtotal + vat, 2)}


def _fmt_qty(q: float) -> str:
    return str(int(q)) if float(q).is_integer() else f"{q:.2f}".replace(".", ",")


def render(state: State) -> dict[str, Any]:
    """Turn the draft into the deliverable the visitor sees (Markdown) plus structured data."""
    task = state["task"]
    d = state.get("draft") or {}
    company = _company(state)
    t = lambda k, **kw: _t(state, k, **kw)  # noqa: E731
    lang = state.get("lang") or "nl"
    money = lambda v: eur(v, lang)  # noqa: E731

    if task == "inquiry":
        notes = d.get("interne_notities") or []
        md = f"**{t('subject')}:** {d.get('onderwerp', '')}\n\n{d.get('antwoord', '')}"
        if notes:
            md += f"\n\n---\n\n#### {t('internal_notes')}\n" + "\n".join(f"- {n}" for n in notes)
        return {"kind": "email", "title": t("reply_for", c=company), "markdown": md,
                "copy_text": f"{t('subject')}: {d.get('onderwerp', '')}\n\n{d.get('antwoord', '')}", "data": d}

    if task == "quote":
        lines = [f"| {t('desc')} | {t('qty')} | {t('unit_price')} | {t('total')} |", "|---|---:|---:|---:|"]
        for r in d.get("regels") or []:
            mark = "" if r["prijsbron"] == "website" else " *"
            lines.append(f"| {_cell(r['omschrijving'])}{mark} | {_fmt_qty(r['aantal'])} {_cell(r['eenheid'])} | "
                         f"{money(r['prijs_per_eenheid'])} | {money(r['totaal'])} |")
        lines += [f"| **{t('subtotal')}** | | | **{money(d.get('subtotaal', 0))}** |",
                  f"| {t('vat', p=d.get('btw_pct', 21))} | | | {money(d.get('btw', 0))} |",
                  f"| **{t('total_incl')}** | | | **{money(d.get('totaal_incl', 0))}** |"]
        md = f"## {d.get('titel') or t('quote')}\n\n{d.get('inleiding', '')}\n\n" + "\n".join(lines)
        if any(r["prijsbron"] != "website" for r in d.get("regels") or []):
            md += f"\n\n\\* *{t('indicative')}*"
        if d.get("voorwaarden"):
            md += f"\n\n#### {t('terms')}\n" + "\n".join(f"- {v}" for v in d["voorwaarden"])
        md += "\n\n" + t("valid", d=int(_num(d.get("geldigheid_dagen"), 30)))
        if d.get("afsluiting"):
            md += f"\n\n{d['afsluiting']}"
        if d.get("aannames"):
            md += f"\n\n---\n\n#### {t('assumptions')}\n" + "\n".join(f"- {v}" for v in d["aannames"])
        return {"kind": "quote", "title": d.get("titel") or t("quote_for", c=company), "markdown": md, "data": d}

    if task == "reviews":
        return render_reviews(state, company)

    if task == "opportunities":
        return render_opportunities(state, company)

    if task == "document":
        a = d.get("analysis") or state.get("analysis") or {}
        dtype = str(a.get("documenttype") or t("document")).capitalize()
        out = [f"## {dtype}: {t('overview')}", "", a.get("samenvatting", "")]

        def table(title: str, rows: list[dict[str, Any]], cols: list[tuple[str, str]]) -> None:
            if not rows:
                return
            out.extend(["", f"#### {title}", "| " + " | ".join(c[1] for c in cols) + " |",
                        "|" + "---|" * len(cols)])
            for r in rows[:40]:
                out.append("| " + " | ".join(_cell(r.get(c[0])) for c in cols) + " |")

        table(t("key_data"), a.get("velden") or [], [("veld", t("field")), ("waarde", t("value"))])
        table(t("parties"), a.get("partijen") or [], [("rol", t("role")), ("naam", t("name"))])
        table(t("dates"), a.get("datums") or [], [("omschrijving", t("desc")), ("datum", t("date"))])
        table(t("lines"), a.get("regels") or [], [("omschrijving", t("desc")), ("aantal", t("qty")),
                                                  ("prijs", t("price")), ("totaal", t("total"))])
        table(t("amounts"), a.get("bedragen") or [], [("omschrijving", t("desc")), ("bedrag", t("amount"))])
        if a.get("actiepunten"):
            out += ["", f"#### {t('todo')}", *[f"- {x}" for x in a["actiepunten"]]]
        if a.get("aandachtspunten"):
            out += ["", f"#### {t('attention')}", *[f"- {x}" for x in a["aandachtspunten"]]]
        return {"kind": "extraction", "title": f"{dtype} {t('processed')}", "markdown": "\n".join(out), "data": a}

    return {"kind": "report", "title": t("research", c=company),
            "markdown": d.get("markdown", ""), "data": {"competitors": [
                {"naam": c["naam"], "url": c["url"]} for c in state.get("competitors") or []]}}


def _stars(n: Any) -> str:
    k = int(n) if isinstance(n, (int, float)) and 1 <= n <= 5 else 0
    return "★" * k + "☆" * (5 - k) if k else "–"


def render_reviews(state: State, company: str) -> dict[str, Any]:
    reviews = state.get("reviews") or []
    a = state.get("analysis") or {}
    place = state.get("place") or {}
    replies = {int(_num(x.get("nr"), 0)): str(x.get("antwoord") or "").strip()
               for x in (state.get("draft") or {}).get("antwoorden") or []}
    per = {int(_num(x.get("nr"), 0)): x for x in a.get("per_review") or []}

    rated = [r["rating"] for r in reviews if r.get("rating")]
    avg = sum(rated) / len(rated) if rated else None
    dist = {k: sum(1 for x in rated if x == k) for k in range(5, 0, -1)}
    t = lambda k, **kw: _t(state, k, **kw)  # noqa: E731
    out = [f"## {t('reviews_of', c=place.get('name') or company)}", ""]
    if place.get("source") == "google" and place.get("rating"):
        out.append(t("google_score", r=f"{place['rating']:.1f}".replace(".", ","), t=place.get("total") or "?", n=len(reviews)))
    elif avg:
        out.append(t("avg", n=len(reviews), a=f"{avg:.1f}".replace(".", ",")))
    out += ["", a.get("samenvatting", "")]
    if rated:
        out += ["", f"| {t('stars')} | {t('count')} |", "|---|---:|"] + [f"| {_stars(k)} | {v} |" for k, v in dist.items() if v]

    def themes(title: str, rows: list[dict[str, Any]]) -> None:
        if rows:
            out.extend(["", f"#### {title}", f"| {t('theme')} | {t('how_often')} | {t('says')} |", "|---|---:|---|"])
            out.extend(f"| {_cell(t.get('thema'))} | {_cell(t.get('aantal'))} | {_cell(t.get('citaat'))} |" for t in rows[:6])

    themes(t("happy"), a.get("sterke_punten") or [])
    themes(t("better"), a.get("verbeterpunten") or [])
    if a.get("acties"):
        out += ["", f"#### {t('do')}", *[f"- {x}" for x in a["acties"]]]

    order = {"hoog": 0, "normaal": 1, "laag": 2}
    idx = sorted(range(1, len(reviews) + 1),
                 key=lambda i: (order.get((per.get(i) or {}).get("prioriteit", "normaal"), 1), reviews[i - 1].get("rating") or 3))
    out += ["", "---", "", f"## {t('drafts')}", t("drafts_sub")]
    copy = []
    for i in idx:
        r = reviews[i - 1]
        prio = (per.get(i) or {}).get("prioriteit")
        head = f"#### {_stars(r.get('rating'))}  {r.get('author') or t('customer')}" + (f" · {r['when']}" if r.get("when") else "")
        if prio == "hoog":
            head += f" · {t('urgent')}"
        quote = " ".join(r.get("text", "").split())
        quote = quote if len(quote) <= 420 else quote[:417] + "…"
        reply = replies.get(i, t("no_answer"))
        out += ["", head, f"> {quote}", "", f"**{t('answer')}:** {reply}"]
        copy.append(f"{r.get('author') or t('customer')} ({_stars(r.get('rating'))}):\n{reply}")
    if place.get("maps_url"):
        out += ["", f"[{t('maps')}]({place['maps_url']})"]
    return {"kind": "reviews", "title": t("reviews_title", n=len(replies)),
            "markdown": "\n".join(out), "copy_text": "\n\n".join(copy),
            "data": {"place": place, "analysis": a, "replies": replies}}


def render_opportunities(state: State, company: str) -> dict[str, Any]:
    t = lambda k, **kw: _t(state, k, **kw)  # noqa: E731
    d = state.get("draft") or {}
    by_id = {c["id"]: c for c in state.get("opportunities") or []}
    st = state.get("opp_stats") or {}
    picks = [(k, by_id[k["id"]]) for k in d.get("kansen") or [] if k.get("id") in by_id]
    tenders = [(k, c) for k, c in picks if c["source"] in ("TenderNed", "TED")]
    others = [(k, c) for k, c in picks if c["source"] not in ("TenderNed", "TED")]

    out = [f"## {t('opp_title', n=len(picks), c=company)}", "", d.get("samenvatting") or "", "",
           "*" + t("opp_searched", tn=st.get("tenderned_total", 0), ted=st.get("ted_total", 0),
                   web=st.get("web", 0), cand=len(by_id), n=len(picks)) + "*"]

    def block(k: dict[str, Any], c: dict[str, Any]) -> list[str]:
        meta = []
        if c.get("buyer"):
            meta.append(f"**{c['buyer']}**")
        if c.get("place"):
            meta.append(c["place"])
        if c.get("deadline"):
            dl = c.get("days_left")
            meta.append(t("opp_deadline", d=c["deadline"]) + (f" ({t('opp_days', n=dl)})" if dl is not None else ""))
        meta.append(f"{c['source']}" + (f" · {c['kind']}" if c.get("kind") and c["source"] != "Web" else ""))
        meta.append(t("opp_match", s=int(_num(k.get("score"), 0))))
        lines = ["", f"#### [{_cell(c['title'])}]({c['url']})", " · ".join(meta), ""]
        if k.get("waarom"):
            lines.append(f"**{t('opp_why')}:** {k['waarom']}")
            lines.append("")
        if k.get("actie"):
            lines.append(f"**{t('opp_next')}:** {k['actie']}")
        return lines

    if tenders:
        out += ["", f"### {t('opp_tenders')}"]
        for k, c in tenders:
            out += block(k, c)
    if others:
        out += ["", f"### {t('opp_projects')}"]
        for k, c in others:
            out += block(k, c)
    if not picks:
        out += ["", t("opp_none")]
    o = d.get("outreach")
    if o and o.get("email") and o.get("id") in by_id:
        out += ["", "---", "", f"### {t('opp_first_mail', c=by_id[o['id']]['title'][:80])}",
                f"**{t('subject')}:** {o.get('onderwerp', '')}", "", o["email"]]
    copy = "\n\n".join(f"{c['title']}\n{c['url']}\n{k.get('actie', '')}" for k, c in picks)
    return {"kind": "opportunities", "title": t("opp_result_title", n=len(picks)),
            "markdown": "\n".join(out), "copy_text": copy, "data": {"picks": [c for _, c in picks], "stats": st}}


# ------------------------------------------------------------------ wiring
def route_after_intake(state: State) -> str:
    return "read_document" if state.get("has_upload") else "research_company"


# demos that only make sense with a decent picture of the company (the others work on the visitor's own input)
GATED = (set(JOBS) - {"profile"}) | {"opportunities"}


def route_after_company(state: State) -> str:
    if state["task"] in GATED and not (state.get("quality") or {}).get("ok", True):
        return "site_review"
    if state["task"] in JOBS:
        return "job"
    return {"research": "research_competitors", "reviews": "fetch_reviews"}.get(state["task"], "analyze")


def route_after_analyze(state: State) -> str:
    return "fetch_opportunities" if state["task"] == "opportunities" else "execute"


def route_after_execute(state: State) -> str:
    # ranking is already a judgement step; a second review would only add waiting time
    return "finalize" if state["task"] == "opportunities" else "review"


def build_graph():
    g = StateGraph(State)
    g.add_node("intake", intake)
    g.add_node("read_document", read_document)
    g.add_node("site_review", site_review)
    g.add_node("research_company", research_company)
    g.add_node("research_competitors", research_competitors)
    g.add_node("fetch_reviews", fetch_reviews)
    g.add_node("fetch_opportunities", fetch_opportunities)
    g.add_node("job", job)
    g.add_node("analyze", analyze)
    g.add_node("execute", execute)
    g.add_node("review", review)
    g.add_node("finalize", finalize)

    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", route_after_intake, ["read_document", "research_company"])
    g.add_edge("read_document", "research_company")
    g.add_conditional_edges("research_company", route_after_company,
                            ["research_competitors", "fetch_reviews", "analyze", "job", "site_review"])
    g.add_edge("job", "finalize")
    g.add_edge("site_review", "finalize")
    g.add_edge("research_competitors", "analyze")
    g.add_edge("fetch_reviews", "analyze")
    g.add_conditional_edges("analyze", route_after_analyze, ["fetch_opportunities", "execute"])
    g.add_edge("fetch_opportunities", "execute")
    g.add_conditional_edges("execute", route_after_execute, ["review", "finalize"])
    g.add_conditional_edges("review", after_review, ["execute", "finalize"])
    g.add_edge("finalize", END)
    return g.compile()
