"""Runs step 1 (company analysis) and then EVERY demo once, against the local agent on the server.

    cd /srv/slimmekoppen/agent && .venv/bin/python ../e2e/all_demos.py [website] [lang]

Run by the manual "Live E2E (pre-release)" workflow (.github/workflows/e2e.yml), not on every deploy.
Talks to 127.0.0.1:8010 directly (exempt from the per-IP rate limit). Costs one LLM run per demo.
Prints, per demo: status, duration, title and the first lines of the result, then a summary table.
Exit code 1 if any demo failed or delivered an empty result.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time

import httpx

AGENT = os.environ.get("AGENT", "http://127.0.0.1:8010")
SITE = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DEMO_SITE")) or "svmbouw.nl"
LANG = (sys.argv[2] if len(sys.argv) > 2 else os.environ.get("DEMO_LANG")) or "nl"
PARALLEL = int(os.environ.get("PARALLEL", "3"))
ONLY = [x.strip() for x in os.environ.get("ONLY", "").split(",") if x.strip()]
ASK = [q.strip() for q in os.environ.get("ASK", "").split(";") if q.strip()]  # extra questions for own_agent
FULL = os.environ.get("FULL_TIMELINE") == "1" or bool(ONLY)  # with a few demos, show every log line

SAMPLE_DOC = (
    "FACTUUR 2026-0412\nVan: Groothandel Bouwmaterialen De Vries BV, Industrieweg 12, 8263 AB Kampen\n"
    "Aan: SVM Bouw & Renovatie\nFactuurdatum: 14-11-2026 · Vervaldatum: 14-12-2026\n"
    "12 x Gipsplaat 2600x1200x12,5 mm à € 9,85 = € 118,20\n4 x Isolatieplaat PIR 60 mm à € 24,50 = € 98,00\n"
    "1 x Bezorging = € 45,00\nSubtotaal € 261,20 · Btw 21% € 54,85 · Totaal € 316,05\nIBAN NL00 BANK 0000 0000 00"
)
SAMPLE_REVIEWS = (
    "★★★★★ Jan: Badkamer in 3 weken helemaal verbouwd, netjes opgeleverd.\n"
    "★★☆☆☆ Petra: Werk was goed maar ze kwamen twee keer niet op de afgesproken dag.\n"
    "★★★★☆ Ahmed: Prima prijs-kwaliteit, communicatie kon iets sneller."
)


async def follow(c: httpx.AsyncClient, run_id: str) -> tuple[str, dict, list[dict]]:
    """Read the SSE stream until done/error. Returns (status, result, events)."""
    events: list[dict] = []
    result: dict = {}
    async with c.stream("GET", f"{AGENT}/runs/{run_id}/events", timeout=httpx.Timeout(10, read=300)) as r:
        async for line in r.aiter_lines():
            if not line.startswith("data:"):
                continue
            try:
                e = json.loads(line[5:].strip())
            except json.JSONDecodeError:
                continue
            events.append(e)
            if e.get("kind") == "result":
                result = (e.get("data") or {}).get("result") or {}
            if e.get("kind") in ("done", "error"):
                return e["kind"], result, events
    return "closed", result, events


async def start(c: httpx.AsyncClient, task: str, **form: str) -> str:
    r = await c.post(f"{AGENT}/runs", data={"task": task, "lang": LANG, "utm": json.dumps({"source": "all_demos"}), **form})
    if r.status_code >= 300:
        raise RuntimeError(f"start {task}: HTTP {r.status_code} {r.text[:200]}")
    return r.json()["run_id"]


def max_gap(events: list[dict]) -> float:
    """Longest silence in the live log (seconds): visitors think it's dead when this gets long."""
    ts = [e.get("t", 0) / 1000 for e in events]
    return max((b - a for a, b in zip(ts, ts[1:])), default=0.0)


def timeline(events: list[dict], only_steps: bool = False) -> str:
    out = []
    for e in events:
        if only_steps and e.get("kind") not in ("step", "warn", "error", "queue"):
            continue
        t = e.get("t", 0) / 1000
        out.append(f"    {t:6.1f}s {e.get('kind', ''):<6} {str(e.get('message', ''))[:150]}")
    return "\n".join(out)


def preview(result: dict, n: int = 9) -> str:
    md = (result.get("markdown") or "").strip().splitlines()
    return "\n".join("      " + x[:160] for x in md[:n] if x.strip())


