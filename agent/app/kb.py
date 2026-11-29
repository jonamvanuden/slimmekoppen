"""Temporary knowledge base for the 'own digital employee' demo: chunk the crawled site, BM25 search, answer with sources."""

from __future__ import annotations

import math
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .llm import LLM, source

TTL_S = 6 * 3600
MAX_KBS = 300
MAX_QUESTIONS = 40

_WORD = re.compile(r"[a-zà-ÿ0-9€]+", re.I)
PRICE = re.compile(r"(€\s?\d+(?:[.,]\d{1,2})?|\d+[.,]\d{2}\s?(?:€|eur|euro)?)", re.I)
PRICE_Q = re.compile(r"€|\beuro?\b|preis|prijs|price|kost|billig|günstig|guenstig|goedkoop|teuer|duur|cheap|expensive|tarief|tarif", re.I)
REVIEW_Q = re.compile(r"review|bewertung|beoordeling|recensie|sterne|sterren|stars|ervaring|erfahrung", re.I)
REVIEW_URL = re.compile(r"/(reviews?|bewertung\w*|recensie\w*|beoordeling\w*)(/|$)", re.I)
STOP = set("""de het een en van in op te is dat die voor met zijn er aan als bij of ook om je u uw wij we ons onze
door naar dan maar wat wordt worden kan kunnen zo nog niet geen al deze dit hun hij zij ze der die das und
oder zu mit für auf ist sie wir ihr ein eine einer im am den dem des von bei auch nicht""".split())


def tokens(text: str) -> list[str]:
    return [w for w in (m.group(0).lower() for m in _WORD.finditer(text)) if w not in STOP and len(w) > 1]


@dataclass
class Chunk:
    url: str
    title: str
    text: str
    toks: Counter = field(default_factory=Counter)


@dataclass
class KB:
    id: str
    company: str
    lang: str
    tone: str
    form: str  # "je" / "u" / "du" / "Sie"
    contact: dict[str, Any]
    chunks: list[Chunk]
    created: float = field(default_factory=time.time)
    asked: int = 0
    seq: int = 10_000  # event seq for logging Q&A next to the run's events
    df: Counter = field(default_factory=Counter)
    avgdl: float = 1.0

    def __post_init__(self) -> None:
        for c in self.chunks:
            c.toks = Counter(tokens(c.title + " " + c.text))
            self.df.update(set(c.toks))
        self.avgdl = sum(sum(c.toks.values()) for c in self.chunks) / max(1, len(self.chunks))

    def search(self, query: str, k: int = 6, extra: list[str] | None = None) -> list[Chunk]:
        """BM25 over the question (+ expanded terms, weighted lower), with two nudges that matter for real sites:
        price questions favour chunks that actually contain prices; review pages only count when asked about."""
        q = tokens(query)
        x = [t for t in tokens(" ".join(extra or [])) if t not in q]
        price_q = bool(PRICE_Q.search(query))
        review_q = bool(REVIEW_Q.search(query))
        n = len(self.chunks)
        scored = []
        for c in self.chunks:
            dl = sum(c.toks.values()) or 1
            s = 0.0
            for t in q:
                f = c.toks.get(t, 0)
                # prefix match helps Dutch/German compounds ("warmtepomp" ~ "warmtepompen")
                if not f:
                    f = sum(v for w, v in c.toks.items() if len(t) > 4 and (w.startswith(t) or t.startswith(w) and len(w) > 4)) * 0.6
                if not f:
                    continue
                df = self.df.get(t, 1)
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                s += idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * dl / self.avgdl))
            for t in x:  # expanded terms: synonyms, dish/product names, categories
                f = c.toks.get(t, 0)
                if f:
                    df = self.df.get(t, 1)
                    s += 0.6 * math.log(1 + (n - df + 0.5) / (df + 0.5)) * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * dl / self.avgdl))
            if price_q:
                prices = len(PRICE.findall(c.text))
                s = s * (1 + min(prices, 12) / 6) + (0.8 if prices >= 3 else 0)
            if not review_q and REVIEW_URL.search(c.url):
                s *= 0.35
            if s > 0:
                scored.append((s, c))
        scored.sort(key=lambda x: -x[0])
        return [c for _, c in scored[:k]]


def chunk_pages(pages: list[Any], size: int = 900, overlap: int = 150) -> list[Chunk]:
    out: list[Chunk] = []
    seen: set[str] = set()
    for p in pages:
        text = re.sub(r"\n{3,}", "\n\n", p.text or "").strip()
        i = 0
        while i < len(text):
            part = text[i : i + size]
            key = part[:120]
            if len(part) > 80 and key not in seen:
                seen.add(key)
                out.append(Chunk(p.url, p.title or p.url, part))
            i += size - overlap
    return out[:400]


