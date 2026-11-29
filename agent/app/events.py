"""Live event channel per run: history + fan-out to SSE subscribers, persisted to the store."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, AsyncIterator

from .i18n import translate
from .store import Store

log = logging.getLogger(__name__)

TERMINAL = {"done", "error"}


class RunChannel:
    def __init__(self, run_id: str, store: Store, lang: str = "nl") -> None:
        self.run_id = run_id
        self.lang = lang
        self.store = store
        self.started = time.monotonic()
        self.history: list[dict[str, Any]] = []
        self.subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self.closed = False
        self.current_step: str | None = None
        self.step_label = ""
        self.last_emit = time.monotonic()

    async def emit(self, kind: str, message: str = "", **data: Any) -> dict[str, Any]:
        event = {
            "seq": len(self.history),
            "t": int((time.monotonic() - self.started) * 1000),
            "kind": kind,
            "step": data.pop("step", self.current_step),
            "message": translate(self.lang, message),
            **({"data": data} if data else {}),
        }
        self.history.append(event)
        self.last_emit = time.monotonic()
        for q in list(self.subscribers):
            q.put_nowait(event)
        try:
            await self.store.add_event(self.run_id, event["seq"], event)
        except Exception as e:  # noqa: BLE001 — the live view matters more than the log row
            log.warning("could not persist event: %s", e)
        if kind in TERMINAL:
            self.closed = True
        return event

    async def step(self, key: str, label: str) -> None:
        self.current_step = key
        self.step_label = translate(self.lang, label)
        await self.emit("step", label, step=key, status="start")

    async def step_done(self, summary: str = "") -> None:
        await self.emit("step", summary, status="done")

    async def subscribe(self, after: int = -1) -> AsyncIterator[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.subscribers.add(q)
        try:
            for e in self.history:
                if e["seq"] > after:
                    yield e
                    after = e["seq"]
            if self.closed:
                return
            while True:
                e = await q.get()
                if e["seq"] <= after:
                    continue
                after = e["seq"]
                yield e
                if e["kind"] in TERMINAL:
                    return
        finally:
            self.subscribers.discard(q)


class Channels:
    """Keeps channels of recent runs in memory; older runs are replayed from the store."""

    def __init__(self, store: Store, keep: int = 300) -> None:
        self.store = store
        self.keep = keep
        self._channels: dict[str, RunChannel] = {}

    def create(self, run_id: str, lang: str = "nl") -> RunChannel:
        ch = RunChannel(run_id, self.store, lang)
        self._channels[run_id] = ch
        if len(self._channels) > self.keep:
            for rid in list(self._channels)[: len(self._channels) - self.keep]:
                if self._channels[rid].closed:
                    self._channels.pop(rid, None)
        return ch

    def get(self, run_id: str) -> RunChannel | None:
        return self._channels.get(run_id)
