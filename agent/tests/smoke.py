"""End-to-end smoke test with a fake LLM and fake website — no network, no API key.

    python -m tests.smoke

If langgraph/httpx are not installed (e.g. a bare CI box), tiny stand-ins are used so the
node logic, the HTTP API and the SSE stream can still be exercised.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
import types
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ------------------------------------------------------------- stand-ins for missing deps
def _install_stubs() -> None:
    try:
        import httpx  # noqa: F401
    except ImportError:
        m = types.ModuleType("httpx")

        class _E(Exception): ...

        m.HTTPError = _E
        m.AsyncClient = object
        m.Timeout = lambda *a, **k: None
        sys.modules["httpx"] = m

    try:
        import langgraph.graph  # noqa: F401
        import langchain_core.runnables  # noqa: F401
    except ImportError:
        START, END = "__start__", "__end__"

        class StateGraph:
            def __init__(self, _schema):
                self.nodes, self.edges, self.cond = {}, {}, {}

            def add_node(self, name, fn):
                self.nodes[name] = fn

            def add_edge(self, a, b):
                self.edges[a] = b

            def add_conditional_edges(self, a, fn, _targets):
                self.cond[a] = fn

            def compile(self):
                g = self

                class C:
                    async def ainvoke(self, state, config):
                        state = dict(state)
                        cur, steps = g.edges[START], 0
                        while cur != END:
                            steps += 1
                            assert steps < config.get("recursion_limit", 25), "recursion"
                            state.update(await g.nodes[cur](state, config) or {})
                            cur = g.cond[cur](state) if cur in g.cond else g.edges[cur]
                        return state

                return C()

        lg = types.ModuleType("langgraph")
        lgg = types.ModuleType("langgraph.graph")
        lgg.StateGraph, lgg.START, lgg.END = StateGraph, START, END
        sys.modules["langgraph"], sys.modules["langgraph.graph"] = lg, lgg
        lc = types.ModuleType("langchain_core")
        lcr = types.ModuleType("langchain_core.runnables")
        lcr.RunnableConfig = dict
        sys.modules["langchain_core"], sys.modules["langchain_core.runnables"] = lc, lcr


_install_stubs()

from app import graph as G  # noqa: E402
from app.tools.web import Page  # noqa: E402


# ------------------------------------------------------------- fakes
def job_fake(p: str):
    from app.catalog import DEMOS
    if "Kies welke demo's" in p:
        return {"samenvatting": "Installateur in Zwolle.", "scores": {"opportunities": 95, "own_agent": 90, "bestaat_niet": 99, "campaign": 60},
                "top": [{"id": "opportunities", "titel": "Vind scholen die nu installateurs zoeken", "pitch": "Voor De Vries."},
                        {"id": "own_agent", "titel": "Jouw eigen assistent", "pitch": "x"},
                        {"id": "bestaat_niet", "titel": "x", "pitch": "x"}]}
    if "omzet vinden die concurrenten laten liggen" in p:
        return {"markt": "installatie", "regio": "Zwolle", "zoekopdrachten": ["wie kan installateur aanraden Zwolle"], "nieuws": ["warmtepomp tekort"]}
    if "Je bent salesstrateeg" in p:
        return {"samenvatting": "Veel vraag.", "kansen": [{"id": "h1", "type": "aanbeveling", "wat": "Iemand zoekt installateur.", "potentie": "hoog", "actie": "Reageer."},
                                                         {"id": "h999", "type": "klacht", "wat": "verzonnen", "potentie": "hoog", "actie": "x"}]}
    if "Bedenk een realistische, specifieke offerteaanvraag" in p:
        return {"klant": "Petra Smit", "bedrijf_klant": "VvE De Linde", "onderwerp": "Onderhoud 12 ketels", "aanvraag": "Graag offerte voor 12 ketels."}
    if "Stel een professionele offerte op" in p:
        return {"titel": "Offerte onderhoud", "inleiding": "Dank!", "regels": [
            {"omschrijving": "Onderhoud cv-ketel", "aantal": 12, "eenheid": "beurt", "prijs_per_eenheid": 95, "bron": "website"},
            {"omschrijving": "Voorrijkosten", "aantal": 1, "eenheid": "st", "prijs_per_eenheid": None, "toelichting": "Vul je tarief in"}],
            "voorwaarden": ["14 dagen"], "geldigheid_dagen": 30, "afsluiting": "Groet"}
    if "Je bent marktanalist" in p:
        return {"samenvatting": "Sterke markt.", "concurrenten": [{"naam": "Concurrent BV", "positionering": "goedkoop", "diensten": ["cv"],
                "prijzen": "€ 89 onderhoud", "garanties": None, "klachten": [{"tekst": "traag", "bron": "h1"}], "nieuws": [], "zwakte": "traag"}],
                "winnen": [{"titel": "Snelheid", "uitleg": "Binnen 24 uur", "eerste_stap": "Garantie op site"}] * 3}
    if "Je bent een kritische klant" in p:
        return {"vragen": ["Wat kost een warmtepomp?", "Werken jullie in Deventer?"], "begroeting": "Hoi! Ik ben de assistent van De Vries."}
    if "zoekt zakenpartners" in p:
        return {"regio": "Zwolle", "types": [{"type": "Architect", "waarom": "zelfde klanten", "zoekopdracht": "architect Zwolle"}]}
    if "samenwerkingsvoorstellen" in p:
        return {"samenvatting": "Goede partners.", "partners": [{"id": "p1", "naam": "Architectenbureau Zwolle", "overlap": "nieuwbouw", "idee": "doorverwijzen",
                                                               "onderwerp": "Samenwerken?", "mail": "Beste team, ..."}]}
    if "waarschijnlijk regelmatig in" in p:
        return {"inkoop": [{"categorie": "Warmtepompen", "voorbeeldproduct": "Daikin 5kW", "waarom": "kernproduct", "zoekopdracht": "warmtepomp groothandel prijs"}]}
    if "Je bent inkoper" in p:
        return {"samenvatting": "Prijzen variëren.", "categorieen": [{"categorie": "Warmtepompen", "aanbod": [
            {"id": "s1", "leverancier": "Groothandel X", "product": "Daikin 5kW", "prijs": "€ 3.100", "eenheid": "st"}], "tip": "Vraag staffel"}],
            "nodig_voor_besparing": ["Huidige inkoopprijs"]}
    if "complete marketingcampagne" in p:
        return {"inzicht": "Subsidie", "idee": "Warmte zonder gedoe", "doelgroep": "Huiseigenaren", "bron_ids": ["h1"],
                "landing": {"kop": "Warmtepomp zonder gedoe", "subkop": "In 1 dag", "secties": [{"titel": "Hoe", "tekst": "Zo"}], "bewijs": ["4,8 ★"], "cta": "Plan schouw"},
                "posts": [{"kanaal": "LinkedIn", "tekst": f"Post {i}"} for i in range(5)], "salesmail": {"onderwerp": "Hoi", "tekst": "Mail"},
                "aanbod": {"naam": "Pakket", "inhoud": ["Schouw"], "prijs": "prijs op aanvraag", "geldig_tot": "31 dec"}}
    if "Welke 3 aangrenzende markten" in p:
        return {"markten": [{"naam": "Kinderopvang", "soort": "sector", "waarom": "veel ketels", "zoekopdrachten": ["kinderopvang Zwolle"]}]}
    if "markttoetredingsvoorstel" in p:
        return {"samenvatting": "Kansrijk.", "markten": [{"naam": "Kinderopvang", "waarom": "x", "voorbeeldklanten": [{"id": "k1", "naam": "KDV Zon", "waarom": "groot"}],
                "propositie": "Zorgeloos", "aanbod": "Onderhoud", "kanaal": "Mail", "plan_30_dagen": ["Bel 10"], "risico": "Budget"}]}
    if "Breng de waarschijnlijke werkprocessen" in p:
        return {"processen": [{"naam": "Storingsmeldingen", "hoe_vaak": "dagelijks", "minuten_per_keer": 10, "repeterend": "intake", "automatiseerbaar": 80}],
                "automatiseringen": [{"naam": "Storingsintake", "trigger": "mail", "stappen": ["lees", "plan"], "resultaat": "afspraak", "uren_per_maand": 20}],
                "demo": {"automatisering": "Storingsintake", "invoer_soort": "storingsmails",
                         "voorbeelden": [{"van": "Jan", "onderwerp": "Ketel lekt", "inhoud": "Help"}]}}
    if "Voer deze automatisering uit" in p:
        return {"uitvoer": [{"nr": 1, "categorie": "Spoed", "kerngegevens": "lekkage", "actie_gedaan": "Ingepland", "concept": "Monteur morgen 8:00"}],
                "samenvatting": "1 melding verwerkt"}
    if "lastige klantvraag" in p:
        return {"van": "Fatima", "vraag": "Kunnen jullie volgende week een warmtepomp plaatsen en wat kost dat?"}
    return None


class FakeLLM:
    def __init__(self) -> None:
        self.reviews = 0

    async def json(self, prompt: str, **kw):
        j = job_fake(prompt)
        if j is not None:
            return j
        if "bedrijfsprofiel op" in prompt:
            return {"bedrijfsnaam": "Installatiebedrijf De Vries", "sector": "installatiebedrijf", "plaats": "Zwolle",
                    "omschrijving": "Installateur uit Zwolle voor cv-ketels, warmtepompen en onderhoud bij particulieren.",
                    "contact": {"telefoon": "038-1234567", "email": None, "adres": None},
                    "diensten": ["cv-ketels", "warmtepompen", "onderhoud"], "aanspreekvorm": "je",
                    "toon": "informeel en behulpzaam",
                    "prijzen": [{"omschrijving": "Onderhoud cv-ketel", "prijs": "€ 95", "eenheid": "beurt", "bron_url": "x"}],
                    "zoektermen_concurrenten": ["installatiebedrijf Zwolle"]}
        if "nuchtere webadviseur" in prompt:
            return {"samenvatting": "De website zegt alleen 'welkom'.", "sterk": [],
                    "verbeterpunten": [{"punt": "Zet je diensten op een rij", "waarom": "Nu is niet te zien wat je doet.", "voorbeeld": "Cv-ketels · Warmtepompen"},
                                       {"punt": "Contactgegevens", "waarom": "Klanten kunnen je niet bereiken.", "voorbeeld": "Bel 038-…"}]}
        if "kwaliteitscontroleur" in prompt:
            self.reviews += 1
            return {"score": 5 if self.reviews == 1 else 9, "goed": ["Alle vragen beantwoord"],
                    "problemen": ["Prijs niet als indicatief gemarkeerd"] if self.reviews == 1 else [],
                    "verbeteropdracht": "Markeer de prijs als indicatief." if self.reviews == 1 else None}
        if "handmatig_minuten" in prompt:
            return {"handmatig_minuten": "20", "aantal_per_maand": 150, "uitleg": "Veel prijsvragen."}
        if "afzonderlijke klantreviews" in prompt:
            return {"reviews": [{"auteur": "Kees", "sterren": 1, "tekst": "Monteur kwam niet opdagen.", "wanneer": None},
                                {"auteur": "Ans", "sterren": "5", "tekst": "Top service!", "wanneer": "1 week geleden"}]}
        if "klantenservicemanager" in prompt:
            return {"samenvatting": "Snel en vriendelijk, planning soms rommelig.",
                    "sterke_punten": [{"thema": "Vriendelijk", "aantal": 2, "citaat": "Top service!"}],
                    "verbeterpunten": [{"thema": "Planning", "aantal": 1, "citaat": "kwam niet opdagen"}],
                    "per_review": [{"nr": 1, "sentiment": "negatief", "prioriteit": "hoog"}, {"nr": 2, "sentiment": "positief", "prioriteit": "laag"}],
                    "acties": ["Bevestig afspraken per sms"]}
        if "openbaar antwoord" in prompt:
            return {"antwoorden": [{"nr": 1, "antwoord": "Sorry Kees, bel ons even."}, {"nr": "2", "antwoord": "Dank je Ans!"}]}
        if "Maak een zoekplan" in prompt:
            return {"diensten_samengevat": "Installateur voor cv en warmtepompen", "zoektermen": ["warmtepomp", "installatie"],
                    "cpv": ["45331000", "abc"], "regio": "Overijssel", "ideale_klant": "scholen en woningcorporaties",
                    "web_zoekopdrachten": ["nieuwbouw school Zwolle"], "nieuws_zoekopdrachten": ["woningcorporatie verduurzaming Zwolle"]}
        if "accountmanager van" in prompt:
            return {"samenvatting": "Twee sterke kansen.", "kansen": [
                {"id": "tn-1", "score": 88, "waarom": "Gemeente Zwolle zoekt installateur.", "actie": "Inschrijven voor 12 jan."},
                {"id": "web-9", "score": 71, "waarom": "Nieuwe school, installateur nog onbekend.", "actie": "Bel de aannemer."},
                {"id": "verzonnen", "score": 99, "waarom": "x", "actie": "y"}],
                "outreach": {"id": "web-9", "onderwerp": "Installatie nieuwe school", "email": "Beste aannemer, ..."}}
        if "Stel een offerte op" in prompt:
            return {"titel": "Offerte warmtepomp", "inleiding": "Bedankt!", "regels": [
                {"omschrijving": "Hybride warmtepomp", "aantal": 1, "eenheid": "st", "prijs_per_eenheid": "4.250,00", "prijsbron": "indicatief"},
                {"omschrijving": "Onderhoud cv-ketel", "aantal": 2, "eenheid": "beurt", "prijs_per_eenheid": 95, "prijsbron": "website"}],
                "voorwaarden": ["Betaling binnen 14 dagen"], "geldigheid_dagen": 30, "aannames": ["Bestaande cv blijft"]}
        if "Schrijf namens" in prompt:
            return {"onderwerp": "Re: onderhoud", "antwoord": "Hoi Sanne,\n\nDank je wel!", "interne_notities": ["Agenda checken"]}
        if "documenttype" in prompt:
            return {"documenttype": "factuur", "samenvatting": "Factuur van X.", "velden": [{"veld": "Nummer", "waarde": "F-1"}],
                    "regels": [{"omschrijving": "Pomp | groot", "aantal": "1", "prijs": "10", "totaal": "10"}],
                    "actiepunten": ["Betalen voor 1-1"]}
        return {"samenvatting": "Klant vraagt naar onderhoud", "vragen": ["Wat kost onderhoud?"], "emotie": "neutraal",
                "gevraagd": [{"omschrijving": "warmtepomp", "aantal": 1}], "focus": "algemeen", "vragen_": []}

    async def chat(self, prompt: str, **kw):
        if "digitale klantenservicemedewerker" in prompt:
            return "We plaatsen warmtepompen in heel Overijssel [1]. Voor een prijs bellen we je graag [2]."
        return "## Samenvatting\nPrima.\n\n## Concurrentievergelijking\n| Bedrijf | Aanbod |\n|---|---|\n| A | B |"

    async def aclose(self):
        pass


async def fake_read_site(url, max_pages=5, on_page=None, on_status=None, budget_s=30, info=None, read_pdfs=False):
    if "dun." in url:  # a website with next to nothing on it
        pages = [Page(url, "Welkom", "Welkom op onze website. Binnenkort meer.")]
        if info is not None:
            info.update(blocked=None, browser=False)
        return pages
    pages = [Page(url, "Home – De Vries", "Wij installeren cv-ketels. " * 100), Page(url + "prijzen", "Prijzen", "Onderhoud € 95 " * 30)]
    for p in pages[:max_pages]:
        if on_page:
            await on_page(p)
    return pages[:max_pages]


async def fake_find(queries, own, limit=4):
    from app.tools.search import Hit
    return [Hit("Concurrent BV", "https://concurrent.nl/", "Ook installateur")]


async def fake_doc(name, data):
    return "FACTUUR F-1\n| a | b |\n|---|---|\n| 1 | 2 |"


async def fake_place(query, website):
    from app.tools.reviews import PlaceReviews, Review
    return PlaceReviews("De Vries", rating=4.4, total=87, maps_url="https://maps.google.com/?cid=1", reviews=[
        Review("Kees", 1, "Monteur kwam niet opdagen."), Review("Ans", 5, "Top service!", "1 week geleden")])


async def no_place(query, website):
    return None


async def fake_opps(*, lang, keywords, cpvs, web_queries, news_queries, on_log=None):
    from app.tools.tenders import Opportunity
    assert cpvs == ["45331000", ""] or "45331000" in cpvs
    if on_log:
        await on_log(f"TenderNed “{keywords[0]}”: 120 publicaties, 3 nog open")
    items = [Opportunity("tn-1", "TenderNed", "Vervanging cv door warmtepompen scholen", "https://www.tenderned.nl/aankondigingen/overzicht/1",
                         buyer="Gemeente Zwolle", deadline="2099-01-12", kind="Aankondiging opdracht"),
             Opportunity("web-9", "Web", "Nieuwbouw basisschool De Esch", "https://example.nl/school", buyer="example.nl")]
    return items, {"tenderned_total": 120, "ted_total": 4, "web": 1}


G.gather_opportunities = fake_opps


async def fake_web_search(query, lang="nl", *, news=False, freshness=None, count=10):
    from app.tools.search import Hit
    return [Hit(f"Resultaat {query}", f"https://voorbeeld-{abs(hash(query)) % 1000}.nl/{'n' if news else 'w'}", "snippet", "2 dagen")]


async def fake_read_site2(url, max_pages=5, on_page=None, on_status=None, budget_s=30, info=None, read_pdfs=False):
    pages = [Page(url, "Pagina " + url, "Wij doen installaties in Overijssel. Onderhoud kost € 95 per beurt. " * 30),
             Page(url.rstrip("/") + "/contact", "Contact", "Bel 038-1234567 of mail info@devries.nl. Wij werken in heel Overijssel. " * 20)]
    for p in pages[:max_pages]:
        if on_page:
            await on_page(p)
    return pages[:max_pages]


import app.jobs as J  # noqa: E402

J.web_search = fake_web_search
J.read_site = fake_read_site2
J.find_competitors = fake_find


G.gather_opportunities = fake_opps
async def fake_opps(*, lang, keywords, cpvs, web_queries, news_queries, on_log=None):
    from app.tools.tenders import Opportunity
    assert cpvs == ["45331000", ""] or "45331000" in cpvs
    if on_log:
        await on_log(f"TenderNed “{keywords[0]}”: 120 publicaties, 3 nog open")
    items = [Opportunity("tn-1", "TenderNed", "Vervanging cv door warmtepompen scholen", "https://www.tenderned.nl/aankondigingen/overzicht/1",
                         buyer="Gemeente Zwolle", deadline="2099-01-12", kind="Aankondiging opdracht"),
             Opportunity("web-9", "Web", "Nieuwbouw basisschool De Esch", "https://example.nl/school", buyer="example.nl")]
    return [o.compact() and o for o in items], {"tenderned_total": 120, "ted_total": 4, "web": 1}


G.gather_opportunities = fake_opps

G.find_place_reviews = fake_place
G.read_site = fake_read_site
G.find_competitors = fake_find
G.document_to_text = fake_doc


# ------------------------------------------------------------- graph-level tests
async def run_graph(task: str, text: str = "", upload=None, lang: str = "nl", extra: dict | None = None,
                    website: str = "https://devries.nl/"):
    from app.events import Channels
    from app.runner import Runner
    from app.store import MemoryStore

    store = MemoryStore()
    channels = Channels(store)
    runner = Runner(store, channels, FakeLLM(), G.build_graph())
    rid = uuid.uuid4().hex
    await store.create_run({"id": rid, "task": task, "website": website})
    ch = channels.create(rid, lang)
    runner.start(rid, {"task": task, "website": website, "user_text": text,
                       "doc_name": upload[0] if upload else "", "lang": lang, **(extra or {})}, upload)
    events = [e async for e in ch.subscribe()]
    return events, await store.get_run(rid)


async def graph_tests() -> None:
    ev, run = await run_graph("quote", "Graag offerte voor een hybride warmtepomp en 2x onderhoud")
    kinds = [e["kind"] for e in ev]
    assert kinds[-1] == "done", (kinds, ev[-1])
    res = run["result"]
    assert res["kind"] == "quote"
    assert res["data"]["subtotaal"] == 4440.0, res["data"]
    assert res["data"]["totaal_incl"] == round(4440 * 1.21, 2)
    assert "€ 5.372,40" in res["markdown"], res["markdown"]
    assert sum(1 for e in ev if e["kind"] == "step" and e["step"] == "execute" and e["data"]["status"] == "start") == 2, "revision loop"
    assert run["roi"]["manual_minutes"] == 20 and run["roi"]["per_month"] == 150
    print("✓ quote  —", len(ev), "events, revised once, totals", res["data"]["totaal_incl"])

    ev, run = await run_graph("quote", "Bitte ein Angebot für eine Wärmepumpe", lang="de")
    msgs = [e["message"] for e in ev]
    assert "Auftrag erhalten" in msgs and "Unternehmen analysieren" in msgs and "Fertig" in msgs, msgs[:8]
    assert not any(m.startswith(("Opdracht", "Bedrijf onderzoeken", "Website openen")) for m in msgs), [m for m in msgs if "Opdracht" in m]
    md = run["result"]["markdown"]
    assert "MwSt. 19 %" in md and "Zwischensumme" in md and "Gesamt inkl. MwSt." in md, md
    assert run["result"]["data"]["totaal_incl"] == round(4440 * 1.19, 2) and "5.283,60 €" in md
    assert run["roi"]["task_label"] == "Angebot erstellen"
    print("✓ quote in German — 19% MwSt, German labels and live log")

    ev, run = await run_graph("inquiry", "Hoi, wat kost onderhoud van mijn ketel? Groet, Sanne")
    assert ev[-1]["kind"] == "done" and "Onderwerp" in run["result"]["markdown"]
    print("✓ inquiry")

    ev, run = await run_graph("document", "", ("factuur.pdf", b"%PDF-fake"))
    assert ev[-1]["kind"] == "done", ev[-1]
    assert any(e["step"] == "document" for e in ev)
    assert "Pomp / groot" in run["result"]["markdown"]  # pipe escaped in table cell
    print("✓ document")

    ev, run = await run_graph("reviews")
    assert ev[-1]["kind"] == "done", ev[-1]
    md = run["result"]["markdown"]
    assert "4,4 ★" in md and md.index("Kees") < md.index("Ans"), md  # urgent first
    assert "Sorry Kees" in md and "Dank je Ans!" in md and "> Monteur kwam niet opdagen." in md
    print("✓ reviews (google)")

    G.find_place_reviews = no_place
    ev, run = await run_graph("reviews", "Kees ★ Monteur kwam niet opdagen. Ans ★★★★★ Top service! Echt een aanrader voor iedereen in de buurt.")
    assert ev[-1]["kind"] == "done" and "gemiddeld 3,0 ★" in run["result"]["markdown"], run["result"]["markdown"][:300]
    print("✓ reviews (pasted)")
    ev, run = await run_graph("reviews")
    assert ev[-1]["kind"] == "error" and "Plak een paar reviews" in ev[-1]["message"], ev[-1]
    print("✓ reviews (none found → friendly error)")
    G.find_place_reviews = fake_place

    ev, run = await run_graph("opportunities")
    assert ev[-1]["kind"] == "done", ev[-1]
    md = run["result"]["markdown"]
    assert "[Vervanging cv door warmtepompen scholen](https://www.tenderned.nl/aankondigingen/overzicht/1)" in md, md
    assert "Openbare aanbestedingen" in md and "Projecten, aanvragen en nieuws" in md and "verzonnen" not in md
    assert "Eerste mail voor: Nieuwbouw basisschool" in md and "match 88%" in md
    assert not any(e["step"] == "review" for e in ev), "opportunities should skip the review step"
    print("✓ opportunities — tenders + projects ranked, invented ids dropped, outreach mail")
    ev, run = await run_graph("opportunities", lang="de")
    assert "Öffentliche Ausschreibungen" in run["result"]["markdown"] and "Suchplan erstellen" in [e["message"] for e in ev]
    print("✓ opportunities in German")

    # ---- step 1 + every new demo job, reusing the profile
    ev, run = await run_graph("profile")
    assert ev[-1]["kind"] == "done", ev[-1]
    res = run["result"]
    assert res["kind"] == "profile" and res["data"]["profile"]["bedrijfsnaam"] == "Installatiebedrijf De Vries"
    recs = res["data"]["recommendations"]
    from app.catalog import DEMOS
    assert {r["id"] for r in recs} == {d["id"] for d in DEMOS} and recs[0]["id"] == "opportunities", [r["id"] for r in recs][:4]
    assert not any(e["kind"] == "roi" for e in ev)
    assert res["data"]["quality"]["ok"] and res["data"]["quality"]["score"] >= 50, res["data"]["quality"]
    print(f"✓ step 1: profile + {len(recs)} recommendations (unknown ids dropped), informatiescore {res['data']['quality']['score']}")

    # ---- a website with next to nothing on it: no recommendations, only a website scan
    ev, run = await run_graph("profile", website="https://dun.nl/")
    assert ev[-1]["kind"] == "done", ev[-1]
    d = run["result"]["data"]
    assert run["result"]["kind"] == "profile" and not d["quality"]["ok"] and d["recommendations"] == [], d["quality"]
    assert d["review"]["improvements"] and "Websitescan" in run["result"]["markdown"], d["review"]
    assert any(e["kind"] == "warn" and "Informatiescore" in e["message"] for e in ev)
    ev, run = await run_graph("competitors", website="https://dun.nl/")  # a demo asked directly for a thin site
    assert run["result"]["kind"] == "site_review" and run["roi"] is None, run["result"]["kind"]
    ev, run = await run_graph("inquiry", "Wat kost onderhoud?", website="https://dun.nl/")  # own input: not gated
    assert run["result"]["kind"] == "email", run["result"]["kind"]
    ev, run = await run_graph("profile", website="https://dun.nl/", lang="de")
    assert "Website-Check" in run["result"]["markdown"] and any("Informations-Score" in e["message"] for e in ev)
    print("✓ thin website: no demos, a website scan instead (NL + DE); demos on own input still work")
    profile = run["result"]["data"]["profile"]
    pages = [Page("https://devries.nl/", "Home", "Wij installeren warmtepompen in Overijssel. " * 40)]
    expect = {"hidden_revenue": "Iemand zoekt installateur", "quote_factory": "Onderhoud cv-ketel", "competitors": "Drie manieren",
              "own_agent": "Kennisbank", "partners": "Architectenbureau Zwolle", "procurement": "Groothandel X",
              "campaign": "Warmte zonder gedoe", "next_market": "KDV Zon", "no_admin": "Monteur morgen 8:00",
              "opportunities": "Vervanging cv", "inquiry": "Onderwerp"}
    for task, needle in expect.items():
        ev, run = await run_graph(task, extra={"profile": dict(profile, zoektermen_concurrenten=["installateur Zwolle"]),
                                               "preloaded": True, "_pages": list(pages)})
        assert ev[-1]["kind"] == "done", (task, ev[-1])
        msgs = [e["message"] for e in ev]
        assert any("hergebruikt" in m for m in msgs), (task, "profile not reused")
        r = run["result"]
        blob = r["markdown"] + json.dumps(r.get("data") or {}, ensure_ascii=False)
        assert needle in blob, (task, blob[:600])
        assert "verzonnen" not in blob and "h999" not in blob, task
        assert run["roi"] and run["roi"]["manual_minutes"] > 0, task
        print(f"  ✓ {task:15s} {len(ev):3d} events · {r['title'][:60]}")
    qd = None
    ev, run = await run_graph("quote_factory", extra={"profile": profile, "preloaded": True, "_pages": pages})
    qd = run["result"]["data"]
    assert [l["prijs"] for l in qd["lines"]] == [95.0, None], qd["lines"]  # unknown price stays empty
    ev, run = await run_graph("own_agent", extra={"profile": profile, "preloaded": True, "_pages": pages})
    from app import kb as KBM
    kbase = KBM.get(run["result"]["data"]["kb_id"])
    assert kbase and len(kbase.chunks) > 3 and kbase.search("onderhoud kost")[0].text
    ans = await KBM.answer(kbase, FakeLLM(), "Wat kost onderhoud?", [])
    assert ans["sources"] and ans["sources"][0]["n"] == 1, ans
    ev, run = await run_graph("campaign", lang="de", extra={"profile": profile, "preloaded": True, "_pages": pages})
    assert "Kampagne" in run["result"]["markdown"] and "Unternehmensprofil aus Schritt 1" in " ".join(e["message"] for e in ev)
    print("✓ all demo jobs: profile reuse, sources-only, quote keeps unknown prices open, KB search + cited answer, German")

    ev, run = await run_graph("research")
    assert ev[-1]["kind"] == "done" and any(e["step"] == "competitors" for e in ev)
    print("✓ research")


# ------------------------------------------------------------- HTTP + SSE test
def http_test() -> None:
    import uvicorn

    os.environ.pop("DATABASE_URL", None)
    from app import main as M
    from app import safety

    async def ok_host(url):  # don't hit DNS in tests
        return None

    M.assert_public_host = ok_host
    M.LLM = FakeLLM  # type: ignore[assignment]
    safety.run_limiter.limit = 100

    cfg = uvicorn.Config(M.app, host="127.0.0.1", port=8765, log_level="warning")
    server = uvicorn.Server(cfg)
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)

    boundary = "----sk" + uuid.uuid4().hex
    fields = {"task": "inquiry", "website": "devries.nl", "text": "Wat kost onderhoud?"}
    body = b"".join(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()
    ) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request("http://127.0.0.1:8765/runs", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    run = json.loads(urllib.request.urlopen(req).read())
    assert run["website"] == "https://devries.nl/", run

    kinds = []
    with urllib.request.urlopen(f"http://127.0.0.1:8765/runs/{run['run_id']}/events", timeout=20) as r:
        for line in r:
            line = line.decode().strip()
            if line.startswith("data:"):
                e = json.loads(line[5:])
                kinds.append(e["kind"])
                if e["kind"] in ("done", "error"):
                    break
    assert kinds[-1] == "done", kinds
    assert "source" in kinds and "result" in kinds and "roi" in kinds

    # replay after completion
    with urllib.request.urlopen(f"http://127.0.0.1:8765/runs/{run['run_id']}/events?after=3", timeout=10) as r:
        replay = [json.loads(l.decode()[5:]) for l in r if l.startswith(b"data:")]
    assert replay[0]["seq"] == 4 and replay[-1]["kind"] == "done"

    bad = urllib.request.Request("http://127.0.0.1:8765/leads", data=json.dumps({"name": "A", "email": "nope"}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(bad)
        raise AssertionError("invalid lead accepted")
    except urllib.error.HTTPError as e:
        assert e.code == 400
    good = urllib.request.Request("http://127.0.0.1:8765/leads", data=json.dumps(
        {"name": "Sanne", "email": "s@x.nl", "consent": True, "run_id": run["run_id"], "roi": {"a": 1}}).encode(),
        headers={"Content-Type": "application/json"})
    assert json.loads(urllib.request.urlopen(good).read())["ok"]

    # admin API
    from app.config import settings
    object.__setattr__(settings, "admin_token", "s3cret")
    def admin(path, data=None):
        req = urllib.request.Request("http://127.0.0.1:8765" + path, data=json.dumps(data).encode() if data else None,
                                     headers={"Authorization": "Bearer s3cret", "Content-Type": "application/json"})
        body = urllib.request.urlopen(req).read()
        return body if path.endswith(".csv") else json.loads(body)
    try:
        urllib.request.urlopen("http://127.0.0.1:8765/admin/overview")
        raise AssertionError("admin without token")
    except urllib.error.HTTPError as e:
        assert e.code == 401
    ov = admin("/admin/overview?days=7")
    assert ov["kpis"]["runs"] == 1 and ov["kpis"]["done"] == 1 and ov["kpis"]["leads_from_demo"] == 1, ov["kpis"]
    assert ov["kpis"]["conversion"] == 100.0 and len(ov["daily"]) == 7 and ov["by_task"][0]["key"] == "inquiry"
    runs = admin("/admin/runs?task=inquiry")
    assert runs["total"] == 1 and runs["runs"][0]["lead_id"] == 1
    detail = admin(f"/admin/runs/{run['run_id']}")
    assert detail["run"]["input_preview"] == "Wat kost onderhoud?" and len(detail["events"]) > 10 and detail["lead"]["name"] == "Sanne"
    assert admin("/admin/leads/1", {"status": "contacted", "note": "Gebeld"})["ok"]
    leads = admin("/admin/leads")["leads"]
    assert leads[0]["status"] == "contacted" and leads[0]["note"] == "Gebeld"
    assert b"Sanne" in admin("/admin/leads.csv")
    cat = json.loads(urllib.request.urlopen("http://127.0.0.1:8765/catalog?lang=de").read())
    assert len(cat["demos"]) == 13 and cat["demos"][0]["title"].startswith("Umsatz") and "steps" in cat["demos"][0]
    assert next(d for d in cat["demos"] if d["id"] == "reviews")["input"] == "required"  # no Places key in tests

    def post_run(fields):
        b = "----sk" + uuid.uuid4().hex
        body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()) + f"--{b}--\r\n".encode()
        rq = urllib.request.Request("http://127.0.0.1:8765/runs", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
        return json.loads(urllib.request.urlopen(rq).read())

    def wait_done(rid):
        with urllib.request.urlopen(f"http://127.0.0.1:8765/runs/{rid}/events", timeout=30) as r:
            last = None
            for line in r:
                if line.startswith(b"data:"):
                    last = json.loads(line[5:])
                    if last["kind"] in ("done", "error"):
                        return last
        return last

    prof = post_run({"task": "profile", "website": "devries.nl"})
    assert wait_done(prof["run_id"])["kind"] == "done"
    agent_run = post_run({"task": "own_agent", "profile_id": prof["run_id"]})
    assert agent_run["website"] == "https://devries.nl/"
    assert wait_done(agent_run["run_id"])["kind"] == "done"
    ask = urllib.request.Request(f"http://127.0.0.1:8765/kb/{agent_run['run_id']}/ask", data=json.dumps({"question": "Wat kost onderhoud?"}).encode(),
                                 headers={"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(ask).read())
    assert "[1]" in reply["answer"] and reply["sources"], reply
    thin = post_run({"task": "profile", "website": "dun.nl"})
    assert wait_done(thin["run_id"])["kind"] == "done"
    try:
        post_run({"task": "competitors", "profile_id": thin["run_id"]})
        raise AssertionError("demo on a thin website accepted")
    except urllib.error.HTTPError as e:
        assert e.code == 400 and "websitescan" in e.read().decode()
    doc_req = None
    try:
        post_run({"task": "document", "profile_id": prof["run_id"]})
        raise AssertionError("document without input accepted")
    except urllib.error.HTTPError as e:
        assert e.code == 400

    pub = json.loads(urllib.request.urlopen(f"http://127.0.0.1:8765/runs/{run['run_id']}").read())
    assert "input_preview" not in pub

    server.should_exit = True
    th.join(timeout=5)
    print(f"✓ http + sse — {len(kinds)} live events, replay ok, leads ok, admin api ok, catalog, step1→demo, chat")


def tender_unit_tests() -> None:
    from datetime import date, timedelta
    from app.tools import tenders as TT
    today = date.today()
    fut = (today + timedelta(days=30)).isoformat() + "T12:00:00"
    past = (today - timedelta(days=3)).isoformat() + "T12:00:00"
    ok = {"typePublicatie": {"omschrijving": "Aankondiging opdracht"}, "publicatiestatus": {"code": "PUB"}, "sluitingsDatum": fut}
    assert TT._tns_open(ok, today)
    assert not TT._tns_open({**ok, "sluitingsDatum": past}, today)
    assert not TT._tns_open({**ok, "typePublicatie": {"omschrijving": "Aankondiging gegunde opdracht"}}, today)
    pin = {"typePublicatie": {"omschrijving": "Vooraankondiging"}, "publicatieDatum": today.isoformat()}
    assert TT._tns_open(pin, today)
    qs = TT._ted_queries("NLD", ["schoonmaak", "glas bewassing"], ["90910000", "x"])
    assert qs[0].startswith("buyer-country=NLD") and 'FT~(schoonmaak OR "glas bewassing")' in qs[0] and "90910000" in qs[0]
    assert TT._pick({"nld": "Titel", "eng": ["Title"]}, ("nld",)) == "Titel" and TT._pick(["a"], ()) == "a"
    import httpx
    if hasattr(httpx, "MockTransport"):
        sample = {"content": [{"publicatieId": "451258", "publicatieDatum": today.isoformat(),
                               "typePublicatie": {"code": "AAO", "omschrijving": "Aankondiging opdracht"},
                               "aanbestedingNaam": "Schoonmaak scholen", "opdrachtgeverNaam": "Gemeente X",
                               "sluitingsDatum": fut, "publicatiestatus": {"code": "PUB"}, "opdrachtBeschrijving": "Dagelijks  onderhoud",
                               "link": {"href": "https://www.tenderned.nl/aankondigingen/overzicht/451258"}}],
                  "totalElements": 7}
        def handler(req):
            assert req.url.params["search"] == "schoonmaak" and "publicatieDatumVanaf" in req.url.params
            return httpx.Response(200, json=sample)
        async def go():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
                return await TT.tenderned(c, "schoonmaak")
        items, total = asyncio.run(go())
        assert total == 7 and items[0].buyer == "Gemeente X" and items[0].summary == "Dagelijks onderhoud" and items[0].days_left() == 30
        print("✓ tenders unit (incl. TenderNed parsing)")
    else:
        print("✓ tenders unit (TenderNed parsing skipped: no httpx)")


def unit_tests() -> None:
    from app.safety import UnsafeUrl, normalize_website

    assert normalize_website("Bakkerij-Jansen.nl") == "https://bakkerij-jansen.nl/"
    for bad in ("localhost:3000", "http://10.0.0.1/", "ftp://x.nl", "https://x.nl:8080/", "intranet.local"):
        try:
            normalize_website(bad)
            raise AssertionError(bad)
        except UnsafeUrl:
            pass
    from app.tools.web import pick_links

    picked = pick_links("https://x.nl/", ["/blog/2024/05/post", "/prijzen", "https://other.nl/a", "/over-ons", "/login", "#top", "/prijzen/"], 3)
    assert picked[0] == "https://x.nl/prijzen" and "https://x.nl/over-ons" in picked and len(picked) == 2, picked
    from app.llm import parse_json, strip_thinking

    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Sure! {"a": 2} hope this helps') == {"a": 2}
    assert strip_thinking("<think>hmm</think>Hoi") == "Hoi"
    assert G.eur(1234.5) == "€ 1.234,50"
    print("✓ unit")


def read_site_test() -> None:
    """Real read_site against a local site (needs real httpx; skipped with the stub)."""
    import httpx

    if not hasattr(httpx, "Response"):
        print("- read_site skipped (httpx not installed)")
        return
    import http.server
    import socketserver

    filler = "Wij helpen ondernemers met installatiewerk en onderhoud. " * 20
    site = {
        "/": f"<html><title>Home</title><body><p>{filler}</p><a href='/prijzen'>Prijzen</a><a href='/over-ons'>Over</a><a href='/blog/2024/05/x'>b</a></body></html>",
        "/prijzen": f"<html><title>Prijzen</title><body><p>Onderhoud € 95. {filler}</p></body></html>",
        "/over-ons": f"<html><title>Over ons</title><body><p>{filler}</p><a href='diensten'>D</a><a href='/contact'>C</a><a href='/'>H</a></body></html>",
        "/diensten": f"<html><title>Diensten</title><body><p>{filler}</p></body></html>",
        "/contact": f"<html><title>Contact</title><body><p>{filler}</p></body></html>",
    }

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = site.get(self.path)
            if self.path == "/over-ons":
                time.sleep(0.5)
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write((body or "nope").encode())

        def log_message(self, *a):
            pass

    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    from app.tools import web

    async def go():
        seen = []

        async def on_page(p):
            seen.append(p.title)

        t = time.monotonic()
        info: dict = {}
        pages = await web.read_site(f"http://127.0.0.1:{port}/", 30, on_page, info=info)
        dt = time.monotonic() - t
        capped = await web.read_site(f"http://127.0.0.1:{port}/", 4)
        return pages, seen, dt, info, capped

    pages, seen, dt, info, capped = asyncio.run(go())
    srv.shutdown()
    titles = [p.title for p in pages]
    assert titles[:3] == ["Home", "Prijzen", "Over ons"] and set(titles[3:]) == {"Diensten", "Contact"}, titles
    assert len(capped) == 4 and info == {"blocked": None, "browser": False}, (len(capped), info)
    assert dt < 3, dt  # plain HTTP + parallel subpages, no browser
    print(f"✓ read_site — {len(pages)} pages over two link levels in {dt:.1f}s without a browser; max_pages respected")


def live_log_test() -> None:
    """The console keeps moving: streamed values become log lines, a quiet LLM call gets a heartbeat."""
    from app.live import BeatLLM, Heartbeat, Live

    async def go():
        lines: list[str] = []

        async def emit(m):
            lines.append(m)

        lv = Live(emit, {"naam": "Gevonden: {v}"})
        t = '{"processen": [{"naam": "Offertes \\"maken\\"", "x": 1}, {"naam": "Plan'
        await lv.on_text(t)
        await lv.on_text(t + 'ning"}, {"naam": "Offertes \\"maken\\""}], "n": {"naam": null}}')
        assert lines == ['Gevonden: Offertes "maken"', "Gevonden: Planning"], lines

        class Ch:  # just enough of RunChannel
            lang, step_label = "nl", "Werkprocessen afleiden"

            def __init__(self):
                self.last_emit, self.events = time.monotonic(), []

            async def emit(self, kind, message="", **data):
                self.events.append((kind, message, data))
                self.last_emit = time.monotonic()

        class Slow:
            async def json(self, prompt, **kw):
                await asyncio.sleep(2.6)
                return {"ok": True}

        ch = Ch()
        out = await BeatLLM(Slow(), ch, every=1.0).json("x")
        beats = [m for k, m, d in ch.events if k == "log" and d.get("beat")]
        assert out == {"ok": True} and beats and beats[0].startswith("Nog bezig: werkprocessen afleiden ("), ch.events

        ch2 = Ch()
        async with Heartbeat(ch2, every=1.0):  # non-LLM work (crawling) gets the same heartbeat
            await asyncio.sleep(1.6)
        assert any(d.get("beat") for k, m, d in ch2.events), ch2.events

        import httpx  # real streaming parse against a mocked DeepInfra (only with real httpx)
        if hasattr(httpx, "MockTransport"):
            import dataclasses

            import app.llm as LLMOD
            from app.llm import LLM

            parts = ['{"processen": [{"naam": "Offer', 'tes"}, {"naam": "Planning"}]}']
            body = "".join("data: " + json.dumps({"choices": [{"delta": {"content": c}}]}) + "\n\n" for c in parts) + "data: [DONE]\n\n"
            client = httpx.AsyncClient(base_url="https://llm.test", transport=httpx.MockTransport(
                lambda req: httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})))
            real = LLMOD.settings  # settings is frozen: swap in a copy with a dummy key
            LLMOD.settings = dataclasses.replace(real, deepinfra_api_key="test")
            try:
                got: list[str] = []

                async def emit2(m):
                    got.append(m)

                res = await LLM(client).json("x", on_text=Live(emit2, {"naam": "→ {v}"}).on_text)
            finally:
                LLMOD.settings = real
            assert res == {"processen": [{"naam": "Offertes"}, {"naam": "Planning"}]} and got == ["→ Offertes", "→ Planning"], (res, got)
            return "stream parsed"
        return "stream parse skipped (no httpx)"

    print("✓ live log — streamed values, heartbeat while quiet;", asyncio.run(go()))


def chatbot_tests() -> None:
    """The 'own digital employee' finds the menu: crawl priorities, menu PDFs, price-aware retrieval."""
    from app import kb as KBM
    from app.tools.web import Page, pick_links, pick_pdfs

    base = "https://joji.de/"
    links = ["/reviews/0", "/reviews/1", "/reviews/2", "/reviews/3", "/speisekarte", "/kontakt", "/impressum", "/ueber-uns",
             "/files/Speisekarte-2026.pdf", "/img/logo.png"]
    picked = pick_links(base, links, 5)
    assert picked[0].endswith("/speisekarte"), picked
    assert sum("/reviews/" in u for u in picked) <= 2 and not any("impressum" in u for u in picked), picked
    assert pick_pdfs(base, links) == ["https://joji.de/files/Speisekarte-2026.pdf"]

    reviews = "Super Sushi! Das beste Sushi in der Stadt, sehr freundlich. Sushi war frisch, Preis-Leistung top. " * 6
    menu = ("Maki: Sake Maki 6 Stück 5,50 € · Kappa Maki 6 Stück 4,90 € · Avocado Maki 4,90 €\n"
            "Inside Out: California Roll 8 Stück 9,90 € · Crunchy Salmon Roll 8 Stück 11,50 €\n"
            "Nigiri: Lachs Nigiri 2 Stück 4,80 € · Thunfisch Nigiri 2 Stück 5,90 €")
    pages = [Page(base + f"reviews/{i}", f"Reviews Joji - Seite {i}", reviews) for i in range(4)]
    pages.append(Page(base + "speisekarte", "Speisekarte", menu))
    kb = KBM.KB(id="t", company="Joji", lang="de", tone="", form="Sie", contact={}, chunks=KBM.chunk_pages(pages))
    q = "welche sushi ist billiger als 8 euro"
    hits = kb.search(q, k=3, extra=["maki", "nigiri", "roll", "inside", "out", "sashimi"])
    assert hits and hits[0].url.endswith("/speisekarte"), [h.url for h in hits]
    assert kb.search(q, k=1)[0].url.endswith("/speisekarte"), "price questions should favour chunks with prices"
    assert "reviews" in kb.search("Was sagen die Bewertungen über das Sushi?", k=1)[0].url
    print("✓ chatbot — menu page/PDF picked over review pagination, price-aware retrieval")


if __name__ == "__main__":
    unit_tests()
    chatbot_tests()
    tender_unit_tests()
    read_site_test()
    live_log_test()
    asyncio.run(graph_tests())
    http_test()
    print("all good")