async def run_demo(c: httpx.AsyncClient, sem: asyncio.Semaphore, demo: dict, profile_id: str, report: list) -> None:
    async with sem:
        t0 = time.time()
        text = (SAMPLE_REVIEWS if demo["id"] == "reviews" else SAMPLE_DOC) if demo["input"] == "required" else ""
        row = {"id": demo["id"], "status": "?", "secs": 0, "title": "", "note": "", "gap": 0}
        try:
            rid = await start(c, demo["id"], profile_id=profile_id, website=SITE, text=text)
            status, result, events = await follow(c, rid)
            row.update(status=status, title=result.get("title", ""), secs=round(time.time() - t0), gap=round(max_gap(events), 1))
            warns = [e["message"] for e in events if e.get("kind") in ("warn", "error")]
            facts = [e["message"] for e in events if e.get("kind") == "fact"][:4]
            kind = result.get("kind")
            data = result.get("data") or {}
            if status == "done" and not (result.get("markdown") or "").strip():
                row["status"] = "empty"
            if kind == "quote_doc":
                lines = data.get("lines") or []
                row["note"] = f"{len(lines)} regels, {sum(1 for x in lines if x.get('prijs') is None)} zonder prijs"
            if kind == "agent" and data.get("kb_id"):
                notes = []
                for q in (data.get("suggestions") or ["Wat kost het?"])[:1] + ASK:
                    a = await c.post(f"{AGENT}/kb/{data['kb_id']}/ask", json={"question": q, "history": [], "lang": LANG}, timeout=60)
                    ans = a.json() if a.status_code == 200 else {"answer": f"HTTP {a.status_code}"}
                    srcs = ", ".join(x.get("url", "") for x in ans.get("sources") or [])
                    notes.append(f"\n      Q: {q}\n      A: {ans.get('answer', '')}\n      bronnen: {srcs or '-'}")
                pages = ", ".join(p.get("url", "") for p in data.get("page_list") or [])
                row["note"] = f"{data.get('chunks')} blokken uit {data.get('pages')} pagina's: {pages}" + "".join(notes)
            if kind == "campaign":
                row["note"] = f"landing: {(data.get('landing') or {}).get('kop', '')[:80]!r}"
            print(f"\n■ {demo['id']} — {status} in {row['secs']}s — {row['title']}  (run {rid}) · longest silence {row['gap']}s")
            print(timeline(events, only_steps=not FULL))
            for f in facts:
                print(f"    • {f[:170]}")
            for w in warns[:4]:
                print(f"    ! {w[:170]}")
            if row["note"]:
                print(f"    → {row['note']}")
            print(preview(result))
        except Exception as e:  # noqa: BLE001
            row.update(status="crash", note=str(e)[:200], secs=round(time.time() - t0))
            print(f"\n■ {demo['id']} — CRASH: {e}")
        report.append(row)


async def main() -> int:
    async with httpx.AsyncClient(timeout=30) as c:
        cat = (await c.get(f"{AGENT}/catalog", params={"lang": LANG})).json()["demos"]
        print(f"catalog: {len(cat)} demos · site {SITE} · lang {LANG}")
        t0 = time.time()
        pid = await start(c, "profile", website=SITE, text="")
        status, result, events = await follow(c, pid)
        print(f"step 1 run {pid} · longest silence {max_gap(events):.1f}s:\n" + timeline(events))
        if status != "done" or result.get("kind") != "profile":
            print("step 1 failed:", status)
            return 1
        data = result["data"]
        p = data["profile"]
        q = data.get("quality") or {}
        print(f"\n■ informatiescore {q.get('score')}/100 · {q.get('pages')} pagina's · {q.get('words')} woorden · ok={q.get('ok')}")
        if not q.get("ok", True):
            print("  website too thin → website scan instead of demos:\n" + preview(result, 30))
            print(f"\n{SITE} has too little information for demos — pick another site (DEMO_SITE / demo_site input).")
            return 1
        print(f"\n■ step 1 in {round(time.time() - t0)}s — {p.get('bedrijfsnaam')} · {p.get('sector')} · {p.get('plaats')} · {len(data['pages'])} pagina's")
        print(f"    {data.get('summary', '')[:300]}")
        for r in data["recommendations"]:
            print(f"    {r['score']:>3}  {r['id']:<15} {r['title'][:70]}")

        sem = asyncio.Semaphore(PARALLEL)
        report: list[dict] = []
        demos = [d for d in cat if not ONLY or d["id"] in ONLY]
        await asyncio.gather(*(run_demo(c, sem, d, pid, report) for d in demos))

    print("\n" + "=" * 78)
    bad = 0
    for r in sorted(report, key=lambda r: r["id"]):
        good = r["status"] == "done"
        bad += not good
        print(f"{'✓' if good else '✗'} {r['id']:<15} {r['status']:<6} {r['secs']:>4}s  silence ≤{r.get('gap', 0):>5}s  {r['title'][:52]}")
    print(f"{len(report) - bad}/{len(report)} demos OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
