"""German for the felix skin.

The graph writes its live-log lines in Dutch; for German runs every outgoing message passes through `de()`.
LLM-written text is already German (see LANG_NOTE), so only our fixed phrases need translating.
"""

from __future__ import annotations

import re

LANG_NOTE = {
    "de": (
        "\n\nTAAL: schrijf ALLE tekst die in je antwoord terechtkomt (ook JSON-waarden) in correct, natuurlijk Duits "
        "(Deutsch). Gebruik de Sie-vorm, tenzij de website van het bedrijf duidelijk 'du' gebruikt. "
        "Gebruik Duitse conventies: MwSt. 19 %, bedragen als 1.234,50 €."
    ),
}

TASK_LABELS = {
    "de": {
        "inquiry": "Kundenanfrage beantworten",
        "quote": "Angebot erstellen",
        "document": "Dokument verarbeiten",
        "research": "Firmen- & Wettbewerbsanalyse",
        "reviews": "Google-Bewertungen beantworten",
        "opportunities": "Aufträge & Ausschreibungen finden",
    }
}

VAT = {"nl": 0.21, "de": 0.19}

# (regex on the Dutch message, German replacement). First match wins, so specific before generic.
_PATTERNS: list[tuple[str, str]] = [
    (r"^Opdracht ontvangen$", "Auftrag erhalten"),
    (r"^Taak: (.*)$", r"Aufgabe: \1"),
    (r"^Website: (.*)$", r"Website: \1"),
    (r"^Beschrijving/bericht ontvangen \((\d+) woorden\)$", r"Beschreibung/Nachricht erhalten (\1 Wörter)"),
    (r"^Bijlage ontvangen: (.*)$", r"Anhang erhalten: \1"),
    (r"^Opdracht is duidelijk$", "Auftrag ist klar"),
    (r"^Document lezen: (.*)$", r"Dokument lesen: \1"),
    (r"^Document omzetten met Docling.*$", "Dokument mit Docling umwandeln (Text, Tabellen und Layout erkennen)…"),
    (r"^Kon het document niet lezen: (.*)$", r"Dokument konnte nicht gelesen werden: \1"),
    (r"^Document overgeslagen$", "Dokument übersprungen"),
    (r"^(\d+) woorden gelezen, (\d+) tabel\(len\) herkend$", r"\1 Wörter gelesen, \2 Tabelle(n) erkannt"),
    (r"^(\d+) woorden gelezen$", r"\1 Wörter gelesen"),
    (r"^Het originele bestand is direct na het lezen verwijderd\.$", "Die Originaldatei wurde direkt nach dem Lesen gelöscht."),
    (r"^Document gelezen$", "Dokument gelesen"),
    (r"^Bedrijf onderzoeken$", "Unternehmen analysieren"),
    (r"^Website openen: (.*)$", r"Website öffnen: \1"),
    (r"^Website wordt met JavaScript opgebouwd.*$", "Website wird per JavaScript aufgebaut – in einem echten Browser öffnen…"),
    (r"^De website kon niet gelezen worden.*$", "Die Website konnte nicht gelesen werden; ich arbeite mit den verfügbaren Informationen weiter."),
    (r"^Beperkte bedrijfsinformatie$", "Begrenzte Unternehmensinformationen"),
    (r"^(\d+) pagina's gelezen — bedrijfsprofiel opstellen…$", r"\1 Seiten gelesen – Unternehmensprofil erstellen…"),
    (r"^Profiel opstellen lukte niet volledig \((.*)\)\.$", r"Profil konnte nicht vollständig erstellt werden (\1)."),
    (r"^(.*) — sector onbekend(.*)$", r"\1 – Branche unbekannt\2"),
    (r"^Aanbod: (.*)$", r"Angebot: \1"),
    (r"^(\d+) prijs/prijzen gevonden op de website$", r"\1 Preis(e) auf der Website gefunden"),
    (r"^Geen prijzen op de website gevonden$", "Keine Preise auf der Website gefunden"),
    (r"^Schrijfstijl: (.*) \(aanspreekvorm: (.*)\)$", r"Schreibstil: \1 (Anrede: \2)"),
    (r"^Aanspreekvorm: (.*)$", r"Anrede: \1"),
    (r"^(\d+) pdf\('s\) gevonden \(menukaart/prijslijst\) — lezen…$", r"\1 PDF(s) gefunden (Speisekarte/Preisliste) – wird gelesen…"),
    (r"^Profiel van (.*) klaar$", r"Profil von \1 fertig"),
    (r"^Concurrenten zoeken$", "Wettbewerber suchen"),
    (r"^Zoeken: “(.*)”$", r"Suche: „\1“"),
    (r"^Geen concurrenten gevonden via zoeken\.$", "Über die Suche keine Wettbewerber gefunden."),
    (r"^Geen concurrenten gevonden$", "Keine Wettbewerber gefunden"),
    (r"^(\d+) concurrenten bekeken$", r"\1 Wettbewerber angesehen"),
    (r"^Reviews verzamelen$", "Bewertungen sammeln"),
    (r"^Geplakte reviews uit elkaar halen…$", "Eingefügte Bewertungen aufteilen…"),
    (r"^Zoeken op Google Maps: “(.*)”$", r"Suche auf Google Maps: „\1“"),
    (r"^Google: (.*) \((\d+) reviews\)$", r"Google: \1 (\2 Bewertungen)"),
    (r"^Google geeft via de openbare API de (\d+) meest relevante reviews.*$",
     r"Google liefert über die öffentliche API die \1 relevantesten Bewertungen; mit Zugriff auf Ihr Unternehmensprofil liest Felix alle."),
    (r"^(\d+) reviews gelezen · gemiddeld (.*)$", r"\1 Bewertungen gelesen · Durchschnitt \2"),
    (r"^(\d+) reviews gelezen$", r"\1 Bewertungen gelesen"),
    (r"^(\d+) review\(s\) met 1-2 sterren.*$", r"\1 Bewertung(en) mit 1–2 Sternen – die beantworte ich zuerst"),
    (r"^Reviews verzameld$", "Bewertungen gesammelt"),
    (r"^Klantvraag analyseren$", "Kundenanfrage analysieren"),
    (r"^Aanvraag analyseren$", "Anfrage analysieren"),
    (r"^Gegevens uit document halen$", "Daten aus dem Dokument extrahieren"),
    (r"^Onderzoeksvragen bepalen$", "Fragestellungen festlegen"),
    (r"^Reviews analyseren$", "Bewertungen analysieren"),
    (r"^Vraag: (.*)$", r"Frage: \1"),
    (r"^Stemming klant: (.*) · urgentie: (.*)$", r"Stimmung des Kunden: \1 · Dringlichkeit: \2"),
    (r"^Gevraagd: (.*)$", r"Angefragt: \1"),
    (r"^Sentiment: (\d+) positief · (\d+) neutraal · (\d+) negatief$", r"Stimmung: \1 positiv · \2 neutral · \3 negativ"),
    (r"^Klanten waarderen: (.*)$", r"Kunden schätzen: \1"),
    (r"^Verbeterpunt: (.*)$", r"Verbesserungspunkt: \1"),
    (r"^Documenttype: (.*)$", r"Dokumenttyp: \1"),
    (r"^(\d+) gegevens gestructureerd vastgelegd$", r"\1 Angaben strukturiert erfasst"),
    (r"^Onderzoeksvraag: (.*)$", r"Fragestellung: \1"),
    (r"^Ontbreekt nog: (.*)$", r"Fehlt noch: \1"),
    (r"^Analyse klaar$", "Analyse fertig"),
    (r"^Zoekplan maken$", "Suchplan erstellen"),
    (r"^Zoektermen: (.*)$", r"Suchbegriffe: \1"),
    (r"^CPV-codes: (.*)$", r"CPV-Codes: \1"),
    (r"^Regio: (.*) · ideale klant: (.*)$", r"Region: \1 · ideale Kunden: \2"),
    (r"^Zoekplan klaar$", "Suchplan fertig"),
    (r"^Bronnen doorzoeken$", "Quellen durchsuchen"),
    (r"^TenderNed “(.*)”: (\d+) publicaties, (\d+) nog open$", r"TenderNed „\1“: \2 Veröffentlichungen, \3 noch offen"),
    (r"^TED \(EU-aanbestedingen, (\w+)\): (\d+) lopende aankondigingen$", r"TED (EU-Ausschreibungen, \1): \2 laufende Bekanntmachungen"),
    (r"^TED \(EU-aanbestedingen\): niet bereikbaar.*$", "TED (EU-Ausschreibungen): nicht erreichbar, ich mache mit den anderen Quellen weiter"),
    (r"^Web “(.*)”: (\d+) resultaten$", r"Web „\1“: \2 Ergebnisse"),
    (r"^Nieuws “(.*)”: (\d+) resultaten$", r"News „\1“: \2 Ergebnisse"),
    (r"^(\d+) kandidaten gevonden$", r"\1 Kandidaten gefunden"),
    (r"^Kansen beoordelen$", "Chancen bewerten"),
    (r"^(\d+) kandidaten beoordelen op vakgebied, regio en deadline…$", r"\1 Kandidaten nach Fachgebiet, Region und Frist bewerten…"),
    (r"^(\d+) passende kansen$", r"\1 passende Chancen"),
    (r"^Beste match \((\d+)%\): (.*)$", r"Beste Übereinstimmung (\1 %): \2"),
    (r"^Geen passende kansen gevonden$", "Keine passenden Chancen gefunden"),
    (r"^Antwoord schrijven$", "Antwort schreiben"),
    (r"^Offerte opstellen$", "Angebot erstellen"),
    (r"^Verwerkingsrapport maken$", "Verarbeitungsbericht erstellen"),
    (r"^Rapport schrijven$", "Bericht schreiben"),
    (r"^Antwoorden schrijven$", "Antworten schreiben"),
    (r"^Schrijven in de stijl van (.*) \((.*)-vorm\)…$", r"Im Stil von \1 schreiben…"),
    (r"^Prijzen koppelen aan de gevraagde onderdelen…$", "Preise den angefragten Positionen zuordnen…"),
    (r"^(\d+) offerteregels · (\d+) met prijs van de website$", r"\1 Angebotspositionen · \2 mit Preis von der Website"),
    (r"^Totaal (.*) incl\. btw \(berekend, niet geschat\)$", r"Gesamt \1 inkl. MwSt. (berechnet, nicht geschätzt)"),
    (r"^Per review een persoonlijk antwoord schrijven in de stijl van (.*)…$", r"Für jede Bewertung eine persönliche Antwort im Stil von \1 schreiben…"),
    (r"^(\d+) conceptantwoorden klaar$", r"\1 Antwortentwürfe fertig"),
    (r"^Gegevens ordenen in een overzicht en vervolgacties…$", "Daten zu einer Übersicht mit nächsten Schritten ordnen…"),
    (r"^Rapport opbouwen: positionering, vergelijking, kansen…$", "Bericht aufbauen: Positionierung, Vergleich, Chancen…"),
    (r"^Concept klaar$", "Entwurf fertig"),
    (r"^Kwaliteitscontrole$", "Qualitätskontrolle"),
    (r"^Resultaat naast de bronnen leggen.*$", "Ergebnis mit den Quellen abgleichen: Stimmt alles, fehlt etwas?"),
    (r"^Aandachtspunt: (.*)$", r"Hinweis: \1"),
    (r"^Score (\d+)/10 — ik verbeter het nog één keer$", r"Bewertung \1/10 – ich überarbeite es noch einmal"),
    (r"^Score (\d+)/10 — goedgekeurd$", r"Bewertung \1/10 – freigegeben"),
    (r"^Opleveren & besparing berekenen$", "Übergeben & Ersparnis berechnen"),
    (r"^Handmatig kost dit ca\. (\d+) min; ik deed het in (\d+) sec$", r"Manuell dauert das ca. \1 Min.; ich habe \2 Sek. gebraucht"),
    (r"^Besparing$", "Ersparnis"),
    (r"^Klaar$", "Fertig"),
    (r"^Even geduld: er (?:is|zijn) (\d+) demo\('s\) voor je bezig…$", r"Einen Moment: \1 Demo(s) vor Ihnen in der Warteschlange…"),
    (r"^Dit duurde langer dan verwacht.*$", "Das hat länger gedauert als erwartet. Bitte versuchen Sie es erneut oder mit einem kürzeren Text."),
    (r"^Er ging iets mis: (.*)$", r"Etwas ist schiefgelaufen: \1"),
    (r"^Ik kon geen reviews vinden\..*$",
     "Ich konnte keine Bewertungen finden. Fügen Sie einige Bewertungen (z. B. aus Google Maps kopiert) in das Textfeld ein und versuchen Sie es erneut."),
    (r"^De geplakte reviews konden niet gelezen worden \((.*)\)\.$", r"Die eingefügten Bewertungen konnten nicht gelesen werden (\1)."),
]
_COMPILED = [(re.compile(p), r) for p, r in _PATTERNS]


