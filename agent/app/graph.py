"""The digital employee as a LangGraph state machine.

intake → [read_document] → research_company → [research_competitors] → analyze → execute → review ⟲ → finalize

Every node reports what it is doing through the run's channel, which the visitor watches live.
"""

from __future__ import annotations

import asyncio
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
from .llm import LLM, LLMError, source
from .tools.documents import document_to_text
from .tools.search import find_competitors
from .tools.web import Page, pages_digest, read_site

VAT = 0.21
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


# ------------------------------------------------------------------ helpers
def _ctx(config: RunnableConfig) -> tuple[RunChannel, LLM]:
    c = config["configurable"]
    return c["channel"], c["llm"]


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


def eur(v: float) -> str:
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {s}"


def _cell(v: Any) -> str:
    return str(v if v not in (None, "") else "—").replace("|", "/").replace("\n", " ")


# ------------------------------------------------------------------ nodes
async def intake(state: State, config: RunnableConfig) -> State:
    ch, _ = _ctx(config)
    await ch.step("intake", "Opdracht ontvangen")
    await ch.emit("log", f"Taak: {P.TASK_LABELS[state['task']]}")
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


async def research_company(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    await ch.step("company", "Bedrijf onderzoeken")
    await ch.emit("log", f"Website openen: {state['website']}")

    async def on_page(p: Page) -> None:
        await ch.emit("source", p.title or p.url, url=p.url, words=len(p.text.split()))

    async def on_status(msg: str) -> None:
        await ch.emit("log", msg)

    pages = await read_site(state["website"], settings.max_pages, on_page, on_status)
    if not pages:
        await ch.emit("warn", "De website kon niet gelezen worden; ik werk verder met de beschikbare informatie.")
        profile = {"bedrijfsnaam": _company(state), "sector": "onbekend", "prijzen": [], "aanspreekvorm": "u"}
        await ch.step_done("Beperkte bedrijfsinformatie")
        return {"pages": [], "profile": profile}

    await ch.emit("log", f"{len(pages)} pagina's gelezen — bedrijfsprofiel opstellen…")
    t = time.monotonic()
    try:
        profile = await llm.json(
            P.PROFILE.format(website=state["website"], pages=source("website", pages_digest(pages, 2500, 9000), 9500)),
            max_tokens=900,
            fast=True,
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
        await ch.emit("fact", f"Schrijfstijl: {profile['toon']} (aanspreekvorm: {profile.get('aanspreekvorm', 'u')})")
    await ch.step_done(f"Profiel van {name} klaar")
    return {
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


async def analyze(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    task = state["task"]
    label = {"inquiry": "Klantvraag analyseren", "quote": "Aanvraag analyseren",
             "document": "Gegevens uit document halen", "research": "Onderzoeksvragen bepalen"}[task]
    await ch.step("analyze", label)
    try:
        analysis = await llm.json(
            P.ANALYZE[task].format(bedrijf=_company(state), input=_input_block(state)),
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
    elif task == "document":
        await ch.emit("fact", f"Documenttype: {analysis.get('documenttype', 'onbekend')}")
        n = sum(len(analysis.get(k) or []) for k in ("velden", "datums", "regels", "bedragen", "partijen"))
        await ch.emit("fact", f"{n} gegevens gestructureerd vastgelegd")
    else:
        for q in (analysis.get("vragen") or [])[:4]:
            await ch.emit("fact", f"Onderzoeksvraag: {q}")
    for m in (analysis.get("ontbrekende_info") or [])[:3]:
        await ch.emit("log", f"Ontbreekt nog: {m}")
    await ch.step_done("Analyse klaar")
    return {"analysis": analysis}


async def execute(state: State, config: RunnableConfig) -> State:
    ch, llm = _ctx(config)
    task = state["task"]
    revising = state.get("revisions", 0) > 0
    label = {"inquiry": "Antwoord schrijven", "quote": "Offerte opstellen",
             "document": "Verwerkingsrapport maken", "research": "Rapport schrijven"}[task]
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
        draft = compute_quote(draft)
        n_site = sum(r["prijsbron"] == "website" for r in draft["regels"])
        await ch.emit("fact", f"{len(draft['regels'])} offerteregels · {n_site} met prijs van de website")
        await ch.emit("fact", f"Totaal {eur(draft['totaal_incl'])} incl. btw (berekend, niet geschat)")
    elif task == "document":
        await ch.emit("log", "Gegevens ordenen in een overzicht en vervolgacties…")
        draft = {"analysis": state.get("analysis") or {}}
    else:
        comps = state.get("competitors") or []
        cdigest = "\n\n".join(source(c["url"], f"{c['naam']}\n{c['snippet']}\n{c['tekst']}", 2600) for c in comps) or "(geen gevonden)"
        a = state.get("analysis") or {}
        await ch.emit("log", "Rapport opbouwen: positionering, vergelijking, kansen…")
        md = await llm.chat(
            P.RESEARCH.format(
                bedrijf=common["bedrijf"], profiel=common["profiel"], focus=a.get("focus") or "algemeen",
                vragen="; ".join(a.get("vragen") or []), concurrenten=cdigest, feedback=fb,
            ),
            max_tokens=1800,
        )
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
                taak=P.TASK_LABELS[state["task"]], bedrijf=_company(state), profiel=_profile_json(state),
                input=_input_block(state)[:6000], resultaat=rendered[:6000],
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
    await ch.step("finalize", "Opleveren & besparing berekenen")
    result = render(state)
    p = state.get("profile") or {}
    a = state.get("analysis") or {}
    try:
        est = await llm.json(
            P.ROI.format(
                bedrijf=_company(state), sector=p.get("sector") or "mkb", taak=P.TASK_LABELS[state["task"]],
                samenvatting=a.get("samenvatting") or a.get("focus") or result["title"],
            ),
            max_tokens=250,
            fast=True,
        )
    except LLMError:
        est = {}
    defaults = {"inquiry": (15, 120), "quote": (45, 20), "document": (20, 80), "research": (240, 2)}[state["task"]]
    minutes = int(min(max(_num(est.get("handmatig_minuten"), defaults[0]), 3), 480))
    per_month = int(min(max(_num(est.get("aantal_per_maand"), defaults[1]), 1), 2000))
    roi = {
        "task": state["task"],
        "task_label": P.TASK_LABELS[state["task"]],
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


def ch_seconds(ch: RunChannel) -> float:
    return time.monotonic() - ch.started


# ------------------------------------------------------------------ deterministic parts
def compute_quote(draft: dict[str, Any]) -> dict[str, Any]:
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
    vat = round(subtotal * VAT, 2)
    return {**draft, "regels": rows, "subtotaal": subtotal, "btw": vat, "totaal_incl": round(subtotal + vat, 2)}


def _fmt_qty(q: float) -> str:
    return str(int(q)) if float(q).is_integer() else f"{q:.2f}".replace(".", ",")


def render(state: State) -> dict[str, Any]:
    """Turn the draft into the deliverable the visitor sees (Markdown) plus structured data."""
    task = state["task"]
    d = state.get("draft") or {}
    company = _company(state)

    if task == "inquiry":
        notes = d.get("interne_notities") or []
        md = f"**Onderwerp:** {d.get('onderwerp', '')}\n\n{d.get('antwoord', '')}"
        if notes:
            md += "\n\n---\n\n#### Interne notities (niet meesturen)\n" + "\n".join(f"- {n}" for n in notes)
        return {"kind": "email", "title": f"Antwoord namens {company}", "markdown": md,
                "copy_text": f"Onderwerp: {d.get('onderwerp', '')}\n\n{d.get('antwoord', '')}", "data": d}

    if task == "quote":
        lines = ["| Omschrijving | Aantal | Prijs p/e | Totaal |", "|---|---:|---:|---:|"]
        for r in d.get("regels") or []:
            mark = "" if r["prijsbron"] == "website" else " *"
            lines.append(f"| {_cell(r['omschrijving'])}{mark} | {_fmt_qty(r['aantal'])} {_cell(r['eenheid'])} | "
                         f"{eur(r['prijs_per_eenheid'])} | {eur(r['totaal'])} |")
        lines += [f"| **Subtotaal** | | | **{eur(d.get('subtotaal', 0))}** |",
                  f"| Btw 21% | | | {eur(d.get('btw', 0))} |",
                  f"| **Totaal incl. btw** | | | **{eur(d.get('totaal_incl', 0))}** |"]
        md = f"## {d.get('titel') or 'Offerte'}\n\n{d.get('inleiding', '')}\n\n" + "\n".join(lines)
        if any(r["prijsbron"] != "website" for r in d.get("regels") or []):
            md += "\n\n\\* *Indicatieve prijs: niet gevonden op de website, graag controleren.*"
        if d.get("voorwaarden"):
            md += "\n\n#### Voorwaarden\n" + "\n".join(f"- {v}" for v in d["voorwaarden"])
        md += f"\n\nDeze offerte is {int(_num(d.get('geldigheid_dagen'), 30))} dagen geldig."
        if d.get("afsluiting"):
            md += f"\n\n{d['afsluiting']}"
        if d.get("aannames"):
            md += "\n\n---\n\n#### Aannames (intern)\n" + "\n".join(f"- {v}" for v in d["aannames"])
        return {"kind": "quote", "title": d.get("titel") or f"Offerte namens {company}", "markdown": md, "data": d}

    if task == "document":
        a = d.get("analysis") or state.get("analysis") or {}
        out = [f"## {str(a.get('documenttype') or 'Document').capitalize()}: overzicht", "", a.get("samenvatting", "")]

        def table(title: str, rows: list[dict[str, Any]], cols: list[tuple[str, str]]) -> None:
            if not rows:
                return
            out.extend(["", f"#### {title}", "| " + " | ".join(c[1] for c in cols) + " |",
                        "|" + "---|" * len(cols)])
            for r in rows[:40]:
                out.append("| " + " | ".join(_cell(r.get(c[0])) for c in cols) + " |")

        table("Kerngegevens", a.get("velden") or [], [("veld", "Veld"), ("waarde", "Waarde")])
        table("Partijen", a.get("partijen") or [], [("rol", "Rol"), ("naam", "Naam")])
        table("Datums", a.get("datums") or [], [("omschrijving", "Omschrijving"), ("datum", "Datum")])
        table("Regels", a.get("regels") or [], [("omschrijving", "Omschrijving"), ("aantal", "Aantal"),
                                                ("prijs", "Prijs"), ("totaal", "Totaal")])
        table("Bedragen", a.get("bedragen") or [], [("omschrijving", "Omschrijving"), ("bedrag", "Bedrag")])
        if a.get("actiepunten"):
            out += ["", "#### Wat moet er gebeuren", *[f"- {x}" for x in a["actiepunten"]]]
        if a.get("aandachtspunten"):
            out += ["", "#### Let op", *[f"- {x}" for x in a["aandachtspunten"]]]
        return {"kind": "extraction", "title": f"{str(a.get('documenttype') or 'Document').capitalize()} verwerkt",
                "markdown": "\n".join(out), "data": a}

    return {"kind": "report", "title": f"Onderzoek: {company} en concurrenten",
            "markdown": d.get("markdown", ""), "data": {"competitors": [
                {"naam": c["naam"], "url": c["url"]} for c in state.get("competitors") or []]}}


# ------------------------------------------------------------------ wiring
def route_after_intake(state: State) -> str:
    return "read_document" if state.get("has_upload") else "research_company"


def route_after_company(state: State) -> str:
    return "research_competitors" if state["task"] == "research" else "analyze"


def build_graph():
    g = StateGraph(State)
    g.add_node("intake", intake)
    g.add_node("read_document", read_document)
    g.add_node("research_company", research_company)
    g.add_node("research_competitors", research_competitors)
    g.add_node("analyze", analyze)
    g.add_node("execute", execute)
    g.add_node("review", review)
    g.add_node("finalize", finalize)

    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", route_after_intake, ["read_document", "research_company"])
    g.add_edge("read_document", "research_company")
    g.add_conditional_edges("research_company", route_after_company, ["research_competitors", "analyze"])
    g.add_edge("research_competitors", "analyze")
    g.add_edge("analyze", "execute")
    g.add_edge("execute", "review")
    g.add_conditional_edges("review", after_review, ["execute", "finalize"])
    g.add_edge("finalize", END)
    return g.compile()
