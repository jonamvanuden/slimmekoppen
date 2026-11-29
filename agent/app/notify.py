"""Tell the owner about a new lead: e-mail (SMTP) and/or webhook. Both optional, failures are logged only."""

from __future__ import annotations

import asyncio
import json
import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

import httpx

from .config import settings

log = logging.getLogger(__name__)

INTEREST = {
    "gesprek": "Vrijblijvend gesprek",
    "medewerker": "Digitale medewerker",
    "maatwerk": "Advies / maatwerk",
    "automatisering": "Automatiseringsproject",
}


def lead_text(lead: dict[str, Any]) -> str:
    roi = lead.get("roi") or {}
    lines = [
        f"Nieuwe aanvraag via SlimmeKoppen ({lead.get('source') or 'site'})",
        "",
        f"Naam:      {lead['name']}",
        f"E-mail:    {lead['email']}",
        f"Telefoon:  {lead.get('phone') or '—'}",
        f"Bedrijf:   {lead.get('company') or '—'}",
        f"Website:   {lead.get('website') or '—'}",
        f"Interesse: {INTEREST.get(lead.get('interest') or '', lead.get('interest') or '—')}",
        f"Moment:    {lead.get('preferred') or '—'}",
    ]
    if lead.get("message"):
        lines += ["", "Bericht:", lead["message"]]
    if roi:
        lines += ["", "Besparing die de bezoeker zag:", json.dumps(roi, ensure_ascii=False)]
    if lead.get("run_id"):
        lines += ["", f"Demo-run: {lead['run_id']}"]
    lines += ["", f"Alle aanvragen: {settings.site_url}/beheer"]
    return "\n".join(lines)


def _send_mail(lead: dict[str, Any]) -> None:
    msg = EmailMessage()
    msg["Subject"] = f"Nieuwe aanvraag: {lead['name']}" + (f" ({lead['company']})" if lead.get("company") else "")
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = settings.lead_notify_to
    msg["Reply-To"] = lead["email"]
    msg.set_content(lead_text(lead))
    ctx = ssl.create_default_context()
    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, 465, context=ctx, timeout=20) as s:
            s.login(settings.smtp_user, settings.smtp_pass)
            s.send_message(msg)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
            s.starttls(context=ctx)
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_pass)
            s.send_message(msg)


async def notify_lead(lead: dict[str, Any]) -> bool:
    ok = False
    if settings.smtp_host and settings.lead_notify_to:
        try:
            await asyncio.to_thread(_send_mail, lead)
            ok = True
        except Exception as e:  # noqa: BLE001
            log.warning("lead mail failed: %s", e)
    if settings.lead_webhook_url:
        text = lead_text(lead)
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                # "text" works for Slack/Mattermost/Make/n8n, "content" for Discord; ntfy takes the body as-is
                if "ntfy" in settings.lead_webhook_url:
                    r = await c.post(settings.lead_webhook_url, content=text.encode(), headers={"Title": "Nieuwe aanvraag SlimmeKoppen"})
                else:
                    r = await c.post(settings.lead_webhook_url, json={"text": text, "content": text[:1900], "lead": lead})
                r.raise_for_status()
            ok = True
        except Exception as e:  # noqa: BLE001
            log.warning("lead webhook failed: %s", e)
    return ok
