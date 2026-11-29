"""Is there enough on the website for a digital employee to work with? Deterministic, so it can't be talked into a yes.

Below the bar, step 1 gives no demo recommendations: only a website scan with what is missing.
"""

from __future__ import annotations

import re
from typing import Any

from .tools.web import Page

MIN_SCORE = 50
MIN_WORDS = 150

_PHONE = re.compile(r"(\+31|\+49|\b0)[\s\-]?\d(?:[\s\-]?\d){7,9}\b")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PROOF = re.compile(r"review|beoordeling|recensie|ervaring(en)? van|klanten (zeggen|over)|testimonial|referentie|"
                    r"bewertung|kundenstimme|erfahrungen|★|sterren|sterne|google-score", re.I)
_ABOUT = re.compile(r"over[-_]?ons|about|wie[-_]?zijn|ueber[-_]?uns|uber[-_]?uns|team|historie|geschichte", re.I)
_CTA = re.compile(r"offerte|afspraak|bel ons|neem contact|contact opnemen|aanvragen|angebot|termin|kontakt aufnehmen|anfragen", re.I)

LABELS: dict[str, tuple[str, str]] = {
    "readable": ("Website is leesbaar voor automatische lezers", "Website ist für automatische Leser lesbar"),
    "content": ("Genoeg tekst over het bedrijf", "Genug Text über das Unternehmen"),
    "services": ("Diensten of producten duidelijk benoemd", "Leistungen oder Produkte klar benannt"),
    "description": ("Duidelijk wat het bedrijf doet en voor wie", "Klar, was das Unternehmen macht und für wen"),
    "contact": ("Contactgegevens (telefoon, e-mail of adres)", "Kontaktdaten (Telefon, E-Mail oder Adresse)"),
    "location": ("Vestigingsplaats of werkgebied", "Standort oder Einsatzgebiet"),
    "prices": ("Prijzen of vanaf-prijzen", "Preise oder Ab-Preise"),
    "proof": ("Reviews, referenties of klantervaringen", "Bewertungen, Referenzen oder Kundenstimmen"),
    "about": ("Pagina over het bedrijf of team", "Seite über das Unternehmen oder Team"),
    "cta": ("Duidelijke volgende stap (offerte, afspraak, bellen)", "Klarer nächster Schritt (Angebot, Termin, Anruf)"),
}
# weights of the checks that decide whether a digital employee has enough to work with (= the score)
WEIGHTS = {"content": 35, "services": 20, "description": 15, "contact": 10, "location": 10, "readable": 10}


def _filled(v: Any) -> bool:
    return bool(v) and str(v).strip().lower() not in ("null", "none", "onbekend", "unbekannt", "-")


def assess(site_pages: list[Page], profile: dict[str, Any], info: dict[str, Any] | None, lang: str = "nl") -> dict[str, Any]:
    """site_pages: pages actually read from the website (not search snippets)."""
    info = info or {}
    words = sum(len(p.text.split()) for p in site_pages)
    text = "\n".join(p.text for p in site_pages)
    urls = " ".join(p.url for p in site_pages)
    contact = profile.get("contact") if isinstance(profile.get("contact"), dict) else {}
    services = [x for x in (profile.get("diensten") or []) if isinstance(x, str) and x.strip()]
    desc = str(profile.get("omschrijving") or "")

    ok = {
        "readable": bool(site_pages) and not info.get("blocked"),
        "content": words >= 300,
        "services": len(services) >= 2,
        "description": len(desc) >= 60 and _filled(profile.get("sector")),
        "contact": any(_filled(v) for v in contact.values()) or bool(_PHONE.search(text) or _EMAIL.search(text)),
        "location": _filled(profile.get("plaats")),
        "prices": bool(profile.get("prijzen")),
        "proof": bool(_PROOF.search(text)),
        "about": bool(_ABOUT.search(urls)) or bool(re.search(r"\b(over ons|wie zijn wij|über uns)\b", text, re.I)),
        "cta": bool(_CTA.search(text)),
    }
    score = round(min(words / 1000, 1) * WEIGHTS["content"]
                  + (WEIGHTS["services"] if len(services) >= 2 else WEIGHTS["services"] / 2 if services else 0)
                  + sum(WEIGHTS[k] for k in ("description", "contact", "location", "readable") if ok[k]))
    enough = score >= MIN_SCORE and words >= MIN_WORDS and (ok["services"] or ok["description"])
    i = 1 if lang == "de" else 0
    return {
        "ok": enough,
        "score": score,
        "min_score": MIN_SCORE,
        "pages": len(site_pages),
        "words": words,
        "blocked": info.get("blocked"),
        "checks": [{"key": k, "ok": v, "label": LABELS[k][i]} for k, v in ok.items()],
    }
