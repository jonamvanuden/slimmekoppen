"""Keep the live log moving while the language model works.

Two things, both honest:
- Live: while the model streams its JSON answer, every finished value of a watched key ("naam", "titel", …)
  becomes a log line right away ("Gevonden: Offertes opstellen"), long before the whole answer is done;
- BeatLLM: wraps a run's LLM; if a call is busy and the log has been quiet for a few seconds, a heartbeat line
  says which step is still running and for how long ("Nog bezig: werkprocessen afleiden (16 s)…").
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any, Awaitable, Callable

Emit = Callable[[str], Awaitable[None]]


class Live:
    def __init__(self, emit: Emit, watch: dict[str, str], max_lines: int = 14) -> None:
        self.emit = emit
        self.watch = watch
        self.max_lines = max_lines
        self._re = re.compile(r'"(' + "|".join(map(re.escape, watch)) + r')"\s*:\s*"((?:[^"\\]|\\.)*)"') if watch else None
        self._pos = 0
        self._lines = 0
        self._seen: set[str] = set()

    async def on_text(self, text: str) -> None:
        """Called with the answer so far (streaming). Emits each newly completed watched value once."""
        if not self._re:
            return
        for m in self._re.finditer(text, self._pos):
            self._pos = m.end()
            try:
                value = json.loads(f'"{m.group(2)}"')
            except ValueError:
                value = m.group(2)
            value = " ".join(str(value).split())[:110]
            if not value or value.lower() in ("null", "none") or value in self._seen or self._lines >= self.max_lines:
                continue
            self._seen.add(value)
            self._lines += 1
            try:
                await self.emit(self.watch[m.group(1)].format(v=value))
            except Exception:  # noqa: BLE001 — the log must never break the work
                pass


class Heartbeat:
    """async with Heartbeat(ch): … — while the block runs and the log is quiet for `every` s, say the step is still busy."""

    def __init__(self, ch: Any, every: float = 7.0) -> None:
        self.ch = ch
        self.every = every
        self._task: asyncio.Task | None = None

    async def _beat(self, t0: float) -> None:
        while True:
            await asyncio.sleep(1.0)
            now = time.monotonic()
            if now - getattr(self.ch, "last_emit", now) >= self.every:
                label = (getattr(self.ch, "step_label", "") or "").strip().rstrip(".…")
                label = label[:1].lower() + label[1:] if label else ""
                s = int(now - t0)
                msg = (f"Noch dabei: {label} ({s} s)…" if label else f"Noch dabei ({s} s)…") if self.ch.lang == "de" \
                    else (f"Nog bezig: {label} ({s} s)…" if label else f"Nog bezig ({s} s)…")
                try:
                    await self.ch.emit("log", msg, beat=True)
                except Exception:  # noqa: BLE001
                    pass

    async def __aenter__(self) -> "Heartbeat":
        self._task = asyncio.create_task(self._beat(time.monotonic()))
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._task:
            self._task.cancel()


class BeatLLM:
    """Same interface as LLM. While a call runs and the run's log is quiet for `every` seconds, says it's still busy."""

    def __init__(self, inner: Any, ch: Any, every: float = 7.0) -> None:
        self.inner = inner
        self.ch = ch
        self.every = every

    async def _with_beat(self, coro: Awaitable[Any]) -> Any:
        async with Heartbeat(self.ch, self.every):
            return await coro

    async def chat(self, prompt: str, **kw: Any) -> str:
        return await self._with_beat(self.inner.chat(prompt, **kw))

    async def json(self, prompt: str, **kw: Any) -> dict[str, Any]:
        return await self._with_beat(self.inner.json(prompt, **kw))
