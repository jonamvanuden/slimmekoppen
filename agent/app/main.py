"""HTTP API: start a demo run, stream its live log (SSE), collect leads."""

from __future__ import annotations

import asyncio
import contextlib
import csv
import io
import json
import logging
import re
import secrets
from typing import Any

from sse_starlette.sse import EventSourceResponse
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from .admin import overview, skin_of
from .config import settings
from .events import Channels
from .graph import build_graph
from .llm import LLM
from .notify import notify_lead
from . import kb as KBM
from . import profiles as PROFILES
from .catalog import BY_ID, LEGACY, public_catalog
from .prompts import TASK_LABELS
from .runner import Runner
from .i18n import api_msg
from .safety import RateLimiter, UnsafeUrl, assert_public_host, hash_ip, lead_limiter, normalize_website, run_limiter

run_limiter_chat = RateLimiter(60)
from .store import LEAD_STATUSES, make_store
from .tools.documents import ALLOWED_EXT
from .tools.web import close_crawler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("slimmekoppen")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def err(msg: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=status)


def client_ip(request: Request) -> str:
    return (
        request.headers.get("x-real-ip")
        or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "model": settings.model, "llm": bool(settings.deepinfra_api_key)})


async def create_run(request: Request) -> JSONResponse:
    app = request.app.state
    lang = "de" if request.query_params.get("lang") == "de" else "nl"
    E = lambda m, code=400: err(api_msg(lang, m), code)  # noqa: E731
    ip = client_ip(request)
    if ip not in settings.rate_limit_exempt.split(",") and not run_limiter.allow(hash_ip(ip)):
        return E("Je hebt de demo het afgelopen uur al een paar keer gebruikt. Plan gerust een gesprek, dan laten we meer zien!", 429)

    form = await request.form(max_files=1, max_fields=10)
    lang = "de" if (form.get("lang") or request.query_params.get("lang")) == "de" else "nl"
    task = str(form.get("task") or "")
    task = LEGACY.get(task, task)
    if task not in TASK_LABELS and task not in BY_ID and task != "profile":
        return E("Kies een taak.")
    profile_id = str(form.get("profile_id") or "")[:40]
    pre: dict[str, Any] | None = None
    if profile_id:
        pre = PROFILES.get(profile_id)
        if pre is None:  # e.g. after a restart: fall back to the stored profile (without page texts)
            old = await app.store.get_run(profile_id)
            data = ((old or {}).get("result") or {}).get("data") or {}
            if old and data.get("profile"):
                pre = {"website": old["website"], "profile": data["profile"], "pages": [], "quality": data.get("quality")}
        if pre and not (pre.get("quality") or {}).get("ok", True):
            return E("Op deze website staat te weinig informatie voor een demo. Bekijk de verbeterpunten uit de websitescan.")
    try:
        website = normalize_website(str(form.get("website") or (pre or {}).get("website") or ""))
        await assert_public_host(website)
    except UnsafeUrl as e:
        return E(str(e))

    text = str(form.get("text") or "").strip()[:12000]
    upload: tuple[str, bytes] | None = None
    f = form.get("file")
    if f is not None and hasattr(f, "read") and getattr(f, "filename", ""):
        name = str(f.filename)[-120:]
        ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
        if ext not in ALLOWED_EXT:
            return E("Dit bestandstype wordt niet ondersteund. Gebruik pdf, docx, xlsx, txt, eml of een foto.")
        data = await f.read(settings.max_upload_mb * 1024 * 1024 + 1)
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            return E(f"Het bestand is groter dan {settings.max_upload_mb} MB.")
        if data:
            upload = (name, data)
    await form.close()

    needs_input = task == "document" or (task == "reviews" and not settings.google_places_api_key)
    if needs_input and not text and not upload:
        return E("Plak een bericht, beschrijf de taak of upload een document.")

    try:
        utm = json.loads(str(form.get("utm") or "{}"))
        utm = {k: str(v)[:100] for k, v in utm.items() if k in ("source", "medium", "campaign", "content", "ref", "skin")}
        utm["lang"] = lang
    except (ValueError, AttributeError):
        utm = {}

    run_id = secrets.token_urlsafe(12)
    await app.store.create_run({"id": run_id, "task": task, "website": website,
                                "ip_hash": hash_ip(client_ip(request)), "utm": utm,
                                "input_preview": text[:1500] or None, "doc_name": upload[0] if upload else None})
    app.channels.create(run_id, lang)
    app.runner.start(
        run_id,
        {"task": task, "website": website, "user_text": text, "doc_name": upload[0] if upload else "", "lang": lang,
         **({"profile": pre["profile"], "preloaded": True, "_pages": pre["pages"]} if pre else {})},
        upload,
    )
    log.info("run %s started: %s %s", run_id, task, website)
    return JSONResponse({"run_id": run_id, "website": website, "task": task}, status_code=201)


async def catalog(request: Request) -> JSONResponse:
    lang = "de" if request.query_params.get("lang") == "de" else "nl"
    return JSONResponse({"demos": public_catalog(lang, bool(settings.google_places_api_key)),
                         "caps": {"google_places": bool(settings.google_places_api_key), "search": bool(settings.brave_api_key)}})


