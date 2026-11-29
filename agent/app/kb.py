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

    def search(self, query: str, k: int = 6) -> list[Chunk]:
        q = tokens(query)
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
- Verwijs naar bronnen met [1], [2] … achter de zin waar je ze gebruikt.
- Kort en concreet: max. 120 woorden. Geen aanhef als "Beste klant", gewoon antwoorden zoals in een chat.

Eerdere berichten in dit gesprek:
{historie}

Bronnen:
{bronnen}

Vraag van de klant: {vraag}"""

LANG_DE = ("\n\nTAAL: antwoord in natuurlijk Duits (Deutsch), Sie-vorm tenzij de website 'du' gebruikt.")


async def answer(kb: KB, llm: LLM, question: str, history: list[dict[str, str]]) -> dict[str, Any]:
    hits = kb.search(question + " " + " ".join(h.get("q", "") for h in history[-1:]), k=6)
    blocks = []
    sources = []
    for i, c in enumerate(hits, 1):
        blocks.append(f"[{i}] {c.title} ({c.url})\n{c.text}")
        sources.append({"n": i, "url": c.url, "title": c.title})
    hist = "\n".join(f"Klant: {h.get('q', '')}\nJij: {h.get('a', '')}" for h in history[-3:]) or "(geen)"
    contact = ", ".join(v for v in (kb.contact.get("telefoon"), kb.contact.get("email")) if v) or "het team"
    prompt = ANSWER.format(
        bedrijf=kb.company, toon=kb.tone or "vriendelijk en zakelijk", vorm=kb.form or "u", contact=contact,
        historie=source("gesprek", hist, 2500), bronnen=source("website", "\n\n".join(blocks) or "(niets gevonden)", 7000),
        vraag=source("vraag", question, 600),
    ) + (LANG_DE if kb.lang == "de" else "")
    text = await llm.chat(prompt, max_tokens=450, temperature=0.2)
    used = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if n.isdigit() and 1 <= int(n) <= len(sources)})
    return {"answer": text, "sources": [s for s in sources if s["n"] in used] or [], "found": bool(hits)}
