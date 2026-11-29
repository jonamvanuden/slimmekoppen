"""Starts runs in the background with a global concurrency cap and a hard timeout."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from .config import settings
from .events import Channels
from .i18n import LANG_NOTE
from .live import BeatLLM
from .llm import LLM, LangLLM
from .store import Store

log = logging.getLogger(__name__)


class Runner:
    def __init__(self, store: Store, channels: Channels, llm: LLM, graph: Any) -> None:
        self.store = store
        self.channels = channels
        self.llm = llm
        self.graph = graph
        self.sem = asyncio.Semaphore(settings.max_concurrent_runs)
        self.waiting = 0
        self.tasks: set[asyncio.Task[None]] = set()

    def start(self, run_id: str, state: dict[str, Any], upload: tuple[str, bytes] | None) -> None:
        t = asyncio.create_task(self._run(run_id, state, upload))
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    async def _run(self, run_id: str, state: dict[str, Any], upload: tuple[str, bytes] | None) -> None:
        pages = list(state.pop("_pages", None) or [])
        lang = state.get("lang", "nl")
        ch = self.channels.get(run_id) or self.channels.create(run_id, lang)
        llm = BeatLLM(LangLLM(self.llm, LANG_NOTE[lang]) if lang in LANG_NOTE else self.llm, ch)
        if self.sem.locked():
            self.waiting += 1
            await ch.emit("queue", f"Even geduld: er {'is' if self.waiting == 1 else 'zijn'} {self.waiting} demo('s) voor je bezig…")
        async with self.sem:
            if self.waiting:
                self.waiting -= 1
            started = time.monotonic()
            await self.store.finish_run(run_id, status="running")
            try:
                final = await asyncio.wait_for(
                    self.graph.ainvoke(
                        {**state, "has_upload": upload is not None},
                        config={
                            "configurable": {"channel": ch, "llm": llm, "upload": upload, "run_id": run_id,
                                             "pages": pages},
                            "recursion_limit": 30,
                        },
                    ),
                    timeout=settings.run_timeout_s,
                )
                ms = int((time.monotonic() - started) * 1000)
                await self.store.finish_run(
                    run_id,
                    status="done",
                    company_name=(final.get("profile") or {}).get("bedrijfsnaam"),
                    result=final.get("result"),
                    roi=final.get("roi"),
                    duration_ms=ms,
                )
                await ch.emit("done", "Klaar", duration_ms=ms)
            except asyncio.TimeoutError:
                await self._fail(run_id, ch, "Dit duurde langer dan verwacht. Probeer het nog eens of met een kortere tekst.")
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ == "UserFacingError":
                    await self._fail(run_id, ch, str(e))
                    return
                log.exception("run %s failed", run_id)
                await self._fail(run_id, ch, f"Er ging iets mis: {str(e)[:200]}")

    async def _fail(self, run_id: str, ch, message: str) -> None:
        await self.store.finish_run(run_id, status="error", error=message)
        await ch.emit("error", message)