async def kb_ask(request: Request) -> JSONResponse:
    kb = KBM.get(request.path_params["kb_id"])
    try:
        body = await request.json()
    except ValueError:
        body = {}
    de = (kb.lang if kb else body.get("lang")) == "de"
    if kb is None:
        return err("Deze demo is verlopen. Start hem opnieuw." if not de else "Diese Demo ist abgelaufen. Bitte neu starten.", 404)
    if kb.asked >= KBM.MAX_QUESTIONS or not run_limiter_chat.allow(hash_ip(client_ip(request))):
        return err("Genoeg gevraagd voor een demo — plan gerust een gesprek!" if not de else "Genug Fragen für eine Demo – vereinbaren Sie gern ein Gespräch!", 429)
    q = str(body.get("question") or "").strip()[:500]
    if not q:
        return err("Stel een vraag." if not de else "Bitte eine Frage stellen.")
    history = [h for h in (body.get("history") or [])[-4:] if isinstance(h, dict)]
    kb.asked += 1
    try:
        out = await KBM.answer(kb, request.app.state.runner.llm, q, history)
    except Exception as e:  # noqa: BLE001
        log.warning("kb answer failed: %s", e)
        return err("Even geen antwoord mogelijk, probeer het opnieuw." if not de else "Gerade keine Antwort möglich, bitte erneut versuchen.", 503)
    kb.seq += 1
    with contextlib.suppress(Exception):  # keep the Q&A with the run, visible in /beheer
        await request.app.state.store.add_event(kb.id, kb.seq, {"seq": kb.seq, "t": 0, "kind": "chat", "step": "chat",
                                                                 "message": q, "data": {"answer": out["answer"]}})
    return JSONResponse(out)


async def get_run(request: Request) -> JSONResponse:
    run = await request.app.state.store.get_run(request.path_params["run_id"])
    if not run:
        return err("Niet gevonden", 404)
    return JSONResponse({k: run.get(k) for k in ("id", "status", "task", "website", "company_name", "result", "roi", "error", "duration_ms")})


