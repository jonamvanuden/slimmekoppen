"""Persistence for demo runs, their live events and leads. PostgreSQL in production, memory in dev."""

from __future__ import annotations

import json
import time
from typing import Any, Protocol

SCHEMA = """
CREATE TABLE IF NOT EXISTS demo_runs (
    id            TEXT PRIMARY KEY,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ,
    status        TEXT NOT NULL DEFAULT 'queued',
    task          TEXT NOT NULL,
    website       TEXT NOT NULL,
    company_name  TEXT,
    ip_hash       TEXT,
    utm           JSONB,
    result        JSONB,
    roi           JSONB,
    error         TEXT,
    duration_ms   INTEGER
);
CREATE INDEX IF NOT EXISTS demo_runs_created_idx ON demo_runs (created_at DESC);

CREATE TABLE IF NOT EXISTS demo_events (
    run_id   TEXT NOT NULL REFERENCES demo_runs(id) ON DELETE CASCADE,
    seq      INTEGER NOT NULL,
    ts       TIMESTAMPTZ NOT NULL DEFAULT now(),
    event    JSONB NOT NULL,
    PRIMARY KEY (run_id, seq)
);

CREATE TABLE IF NOT EXISTS leads (
    id          BIGSERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    phone       TEXT,
    company     TEXT,
    website     TEXT,
    interest    TEXT,
    message     TEXT,
    run_id      TEXT,
    roi         JSONB,
    source      TEXT,
    status      TEXT NOT NULL DEFAULT 'new'
);
CREATE INDEX IF NOT EXISTS leads_created_idx ON leads (created_at DESC);
ALTER TABLE leads ADD COLUMN IF NOT EXISTS preferred TEXT;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS notified BOOLEAN NOT NULL DEFAULT FALSE;
"""


class Store(Protocol):
    async def init(self) -> None: ...
    async def close(self) -> None: ...
    async def create_run(self, run: dict[str, Any]) -> None: ...
    async def add_event(self, run_id: str, seq: int, event: dict[str, Any]) -> None: ...
    async def finish_run(self, run_id: str, **fields: Any) -> None: ...
    async def get_run(self, run_id: str) -> dict[str, Any] | None: ...
    async def get_events(self, run_id: str) -> list[dict[str, Any]]: ...
    async def add_lead(self, lead: dict[str, Any]) -> int: ...
    async def list_leads(self, limit: int = 200) -> list[dict[str, Any]]: ...
    async def list_runs(self, limit: int = 50) -> list[dict[str, Any]]: ...
    async def stats(self) -> dict[str, Any]: ...
    async def purge(self, days: int) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.events: dict[str, list[dict[str, Any]]] = {}
        self.leads: list[dict[str, Any]] = []

    async def init(self) -> None: ...
    async def close(self) -> None: ...

    async def create_run(self, run: dict[str, Any]) -> None:
        self.runs[run["id"]] = {**run, "status": "queued", "created_at": time.time()}
        self.events[run["id"]] = []

    async def add_event(self, run_id: str, seq: int, event: dict[str, Any]) -> None:
        self.events.setdefault(run_id, []).append(event)

    async def finish_run(self, run_id: str, **fields: Any) -> None:
        self.runs.get(run_id, {}).update(fields)

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.runs.get(run_id)

    async def get_events(self, run_id: str) -> list[dict[str, Any]]:
        return list(self.events.get(run_id, []))

    async def add_lead(self, lead: dict[str, Any]) -> int:
        self.leads.append({**lead, "id": len(self.leads) + 1, "created_at": time.time()})
        return len(self.leads)

    async def list_leads(self, limit: int = 200) -> list[dict[str, Any]]:
        return list(reversed(self.leads))[:limit]

    async def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = sorted(self.runs.values(), key=lambda r: r.get("created_at", 0), reverse=True)[:limit]
        return [{k: r.get(k) for k in ("id", "created_at", "status", "task", "website", "company_name", "duration_ms", "error", "utm")}
                for r in rows]

    async def stats(self) -> dict[str, Any]:
        runs = list(self.runs.values())
        return {
            "runs_total": len(runs),
            "runs_done": sum(r.get("status") == "done" for r in runs),
            "leads_total": len(self.leads),
        }

    async def mark_notified(self, lead_id: int) -> None:
        for l in self.leads:
            if l["id"] == lead_id:
                l["notified"] = True

    async def purge(self, days: int) -> None:
        cutoff = time.time() - days * 86400
        for rid in [k for k, v in self.runs.items() if v.get("created_at", 0) < cutoff]:
            self.runs.pop(rid, None)
            self.events.pop(rid, None)