_KBS: dict[str, KB] = {}


def put(kb: KB) -> None:
    now = time.time()
    for k in [k for k, v in _KBS.items() if now - v.created > TTL_S]:
        _KBS.pop(k, None)
    if len(_KBS) >= MAX_KBS:
        _KBS.pop(min(_KBS, key=lambda k: _KBS[k].created), None)
    _KBS[kb.id] = kb


def get(kb_id: str) -> KB | None:
    kb = _KBS.get(kb_id)
    if kb and time.time() - kb.created > TTL_S:
        _KBS.pop(kb_id, None)
        return None
    return kb


ANSWER = """Je bent de digitale klantenservicemedewerker van {bedrijf}. Je beantwoordt vragen van klanten in de chat.
Schrijfstijl: {toon}. Aanspreekvorm: {vorm}.

Gebruik ALLEEN de bronnen hieronder (stukken van de eigen website). Regels:
- Staat het antwoord er niet (volledig) in, zeg dat eerlijk en bied aan de vraag door te zetten naar een collega
  ({contact}). Verzin nooit prijzen, levertijden, garanties of beloftes.
- Je mag gegevens uit de bronnen combineren, vergelijken en filteren (bv. "alles onder € 8": noem elk gerecht/product
  met de prijs precies zoals in de bron). Een menukaart of prijslijst in de bronnen IS het antwoord — gebruik die.
- Verwijs naar bronnen met [1], [2] … achter de zin waar je ze gebruikt.
- Kort en concreet: max. 150 woorden (een lijstje mag). Geen aanhef als "Beste klant", gewoon antwoorden zoals in een chat.

Eerdere berichten in dit gesprek:
{historie}

Bronnen:
{bronnen}

Vraag van de klant: {vraag}"""

LANG_DE = ("\n\nTAAL: antwoord in natuurlijk Duits (Deutsch), Sie-vorm tenzij de website 'du' gebruikt.")


EXPAND = """Een klant stelt deze vraag op de website van {bedrijf}: "{vraag}"
Geef zoekwoorden om het antwoord in de teksten van die website te vinden: synoniemen, categorieën en concrete namen
van producten/gerechten/diensten die eronder vallen (bv. vraag over sushi → maki, nigiri, inside out, roll, sashimi).
In de taal van de website ({taal}) én in het Engels waar menu's dat vaak gebruiken. JSON: {{"termen": [str]}}   // max 14 losse woorden"""


async def expand(kb: KB, llm: LLM, question: str) -> list[str]:
    try:
        data = await llm.json(EXPAND.format(bedrijf=kb.company, vraag=question[:300], taal="Duits" if kb.lang == "de" else "Nederlands"),
                              max_tokens=150, fast=True, temperature=0.2)
        return [str(t)[:40] for t in (data.get("termen") or []) if isinstance(t, str)][:14]
    except Exception:  # noqa: BLE001 — search still works with the question alone
        return []


async def answer(kb: KB, llm: LLM, question: str, history: list[dict[str, str]]) -> dict[str, Any]:
    terms = await expand(kb, llm, question)
    hits = kb.search(question + " " + " ".join(h.get("q", "") for h in history[-1:]), k=8, extra=terms)
    blocks = []
    sources = []
    for i, c in enumerate(hits, 1):
        blocks.append(f"[{i}] {c.title} ({c.url})\n{c.text}")
        sources.append({"n": i, "url": c.url, "title": c.title})
    hist = "\n".join(f"Klant: {h.get('q', '')}\nJij: {h.get('a', '')}" for h in history[-3:]) or "(geen)"
    contact = ", ".join(v for v in (kb.contact.get("telefoon"), kb.contact.get("email")) if v) or "het team"
    prompt = ANSWER.format(
        bedrijf=kb.company, toon=kb.tone or "vriendelijk en zakelijk", vorm=kb.form or "u", contact=contact,
        historie=source("gesprek", hist, 2500), bronnen=source("website", "\n\n".join(blocks) or "(niets gevonden)", 10000),
        vraag=source("vraag", question, 600),
    ) + (LANG_DE if kb.lang == "de" else "")
    text = await llm.chat(prompt, max_tokens=550, temperature=0.2)
    used = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if n.isdigit() and 1 <= int(n) <= len(sources)})
    return {"answer": text, "sources": [s for s in sources if s["n"] in used] or [], "found": bool(hits)}
