#!/usr/bin/env bash
# External probes, run on the server by the "Live E2E (pre-release)" workflow — not on every deploy:
# how fast the language model answers right now, and whether TenderNed / TED respond from this server.
set -uo pipefail
ROOT=/srv/slimmekoppen

# ------------------------------------------------------------------ how fast is the language model right now?
cd "$ROOT/agent" && timeout 120 .venv/bin/python - <<'PY' || true
import asyncio, os, time
for line in open(".env", encoding="utf-8"):  # same values the service gets via EnvironmentFile
    k, sep, v = line.strip().partition("=")
    if sep and k and not k.startswith("#"):
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
from app.config import settings
from app.llm import LLM
async def main():
    print(f"   LLM model: {settings.model} · fast model: {settings.fast_model or '(same)'}")
    llm = LLM()
    for fast in (False, True) if settings.fast_model else (False,):
        t = time.monotonic()
        try:
            out = await llm.chat("Schrijf 120 woorden over een schoonmaakbedrijf in Utrecht.", max_tokens=220, fast=fast)
            dt = time.monotonic() - t
            print(f"   LLM probe ({'fast' if fast else 'main'}): {dt:.1f}s for ~{len(out.split())} words ≈ {len(out.split()) * 1.6 / dt:.0f} tokens/s")
        except Exception as e:
            print(f"   LLM probe failed: {e}")
    await llm.aclose()
asyncio.run(main())
PY
cd "$ROOT"

# ------------------------------------------------------------------ probe the public opportunity sources from this server
cd "$ROOT/agent" && timeout 60 .venv/bin/python - <<'PY' || true
import asyncio, httpx
from app.tools import tenders as T
async def main():
    async with httpx.AsyncClient(headers={"User-Agent": T.UA, "Accept": "application/json"}, timeout=20) as c:
        items, total = await T.tenderned(c, "schoonmaak")
        print(f"   probe TenderNed 'schoonmaak': {total} publicaties, {len(items)} open" + (f" — e.g. {items[0].title[:60]} (sluit {items[0].deadline})" if items else ""))
        for country, kw, cpv, lang in (("NLD", ["schoonmaak"], ["90910000"], "nld"), ("DEU", ["Reinigung"], ["90910000"], "deu")):
            items, total, q = await T.ted(c, country, kw, cpv, lang)
            print(f"   probe TED {country}: {len(items)} items (total {total}) query={q!r}" + (f" — e.g. {items[0].title[:60]} | {items[0].buyer[:40]} | {items[0].deadline}" if items else ""))
asyncio.run(main())
PY
cd "$ROOT"