_NL_TASK = {"Klantvraag beantwoorden": "inquiry", "Offerte opstellen": "quote", "Document verwerken": "document",
            "Bedrijfs- & concurrentieonderzoek": "research", "Google-reviews beantwoorden": "reviews"}


def de(msg: str) -> str:
    if msg.startswith("Verbeteren: "):
        return "Überarbeiten: " + de(msg[len("Verbeteren: "):])
    if msg.startswith("Taak: "):
        label = msg[len("Taak: "):]
        return "Aufgabe: " + TASK_LABELS["de"].get(_NL_TASK.get(label, ""), label)
    for rx, rep in _COMPILED:
        if rx.match(msg):
            return rx.sub(rep, msg)
    return msg


def translate(lang: str, msg: str) -> str:
    return de(msg) if lang == "de" and msg else msg


# Validation messages from the HTTP API
API = {
    "de": {
        "Kies een taak.": "Bitte wählen Sie eine Aufgabe.",
        "Op deze website staat te weinig informatie voor een demo. Bekijk de verbeterpunten uit de websitescan.":
            "Auf dieser Website stehen zu wenige Informationen für eine Demo. Sehen Sie sich die Verbesserungspunkte aus dem Website-Check an.",
        "Plak een bericht, beschrijf de taak of upload een document.": "Fügen Sie eine Nachricht ein, beschreiben Sie die Aufgabe oder laden Sie ein Dokument hoch.",
        "Vul het adres van je website in.": "Bitte geben Sie die Adresse Ihrer Website ein.",
        "Dat lijkt geen geldig website-adres.": "Das scheint keine gültige Website-Adresse zu sein.",
        "Dat adres is niet publiek bereikbaar.": "Diese Adresse ist nicht öffentlich erreichbar.",
        "Alleen http(s)-adressen zijn toegestaan.": "Nur http(s)-Adressen sind erlaubt.",
        "Alleen standaardpoorten (80/443) zijn toegestaan.": "Nur Standard-Ports (80/443) sind erlaubt.",
        "Adressen met inloggegevens zijn niet toegestaan.": "Adressen mit Zugangsdaten sind nicht erlaubt.",
        "Gebruik de domeinnaam van je website, geen IP-adres.": "Bitte verwenden Sie den Domainnamen Ihrer Website, keine IP-Adresse.",
        "Dit bestandstype wordt niet ondersteund. Gebruik pdf, docx, xlsx, txt, eml of een foto.":
            "Dieser Dateityp wird nicht unterstützt. Bitte PDF, DOCX, XLSX, TXT, EML oder ein Foto verwenden.",
        "Je hebt de demo het afgelopen uur al een paar keer gebruikt. Plan gerust een gesprek, dan laten we meer zien!":
            "Sie haben die Demo in der letzten Stunde bereits mehrmals genutzt. Vereinbaren Sie gern ein Gespräch – dann zeigen wir Ihnen mehr!",
        "Vul je naam en een geldig e-mailadres in.": "Bitte geben Sie Ihren Namen und eine gültige E-Mail-Adresse ein.",
        "Geef toestemming zodat we contact met je mogen opnemen.": "Bitte stimmen Sie zu, dass wir Sie kontaktieren dürfen.",
        "Te veel aanvragen, probeer het later nog eens.": "Zu viele Anfragen, bitte versuchen Sie es später erneut.",
    }
}


def api_msg(lang: str, msg: str) -> str:
    if lang != "de":
        return msg
    if msg in API["de"]:
        return API["de"][msg]
    m = re.match(r"^Kan (.*) niet vinden\. Klopt het adres\?$", msg)
    if m:
        return f"{m.group(1)} wurde nicht gefunden. Stimmt die Adresse?"
    m = re.match(r"^Het bestand is groter dan (\d+) MB\.$", msg)
    if m:
        return f"Die Datei ist größer als {m.group(1)} MB."
    return msg
