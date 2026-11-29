"""The demo catalog: one place that defines every demo job (labels NL/DE, input needs, planned steps).

Served to the website via GET /catalog, and given to the LLM in step 1 to pick and personalise demos.
`input`: "none" = one click · "optional" = one click, own text can be added · "required" = text or file needed.
"""

from __future__ import annotations

from typing import Any

S = {  # shared step labels
    "intake": ("Opdracht ontvangen", "Auftrag erhalten"),
    "company": ("Bedrijf onderzoeken", "Unternehmen analysieren"),
    "finalize": ("Opleveren", "Übergeben"),
    "review": ("Kwaliteitscontrole", "Qualitätskontrolle"),
}

DEMOS: list[dict[str, Any]] = [
    {
        "id": "hidden_revenue", "icon": "coins", "input": "none",
        "title": ("Vind omzet die je concurrenten laten liggen", "Umsatz finden, den Ihre Konkurrenz liegen lässt"),
        "short": ("Zoekt openbare klachten, aanbevelingsvragen en onvervulde vraag in jouw markt — met bronnen en acties.",
                  "Sucht öffentliche Beschwerden, Empfehlungsanfragen und ungedeckte Nachfrage in Ihrem Markt – mit Quellen und Aktionen."),
        "llm": "Zoekt online naar klachten over concurrenten, mensen die om een aanbeveling vragen en onvervulde vraag; levert concrete commerciële kansen met bronlinks. Sterk voor B2C en lokale dienstverleners.",
        "steps": [("market", "Markt afbakenen", "Markt eingrenzen"), ("signals", "Signalen zoeken", "Signale suchen"),
                  ("distill", "Kansen destilleren", "Chancen herausarbeiten")],
    },
    {
        "id": "quote_factory", "icon": "quote", "input": "optional",
        "title": ("Automatische offertefabriek", "Automatische Angebotsfabrik"),
        "short": ("Bedenkt een realistische klantaanvraag en maakt er in seconden een offerte in jouw huisstijl van. Onbekende prijzen blijven invulbaar.",
                  "Erstellt eine realistische Kundenanfrage und daraus in Sekunden ein Angebot in Ihrem Stil. Unbekannte Preise bleiben editierbar."),
        "placeholder": ("Optioneel: plak een echte offerteaanvraag. Leeg = Sanne bedenkt een realistisch voorbeeld.",
                        "Optional: echte Angebotsanfrage einfügen. Leer = ein realistisches Beispiel wird erstellt."),
        "llm": "Maakt van een (voorbeeld)aanvraag een professionele offerte met de diensten en prijzen van de website; onbekende prijzen blijven open. Sterk voor bedrijven die offertes maken (installatie, bouw, B2B-diensten, maatwerk).",
        "steps": [("inquiry", "Klantaanvraag opstellen", "Kundenanfrage erstellen"), ("analyze", "Aanvraag analyseren", "Anfrage analysieren"),
                  ("execute", "Offerte opstellen", "Angebot erstellen")],
    },
    {
        "id": "competitors", "icon": "radar", "input": "none",
        "title": ("Concurrentie-inlichtingendienst", "Wettbewerbs-Nachrichtendienst"),
        "short": ("Vijf concurrenten doorgelicht: positionering, prijzen, garanties, klachten en nieuws — plus drie manieren om ze te verslaan.",
                  "Fünf Wettbewerber durchleuchtet: Positionierung, Preise, Garantien, Beschwerden und News – plus drei Wege, sie zu schlagen."),
        "llm": "Vindt vijf concurrenten en analyseert positionering, gepubliceerde prijzen, diensten, garanties, klachten en recente ontwikkelingen; drie concrete manieren om te winnen. Voor vrijwel elk bedrijf relevant.",
        "steps": [("competitors", "Concurrenten zoeken", "Wettbewerber suchen"), ("intel", "Klachten & nieuws verzamelen", "Beschwerden & News sammeln"),
                  ("execute", "Vergelijken", "Vergleichen")],
    },
    {
        "id": "own_agent", "icon": "bot", "input": "none",
        "title": ("Je eigen digitale medewerker — direct geboren", "Ihr eigener digitaler Mitarbeiter – sofort einsatzbereit"),
        "short": ("Leest je hele website, bouwt een kennisbank en zet direct een klantenservice-assistent aan. Stel hem moeilijke vragen.",
                  "Liest Ihre ganze Website, baut eine Wissensbasis und startet sofort einen Kundenservice-Assistenten. Stellen Sie ihm schwierige Fragen."),
        "llm": "Bouwt uit de website een kennisbank en activeert een persoonlijke klantenservice-chat waarin de eigenaar moeilijke vragen over het eigen bedrijf kan stellen. Altijd indrukwekkend, voor elk bedrijf met een inhoudelijke website.",
        "steps": [("crawl", "Website grondig lezen", "Website gründlich lesen"), ("kb", "Kennisbank bouwen", "Wissensbasis aufbauen"),
                  ("activate", "Assistent activeren", "Assistent aktivieren")],
    },
    {
        "id": "partners", "icon": "handshake", "input": "none",
        "title": ("Vind nieuwe zakenpartners", "Neue Geschäftspartner finden"),
        "short": ("Vindt bedrijven met dezelfde klanten maar andere diensten, en schrijft per partner een samenwerkingsvoorstel.",
                  "Findet Unternehmen mit denselben Kunden, aber anderen Leistungen, und schreibt für jeden einen Kooperationsvorschlag."),
        "llm": "Vindt complementaire bedrijven met overlappende klanten maar niet-concurrerende diensten (bv. voor een keukenmonteur: architecten, projectontwikkelaars, interieurontwerpers) en schrijft per partner een voorstel. Sterk voor ambachten, bouw, zakelijke dienstverlening.",
        "steps": [("partner_types", "Partnertypes bepalen", "Partnertypen bestimmen"), ("partner_search", "Partners zoeken", "Partner suchen"),
                  ("execute", "Voorstellen schrijven", "Vorschläge schreiben")],
    },
    {
        "id": "opportunities", "icon": "target", "input": "none",
        "title": ("Opdrachten & aanbestedingen vinden", "Aufträge & Ausschreibungen finden"),
        "short": ("Doorzoekt TenderNed, EU-aanbestedingen, projecten en nieuws op echte, open opdrachten die bij je passen.",
                  "Durchsucht EU-Ausschreibungen, Projekte und News nach echten, offenen Aufträgen, die zu Ihnen passen."),
        "llm": "Doorzoekt TenderNed, Europese aanbestedingen (TED), bouwprojecten en nieuws op open opdrachten. Sterk voor B2B, bouw, installatie, schoonmaak, ICT, zorg- en onderwijsleveranciers; zwak voor puur consumentenbedrijven.",
        "steps": [("analyze", "Zoekplan maken", "Suchplan erstellen"), ("sources", "Bronnen doorzoeken", "Quellen durchsuchen"),
                  ("execute", "Kansen beoordelen", "Chancen bewerten")],
    },
    {
        "id": "procurement", "icon": "cart", "input": "none",
        "title": ("Digitale inkoper", "Digitaler Einkäufer"),
        "short": ("Leidt af wat je inkoopt en zoekt alternatieve leveranciers en openbare prijzen.",
                  "Leitet ab, was Sie einkaufen, und sucht alternative Lieferanten und öffentliche Preise."),
        "llm": "Leidt af welke producten en materialen het bedrijf inkoopt en zoekt alternatieve leveranciers en openbare prijzen. Sterk voor bedrijven met materiaal- of productinkoop (horeca, bouw, installatie, retail, productie).",
        "steps": [("purchases", "Inkoop in kaart brengen", "Einkauf erfassen"), ("suppliers", "Leveranciers & prijzen zoeken", "Lieferanten & Preise suchen"),
                  ("execute", "Vergelijken", "Vergleichen")],
    },
    {
        "id": "campaign", "icon": "megaphone", "input": "none",
        "title": ("Een complete marketingcampagne in 60 seconden", "Eine komplette Marketingkampagne in 60 Sekunden"),
        "short": ("Landingspagina, vijf social posts, een salesmail en een aanbod — gebaseerd op je markt en echte diensten.",
                  "Landingpage, fünf Social-Posts, eine Sales-Mail und ein Angebot – basierend auf Ihrem Markt und Ihren echten Leistungen."),
        "llm": "Maakt een sectorspecifieke campagne op basis van actuele marktontwikkelingen en de echte diensten: landingspagina, vijf social posts, salesmail en commercieel aanbod. Voor elk bedrijf.",
        "steps": [("market_news", "Markt & nieuws lezen", "Markt & News lesen"), ("execute", "Campagne maken", "Kampagne erstellen")],
    },
    {
        "id": "next_market", "icon": "compass", "input": "none",
        "title": ("Ontdek je volgende markt", "Entdecken Sie Ihren nächsten Markt"),
        "short": ("Aangrenzende sectoren, regio's en klantgroepen — met echte voorbeeldklanten en een plan om binnen te komen.",
                  "Angrenzende Branchen, Regionen und Kundengruppen – mit echten Beispielkunden und einem Einstiegsplan."),
        "llm": "Analyseert aangrenzende sectoren, regio's en klantsegmenten die het bedrijf nu niet bedient, vindt echte voorbeeldklanten en schrijft een markttoetredingsvoorstel. Sterk voor groeiende mkb-bedrijven.",
        "steps": [("markets", "Markten verkennen", "Märkte erkunden"), ("customers", "Voorbeeldklanten zoeken", "Beispielkunden suchen"),
                  ("execute", "Plan schrijven", "Plan schreiben")],
    },
    {
        "id": "no_admin", "icon": "gears", "input": "none",
        "title": ("Je bedrijf zonder administratie", "Ihr Unternehmen ohne Verwaltungsaufwand"),
        "short": ("Brengt je terugkerende werk in kaart, ontwerpt automatiseringen en doet er één voor je — met realistische voorbeelddata.",
                  "Erfasst Ihre wiederkehrende Arbeit, entwirft Automatisierungen und erledigt eine davon – mit realistischen Beispieldaten."),
        "llm": "Leidt de waarschijnlijke werkprocessen af, vindt repeterend werk, ontwerpt automatiseringen en voert er één uit met realistische voorbeelddata. Voor elk bedrijf.",
        "steps": [("workflows", "Werkprocessen afleiden", "Arbeitsabläufe ableiten"), ("design", "Automatiseringen ontwerpen", "Automatisierungen entwerfen"),
                  ("demo", "Eén automatisering uitvoeren", "Eine Automatisierung ausführen")],
    },
    {
        "id": "reviews", "icon": "star", "input": "optional",
        "title": ("Google-reviews beantwoorden", "Google-Bewertungen beantworten"),
        "short": ("Analyseert je reviews en schrijft per review een persoonlijk antwoord — negatieve eerst.",
                  "Analysiert Ihre Bewertungen und schreibt zu jeder eine persönliche Antwort – negative zuerst."),
        "placeholder": ("Plak hier reviews (bijv. uit Google Maps). Leeg = ik haal ze zelf op bij Google.",
                        "Bewertungen hier einfügen (z. B. aus Google Maps). Leer = ich hole sie selbst bei Google."),
        "llm": "Analyseert Google-reviews en schrijft per review een antwoord. Sterk voor lokale bedrijven met klantcontact (horeca, winkels, installateurs, zorg).",
        "steps": [("reviews", "Reviews verzamelen", "Bewertungen sammeln"), ("analyze", "Reviews analyseren", "Bewertungen analysieren"),
                  ("execute", "Antwoorden schrijven", "Antworten schreiben")],
    },
    {
        "id": "inquiry", "icon": "chat", "input": "optional",
        "title": ("Klantvraag beantwoorden", "Kundenanfrage beantworten"),
        "short": ("Beantwoordt een klantvraag in jouw toon met de informatie van je website.",
                  "Beantwortet eine Kundenanfrage in Ihrem Ton mit den Informationen Ihrer Website."),
        "placeholder": ("Optioneel: plak een echte klantvraag. Leeg = Sanne bedenkt een lastige vraag die klanten echt stellen.",
                        "Optional: echte Kundenanfrage einfügen. Leer = eine typische, knifflige Kundenfrage wird erstellt."),
        "llm": "Beantwoordt klantvragen in de toon van het bedrijf. Voor elk bedrijf met klantcontact.",
        "steps": [("analyze", "Vraag analyseren", "Anfrage analysieren"), ("execute", "Antwoord schrijven", "Antwort schreiben")],
    },
    {
        "id": "document", "icon": "file", "input": "required",
        "title": ("Document verwerken", "Dokument verarbeiten"),
        "short": ("Leest een factuur, order of contract en haalt alle gegevens en actiepunten eruit.",
                  "Liest Rechnung, Bestellung oder Vertrag und zieht alle Daten und To-dos heraus."),
        "placeholder": ("Upload een document of plak de tekst van een factuur, order of contract.",
                        "Dokument hochladen oder Text einer Rechnung, Bestellung oder eines Vertrags einfügen."),
        "llm": "Verwerkt documenten zoals facturen, orders en contracten. Vereist dat de bezoeker een document uploadt.",
        "steps": [("document", "Document lezen", "Dokument lesen"), ("analyze", "Gegevens eruit halen", "Daten extrahieren"),
                  ("execute", "Verwerkingsrapport maken", "Bericht erstellen")],
    },
]

