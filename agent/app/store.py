"""Persistence for demo runs, their live events and leads. PostgreSQL in production, memory in dev.

Retention: after RETENTION_DAYS the *content* of a demo (visitor input, result, live log) is removed,
the row itself stays so statistics keep working. Leads are kept until you delete them.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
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
ALTER TABLE demo_runs ADD COLUMN IF NOT EXISTS input_preview TEXT;
ALTER TABLE demo_runs ADD COLUMN IF NOT EXISTS doc_name TEXT;
ALTER TABLE demo_runs ADD COLUMN IF NOT EXISTS scrubbed BOOLEAN NOT NULL DEFAULT FALSE;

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
ALTER TABLE leads ADD COLUMN IF NOT EXISTS note TEXT;
"""

RUN_LIST_COLS = ["id", "created_at", "finished_at", "status", "task", "website", "company_name", "duration_ms",
                 "error", "utm", "doc_name", "scrubbed"]
RUN_FULL_COLS = RUN_LIST_COLS + ["result", "roi", "input_preview"]
LEAD_COLS = ["id", "created_at", "name", "email", "phone", "company", "website", "interest", "message", "run_id",
             "roi", "source", "status", "preferred", "notified", "note"]
LEAD_STATUSES = ("new", "contacted", "meeting", "won", "lost")


def _iso(v: Any) -> Any:
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc).isoformat()
    if isinstance(v, float) and v > 1e9:  # memory store timestamps
        return datetime.fromtimestamp(v, timezone.utc).isoformat()
    return v


