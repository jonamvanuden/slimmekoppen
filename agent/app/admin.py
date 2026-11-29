"""Numbers for the /beheer dashboard, computed from raw rows (volumes are small)."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Amsterdam")


def _day(iso: str | None) -> date | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso).astimezone(TZ).date()
    except ValueError:
        return None


def skin_of(run: dict[str, Any]) -> str:
    utm = run.get("utm") or {}
    return (utm.get("skin") if isinstance(utm, dict) else None) or "—"


def overview(runs: list[dict[str, Any]], leads: list[dict[str, Any]], days: int) -> dict[str, Any]:
    today = datetime.now(TZ).date()
    start = today - timedelta(days=days - 1)
    leads_in = [l for l in leads if (_day(l.get("created_at")) or today) >= start]
    lead_by_run = {l["run_id"]: l for l in leads if l.get("run_id")}

    done = [r for r in runs if r.get("status") == "done"]
    errors = [r for r in runs if r.get("status") == "error"]
    durations = [r["duration_ms"] for r in done if r.get("duration_ms")]
    converted = [r for r in runs if r["id"] in lead_by_run]

    daily: dict[date, dict[str, int]] = {start + timedelta(days=i): {"runs": 0, "done": 0, "leads": 0} for i in range(days)}
    for r in runs:
        d = _day(r.get("created_at"))
        if d in daily:
            daily[d]["runs"] += 1
            daily[d]["done"] += r.get("status") == "done"
    for l in leads_in:
        d = _day(l.get("created_at"))
        if d in daily:
            daily[d]["leads"] += 1

    def group(key) -> list[dict[str, Any]]:
        g: dict[str, dict[str, int]] = defaultdict(lambda: {"runs": 0, "done": 0, "errors": 0, "leads": 0})
        for r in runs:
            k = key(r)
            g[k]["runs"] += 1
            g[k]["done"] += r.get("status") == "done"
            g[k]["errors"] += r.get("status") == "error"
            g[k]["leads"] += r["id"] in lead_by_run
        return sorted(({"key": k, **v} for k, v in g.items()), key=lambda x: -x["runs"])

    return {
        "period_days": days,
        "kpis": {
            "runs": len(runs),
            "done": len(done),
            "errors": len(errors),
            "success_rate": round(100 * len(done) / len(runs)) if runs else None,
            "avg_seconds": round(sum(durations) / len(durations) / 1000) if durations else None,
            "websites": len({r.get("website") for r in runs}),
            "leads": len(leads_in),
            "leads_from_demo": len(converted),
            "conversion": round(100 * len(converted) / len(done), 1) if done else None,
            "leads_open": sum(1 for l in leads if l.get("status") in ("new", None)),
        },
        "daily": [{"date": d.isoformat(), **v} for d, v in daily.items()],
        "by_task": group(lambda r: r.get("task") or "—"),
        "by_skin": group(skin_of),
        "lead_sources": [{"key": k, "leads": v} for k, v in Counter((l.get("source") or "—") for l in leads_in).most_common()],
        "errors": [{"message": k, "count": v} for k, v in Counter((r.get("error") or "")[:120] for r in errors).most_common(5)],
    }