async def run_events(request: Request) -> Any:
    run_id = request.path_params["run_id"]
    app = request.app.state
    after = int(request.headers.get("last-event-id") or request.query_params.get("after") or -1)
    ch = app.channels.get(run_id)

    async def gen():
        if ch is None:  # finished before a restart: replay from the database
            if not await app.store.get_run(run_id):
                yield {"event": "message", "data": json.dumps({"kind": "error", "message": "Onbekende demo"})}
                return
            for e in await app.store.get_events(run_id):
                if e["seq"] > after:
                    yield {"id": str(e["seq"]), "event": "message", "data": json.dumps(e, ensure_ascii=False)}
            return
        async for e in ch.subscribe(after):
            if await request.is_disconnected():
                return
            yield {"id": str(e["seq"]), "event": "message", "data": json.dumps(e, ensure_ascii=False)}

    return EventSourceResponse(gen(), ping=10, headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"})


async def create_lead(request: Request) -> JSONResponse:
    lang = "de" if request.query_params.get("lang") == "de" else "nl"
    if not lead_limiter.allow(hash_ip(client_ip(request))):
        return err(api_msg(lang, "Te veel aanvragen, probeer het later nog eens."), 429)
    try:
        body = await request.json()
    except ValueError:
        return err("Ongeldige aanvraag")
    lang = "de" if body.get("lang") == "de" else lang
    if body.get("hp"):  # honeypot field
        return JSONResponse({"ok": True})

    def s(key: str, n: int = 200) -> str | None:
        v = str(body.get(key) or "").strip()[:n]
        return v or None

    name, email = s("name", 120), s("email", 200)
    if not name or not email or not EMAIL_RE.match(email):
        return err(api_msg(lang, "Vul je naam en een geldig e-mailadres in."))
    if not body.get("consent"):
        return err(api_msg(lang, "Geef toestemming zodat we contact met je mogen opnemen."))
    roi = body.get("roi") if isinstance(body.get("roi"), dict) else None
    lead = {
        "name": name, "email": email, "phone": s("phone", 40), "company": s("company", 160),
        "website": s("website", 200), "interest": s("interest", 60), "message": s("message", 4000),
        "run_id": s("run_id", 40), "roi": roi, "source": s("source", 120), "preferred": s("preferred", 80),
    }
    store = request.app.state.store
    lead_id = await store.add_lead(lead)
    log.info("lead %s: %s (%s)", lead_id, email, body.get("interest"))

    async def _notify() -> None:
        if await notify_lead(lead):
            await store.mark_notified(lead_id)

    t = asyncio.create_task(_notify())
    request.app.state.bg.add(t)
    t.add_done_callback(request.app.state.bg.discard)
    return JSONResponse({"ok": True, "id": lead_id}, status_code=201)


def _admin(request: Request) -> bool:
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    return bool(settings.admin_token) and secrets.compare_digest(token, settings.admin_token)


def _days(request: Request) -> int:
    try:
        return max(1, min(365, int(request.query_params.get("days", 30))))
    except ValueError:
        return 30


async def admin_overview(request: Request) -> JSONResponse:
    if not _admin(request):
        return err("Niet toegestaan", 401)
    st = request.app.state.store
    days = _days(request)
    data = overview(await st.runs_since(days), await st.list_leads(), days)
    data["notifications"] = {"email": bool(settings.smtp_host and settings.lead_notify_to), "webhook": bool(settings.lead_webhook_url)}
    data["retention_days"] = settings.retention_days
    return JSONResponse(data)


async def admin_runs(request: Request) -> JSONResponse:
    if not _admin(request):
        return err("Niet toegestaan", 401)
    st = request.app.state.store
    q = request.query_params
    runs = await st.runs_since(_days(request))
    lead_by_run = {l["run_id"]: l["id"] for l in await st.list_leads() if l.get("run_id")}
    out = []
    for r in runs:
        if q.get("task") and r.get("task") != q["task"]:
            continue
        if q.get("status") and r.get("status") != q["status"]:
            continue
        if q.get("skin") and skin_of(r) != q["skin"]:
            continue
        if q.get("q") and q["q"].lower() not in f"{r.get('website')} {r.get('company_name')}".lower():
            continue
        out.append({**r, "skin": skin_of(r), "lead_id": lead_by_run.get(r["id"])})
    return JSONResponse({"runs": out[:1000], "total": len(out)})


async def admin_run(request: Request) -> JSONResponse:
    if not _admin(request):
        return err("Niet toegestaan", 401)
    st = request.app.state.store
    rid = request.path_params["run_id"]
    run = await st.get_run(rid)
    if not run:
        return err("Niet gevonden", 404)
    lead = next((l for l in await st.list_leads() if l.get("run_id") == rid), None)
    return JSONResponse({"run": {**run, "skin": skin_of(run)}, "events": await st.get_events(rid), "lead": lead})


async def list_leads(request: Request) -> JSONResponse:
    if not _admin(request):
        return err("Niet toegestaan", 401)
    return JSONResponse({"leads": await request.app.state.store.list_leads(), "statuses": LEAD_STATUSES})


async def update_lead(request: Request) -> JSONResponse:
    if not _admin(request):
        return err("Niet toegestaan", 401)
    try:
        body = await request.json()
    except ValueError:
        return err("Ongeldige aanvraag")
    status = body.get("status")
    if status is not None and status not in LEAD_STATUSES:
        return err("Onbekende status")
    note = body.get("note")
    ok = await request.app.state.store.update_lead(
        int(request.path_params["lead_id"]), status, str(note)[:2000] if note is not None else None
    )
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


async def leads_csv(request: Request) -> Response:
    if not _admin(request):
        return err("Niet toegestaan", 401)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    cols = ["id", "created_at", "status", "name", "email", "phone", "company", "website", "interest", "preferred",
            "message", "source", "run_id", "roi", "note"]
    w.writerow(cols)
    for l in await request.app.state.store.list_leads(100000):
        w.writerow([json.dumps(l[c], ensure_ascii=False) if isinstance(l.get(c), dict) else (l.get(c) or "") for c in cols])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=slimmekoppen-aanvragen.csv"})


@contextlib.asynccontextmanager
async def lifespan(app: Starlette):
    store = make_store(settings.database_url)
    await store.init()
    channels = Channels(store)
    llm = LLM()
    app.state.store = store
    app.state.bg = set()
    app.state.channels = channels
    app.state.runner = Runner(store, channels, llm, build_graph())

    async def purge_loop() -> None:
        while True:
            with contextlib.suppress(Exception):
                await store.purge(settings.retention_days)
            await asyncio.sleep(3600)

    purger = asyncio.create_task(purge_loop())
    if not settings.database_url:
        log.warning("DATABASE_URL not set — using in-memory storage (dev only)")
    try:
        yield
    finally:
        purger.cancel()
        await close_crawler()
        await llm.aclose()
        await store.close()


middleware = []
if settings.cors_origins:
    middleware.append(Middleware(
        CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
        allow_methods=["GET", "POST"], allow_headers=["*"],
    ))

app = Starlette(
    routes=[
        Route("/health", health),
        Route("/runs", create_run, methods=["POST"]),
        Route("/catalog", catalog),
        Route("/kb/{kb_id}/ask", kb_ask, methods=["POST"]),
        Route("/runs/{run_id}", get_run),
        Route("/runs/{run_id}/events", run_events),
        Route("/leads", create_lead, methods=["POST"]),
        Route("/admin/overview", admin_overview),
        Route("/admin/runs", admin_runs),
        Route("/admin/runs/{run_id}", admin_run),
        Route("/admin/leads", list_leads),
        Route("/admin/leads.csv", leads_csv),
        Route("/admin/leads/{lead_id:int}", update_lead, methods=["POST"]),
    ],
    middleware=middleware,
    lifespan=lifespan,
)