class PgStore:
    def __init__(self, dsn: str) -> None:
        from psycopg_pool import AsyncConnectionPool

        self.pool = AsyncConnectionPool(dsn, min_size=1, max_size=8, open=False)

    async def init(self) -> None:
        await self.pool.open()
        async with self.pool.connection() as c:
            await c.execute(SCHEMA)

    async def close(self) -> None:
        await self.pool.close()

    async def create_run(self, run: dict[str, Any]) -> None:
        async with self.pool.connection() as c:
            await c.execute(
                "INSERT INTO demo_runs (id, task, website, ip_hash, utm) VALUES (%s, %s, %s, %s, %s)",
                (run["id"], run["task"], run["website"], run.get("ip_hash"), json.dumps(run.get("utm") or {})),
            )

    async def add_event(self, run_id: str, seq: int, event: dict[str, Any]) -> None:
        async with self.pool.connection() as c:
            await c.execute(
                "INSERT INTO demo_events (run_id, seq, event) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (run_id, seq, json.dumps(event, ensure_ascii=False)),
            )

    async def finish_run(self, run_id: str, **fields: Any) -> None:
        allowed = {"status", "company_name", "result", "roi", "error", "duration_ms"}
        sets, vals = [], []
        for k, v in fields.items():
            if k not in allowed:
                continue
            sets.append(f"{k} = %s")
            vals.append(json.dumps(v, ensure_ascii=False) if k in ("result", "roi") else v)
        if fields.get("status") in ("done", "error"):
            sets.append("finished_at = now()")
        if not sets:
            return
        async with self.pool.connection() as c:
            await c.execute(f"UPDATE demo_runs SET {', '.join(sets)} WHERE id = %s", (*vals, run_id))

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        async with self.pool.connection() as c:
            cur = await c.execute(
                "SELECT id, status, task, website, company_name, result, roi, error, duration_ms FROM demo_runs WHERE id = %s",
                (run_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        keys = ["id", "status", "task", "website", "company_name", "result", "roi", "error", "duration_ms"]
        return dict(zip(keys, row))

    async def get_events(self, run_id: str) -> list[dict[str, Any]]:
        async with self.pool.connection() as c:
            cur = await c.execute("SELECT event FROM demo_events WHERE run_id = %s ORDER BY seq", (run_id,))
            return [r[0] for r in await cur.fetchall()]

    async def add_lead(self, lead: dict[str, Any]) -> int:
        async with self.pool.connection() as c:
            cur = await c.execute(
                """INSERT INTO leads (name, email, phone, company, website, interest, message, run_id, roi, source, preferred)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (
                    lead["name"], lead["email"], lead.get("phone"), lead.get("company"), lead.get("website"),
                    lead.get("interest"), lead.get("message"), lead.get("run_id"),
                    json.dumps(lead.get("roi") or {}), lead.get("source"), lead.get("preferred"),
                ),
            )
            row = await cur.fetchone()
            return int(row[0])

    async def list_leads(self, limit: int = 200) -> list[dict[str, Any]]:
        async with self.pool.connection() as c:
            cur = await c.execute(
                """SELECT id, created_at, name, email, phone, company, website, interest, message, run_id, roi, source, status,
                          preferred, notified
                   FROM leads ORDER BY created_at DESC LIMIT %s""",
                (limit,),
            )
            cols = [d.name for d in cur.description]
            return [
                {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in zip(cols, r)}
                for r in await cur.fetchall()
            ]

    async def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        async with self.pool.connection() as c:
            cur = await c.execute(
                """SELECT id, created_at, status, task, website, company_name, duration_ms, error, utm
                   FROM demo_runs ORDER BY created_at DESC LIMIT %s""",
                (limit,),
            )
            cols = [d.name for d in cur.description]
            return [
                {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in zip(cols, r)}
                for r in await cur.fetchall()
            ]

    async def mark_notified(self, lead_id: int) -> None:
        async with self.pool.connection() as c:
            await c.execute("UPDATE leads SET notified = TRUE WHERE id = %s", (lead_id,))

    async def stats(self) -> dict[str, Any]:
        async with self.pool.connection() as c:
            cur = await c.execute(
                """SELECT
                     (SELECT count(*) FROM demo_runs),
                     (SELECT count(*) FROM demo_runs WHERE status = 'done'),
                     (SELECT count(*) FROM leads)"""
            )
            runs, done, leads = await cur.fetchone()
        return {"runs_total": runs, "runs_done": done, "leads_total": leads}

    async def purge(self, days: int) -> None:
        # Leads are kept (they asked to be contacted); demo content is not.
        async with self.pool.connection() as c:
            await c.execute("DELETE FROM demo_runs WHERE created_at < now() - make_interval(days => %s)", (days,))


def make_store(dsn: str) -> Store:
    return PgStore(dsn) if dsn else MemoryStore()