class Store(Protocol):
    async def init(self) -> None: ...
    async def close(self) -> None: ...
    async def create_run(self, run: dict[str, Any]) -> None: ...
    async def add_event(self, run_id: str, seq: int, event: dict[str, Any]) -> None: ...
    async def finish_run(self, run_id: str, **fields: Any) -> None: ...
    async def get_run(self, run_id: str) -> dict[str, Any] | None: ...
    async def get_events(self, run_id: str) -> list[dict[str, Any]]: ...
    async def runs_since(self, days: int) -> list[dict[str, Any]]: ...
    async def add_lead(self, lead: dict[str, Any]) -> int: ...
    async def list_leads(self, limit: int = 1000) -> list[dict[str, Any]]: ...
    async def update_lead(self, lead_id: int, status: str | None, note: str | None) -> bool: ...
    async def mark_notified(self, lead_id: int) -> None: ...
    async def purge(self, days: int) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.events: dict[str, list[dict[str, Any]]] = {}
        self.leads: list[dict[str, Any]] = []

    async def init(self) -> None: ...
    async def close(self) -> None: ...

    async def create_run(self, run: dict[str, Any]) -> None:
        self.runs[run["id"]] = {**run, "status": "queued", "created_at": time.time(), "scrubbed": False}
        self.events[run["id"]] = []

    async def add_event(self, run_id: str, seq: int, event: dict[str, Any]) -> None:
        self.events.setdefault(run_id, []).append(event)

    async def finish_run(self, run_id: str, **fields: Any) -> None:
        r = self.runs.get(run_id)
        if r is not None:
            r.update(fields)
            if fields.get("status") in ("done", "error"):
                r["finished_at"] = time.time()

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        r = self.runs.get(run_id)
        return {k: _iso(r.get(k)) for k in RUN_FULL_COLS} if r else None

    async def get_events(self, run_id: str) -> list[dict[str, Any]]:
        return list(self.events.get(run_id, []))

    async def runs_since(self, days: int) -> list[dict[str, Any]]:
        cutoff = time.time() - days * 86400
        rows = sorted((r for r in self.runs.values() if r["created_at"] >= cutoff), key=lambda r: r["created_at"], reverse=True)
        return [{k: _iso(r.get(k)) for k in RUN_LIST_COLS} for r in rows]

    async def add_lead(self, lead: dict[str, Any]) -> int:
        lid = len(self.leads) + 1
        self.leads.append({**lead, "id": lid, "created_at": time.time(), "status": "new", "notified": False})
        return lid

    async def list_leads(self, limit: int = 1000) -> list[dict[str, Any]]:
        return [{k: _iso(l.get(k)) for k in LEAD_COLS} for l in reversed(self.leads)][:limit]

    async def update_lead(self, lead_id: int, status: str | None, note: str | None) -> bool:
        for l in self.leads:
            if l["id"] == lead_id:
                if status:
                    l["status"] = status
                if note is not None:
                    l["note"] = note
                return True
        return False

    async def mark_notified(self, lead_id: int) -> None:
        for l in self.leads:
            if l["id"] == lead_id:
                l["notified"] = True

    async def purge(self, days: int) -> None:
        cutoff = time.time() - days * 86400
        for rid, r in self.runs.items():
            if r["created_at"] < cutoff and not r.get("scrubbed"):
                r.update(result=None, input_preview=None, scrubbed=True)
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

    async def _rows(self, sql: str, args: tuple[Any, ...], cols: list[str]) -> list[dict[str, Any]]:
        async with self.pool.connection() as c:
            cur = await c.execute(sql, args)
            return [{k: _iso(v) for k, v in zip(cols, r)} for r in await cur.fetchall()]

    async def create_run(self, run: dict[str, Any]) -> None:
        async with self.pool.connection() as c:
            await c.execute(
                """INSERT INTO demo_runs (id, task, website, ip_hash, utm, input_preview, doc_name)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (run["id"], run["task"], run["website"], run.get("ip_hash"), json.dumps(run.get("utm") or {}),
                 run.get("input_preview"), run.get("doc_name")),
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
        rows = await self._rows(f"SELECT {', '.join(RUN_FULL_COLS)} FROM demo_runs WHERE id = %s", (run_id,), RUN_FULL_COLS)
        return rows[0] if rows else None

    async def get_events(self, run_id: str) -> list[dict[str, Any]]:
        async with self.pool.connection() as c:
            cur = await c.execute("SELECT event FROM demo_events WHERE run_id = %s ORDER BY seq", (run_id,))
            return [r[0] for r in await cur.fetchall()]

    async def runs_since(self, days: int) -> list[dict[str, Any]]:
        return await self._rows(
            f"""SELECT {', '.join(RUN_LIST_COLS)} FROM demo_runs
                WHERE created_at >= now() - make_interval(days => %s) ORDER BY created_at DESC LIMIT 5000""",
            (days,), RUN_LIST_COLS,
        )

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

    async def list_leads(self, limit: int = 1000) -> list[dict[str, Any]]:
        return await self._rows(
            f"SELECT {', '.join(LEAD_COLS)} FROM leads ORDER BY created_at DESC LIMIT %s", (limit,), LEAD_COLS
        )

    async def update_lead(self, lead_id: int, status: str | None, note: str | None) -> bool:
        async with self.pool.connection() as c:
            cur = await c.execute(
                "UPDATE leads SET status = COALESCE(%s, status), note = COALESCE(%s, note) WHERE id = %s",
                (status, note, lead_id),
            )
            return cur.rowcount > 0

    async def mark_notified(self, lead_id: int) -> None:
        async with self.pool.connection() as c:
            await c.execute("UPDATE leads SET notified = TRUE WHERE id = %s", (lead_id,))

    async def purge(self, days: int) -> None:
        async with self.pool.connection() as c:
            await c.execute(
                """DELETE FROM demo_events WHERE run_id IN (
                     SELECT id FROM demo_runs WHERE created_at < now() - make_interval(days => %s) AND NOT scrubbed)""",
                (days,),
            )
            await c.execute(
                """UPDATE demo_runs SET result = NULL, input_preview = NULL, scrubbed = TRUE
                   WHERE created_at < now() - make_interval(days => %s) AND NOT scrubbed""",
                (days,),
            )


def make_store(dsn: str) -> Store:
    return PgStore(dsn) if dsn else MemoryStore()