BY_ID = {d["id"]: d for d in DEMOS}
LEGACY = {"quote": "quote_factory", "research": "competitors"}  # old task keys still accepted


def public_catalog(lang: str, google_places: bool) -> list[dict[str, Any]]:
    i = 1 if lang == "de" else 0
    out = []
    for d in DEMOS:
        input_mode = d["input"]
        if d["id"] == "reviews" and not google_places:
            input_mode = "required"  # without a Places key we cannot fetch them ourselves
        keys = ["intake", *[s[0] for s in d["steps"]]]
        steps = [S["intake"], *[(s[1], s[2]) for s in d["steps"]]]
        pos = 2 if d["id"] == "document" else 1  # the document is read before the website
        keys.insert(pos, "company")
        steps.insert(pos, S["company"])
        if d["id"] in ("inquiry", "reviews", "document"):
            keys.append("review")
            steps.append(S["review"])
        keys.append("finalize")
        steps.append(S["finalize"])
        out.append({
            "id": d["id"], "icon": d["icon"], "input": input_mode,
            "title": d["title"][i], "short": d["short"][i],
            "placeholder": d.get("placeholder", ("", ""))[i],
            "steps": [{"key": k, "label": s[i]} for k, s in zip(keys, steps)],
        })
    return out


def llm_catalog() -> str:
    return "\n".join(f"- {d['id']}: {d['title'][0]} — {d['llm']}" for d in DEMOS)
