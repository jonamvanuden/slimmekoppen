"""Prompts (Dutch). Kept in one place so tone and rules stay consistent."""

TASK_LABELS = {
    "inquiry": "Klantvraag beantwoorden",
    "quote": "Offerte opstellen",
    "document": "Document verwerken",
    "research": "Bedrijfs- & concurrentieonderzoek",
    "reviews": "Google-reviews beantwoorden",
    "opportunities": "Opdrachten & aanbestedingen vinden",
}

PROFILE = """Hieronder staan pagina's van de website {website}. Stel een bedrijfsprofiel op dat een nieuwe medewerker
op zijn eerste werkdag zou willen hebben. Gebruik alleen wat in de bronnen staat; onbekend = null of lege lijst.

{pages}

Geef JSON met precies deze sleutels:
{{
  "bedrijfsnaam": str,
  "sector": str,                      // kort, bv. "installatiebedrijf", "boekhoudkantoor"
  "plaats": str | null,
  "omschrijving": str,                // 2 zinnen
  "diensten": [str],                  // max 8
  "doelgroep": str | null,
  "usps": [str],                      // max 5
  "aanspreekvorm": "je" | "u",
  "toon": str,                        // 1 zin over schrijfstijl van de website
  "prijzen": [{{"omschrijving": str, "prijs": str, "eenheid": str | null, "bron_url": str}}],
  "contact": {{"telefoon": str | null, "email": str | null, "adres": str | null}},
  "openingstijden": str | null,
  "zoektermen_concurrenten": [str]    // 2-3 Google-zoekopdrachten om lokale concurrenten te vinden
}}"""

ANALYZE = {
    "inquiry": """Je krijgt een klantvraag die binnenkwam bij {bedrijf}. Analyseer de vraag.

{input}

Geef JSON:
{{
  "samenvatting": str,                // 1 zin
  "klantnaam": str | null,
  "vraagtype": str,                   // bv. "prijsvraag", "klacht", "beschikbaarheid", "informatie"
  "vragen": [str],                    // alle concrete vragen van de klant
  "emotie": str,                      // bv. "neutraal", "geïrriteerd", "enthousiast"
  "urgentie": "laag" | "normaal" | "hoog",
  "ontbrekende_info": [str]           // wat we moeten navragen om goed te helpen
}}""",
    "quote": """Je krijgt een offerteaanvraag voor {bedrijf}. Analyseer wat er precies gevraagd wordt.

{input}

Geef JSON:
{{
  "samenvatting": str,
  "klant": {{"naam": str | null, "bedrijf": str | null, "contact": str | null}},
  "gevraagd": [{{"omschrijving": str, "aantal": number | null, "eenheid": str | null}}],
  "wensen": [str],
  "ontbrekende_info": [str]
}}""",
    "document": """Lees het onderstaande document zorgvuldig en haal er gestructureerde gegevens uit.
Neem bedragen, datums en nummers exact over zoals ze in het document staan.

{input}

Geef JSON:
{{
  "documenttype": str,                // bv. "factuur", "inkooporder", "contract", "klachtbrief", "cv"
  "samenvatting": str,                // 2 zinnen
  "velden": [{{"veld": str, "waarde": str}}],          // de belangrijkste kenmerken (nummers, namen, referenties)
  "partijen": [{{"rol": str, "naam": str}}],
  "datums": [{{"omschrijving": str, "datum": str}}],
  "regels": [{{"omschrijving": str, "aantal": str | null, "prijs": str | null, "totaal": str | null}}],
  "bedragen": [{{"omschrijving": str, "bedrag": str}}],
  "actiepunten": [str],               // wat moet het bedrijf hiermee doen, concreet
  "aandachtspunten": [str]            // risico's, afwijkingen, termijnen
}}""",
    "reviews": """Hieronder staan klantreviews van {bedrijf}. Analyseer ze als een ervaren klantenservicemanager.

{input}

Geef JSON:
{{
  "samenvatting": str,                // 2 zinnen: hoe kijken klanten naar dit bedrijf?
  "sterke_punten": [{{"thema": str, "aantal": number, "citaat": str}}],     // waar klanten blij mee zijn; citaat max 12 woorden uit een review
  "verbeterpunten": [{{"thema": str, "aantal": number, "citaat": str}}],    // klachten / irritaties
  "per_review": [{{"nr": number, "sentiment": "positief" | "neutraal" | "negatief", "thema": str, "prioriteit": "hoog" | "normaal" | "laag"}}],
  "acties": [str]                     // 2-4 concrete verbeteracties voor het bedrijf
}}
Prioriteit "hoog" = negatieve review met een concreet probleem dat snel een reactie verdient.""",
    "opportunities": """Maak een zoekplan om ECHTE, actuele opdrachten te vinden voor {bedrijf}: openbare aanbestedingen
(TenderNed, TED), bouw- en ontwikkelprojecten, en organisaties die een leverancier zoeken.
Eventuele wens van de ondernemer (regio, type klant, omvang):

{input}

Bedrijfsprofiel:
{profiel}

Geef JSON:
{{
  "diensten_samengevat": str,        // 1 zin: wat verkoopt dit bedrijf aan wie
  "zoektermen": [str],               // 4-6 KORTE trefwoorden (1-2 woorden) zoals ze in titels van aanbestedingen staan,
                                     // bv. "schoonmaak", "glasbewassing", "groenonderhoud", "installatie warmtepomp"
  "cpv": [str],                      // 2-5 passende CPV-codes van 8 cijfers (zonder controlecijfer), bv. "90910000"
  "regio": str,                      // waar ze werken, bv. "provincie Utrecht" of "landelijk"
  "ideale_klant": str,               // bv. "scholen, zorginstellingen en kantoren"
  "web_zoekopdrachten": [str],       // 3-4 zoekopdrachten naar organisaties/projecten die NU zo'n leverancier nodig hebben
                                     // (bv. "nieuwbouw kantoor Utrecht oplevering 2027", "offerte aanvraag glasbewassing VvE")
  "nieuws_zoekopdrachten": [str]     // 2-3 zoekopdrachten naar recent nieuws over projecten/uitbreidingen in de regio
}}""",
    "research": """De ondernemer wil een onderzoek naar het eigen bedrijf en de concurrentie.
Eventuele vraag of focus van de ondernemer:

{input}

Geef JSON:
{{
  "focus": str,                       // waar het onderzoek op moet letten (algemeen als niets gegeven)
  "vragen": [str]                     // 2-4 onderzoeksvragen
}}""",
}

INQUIRY = """Schrijf namens {bedrijf} een antwoord op deze klantvraag.

Bedrijfsprofiel:
{profiel}

Analyse van de vraag:
{analyse}

{input}
{feedback}
Regels:
- Gebruik de aanspreekvorm "{aanspreekvorm}" en sluit aan bij deze toon: {toon}
- Beantwoord elke vraag van de klant. Gebruik alleen feiten en prijzen uit het profiel.
- Weet je iets niet zeker, beloof het dan niet: zeg dat je het nagaat of stel een gerichte wedervraag.
- Eindig met een duidelijke volgende stap (afspraak, offerte, bellen) en een ondertekening namens het team van {bedrijf}.
- Maximaal ca. 220 woorden.

Geef JSON:
{{
  "onderwerp": str,
  "antwoord": str,                    // de volledige e-mail, met alinea's (\\n\\n)
  "interne_notities": [str]           // wat de medewerker nog moet checken voor verzenden
}}"""

QUOTE = """Stel een offerte op namens {bedrijf}.

Bedrijfsprofiel (incl. gevonden prijzen):
{profiel}

Analyse van de aanvraag:
{analyse}

{input}
{feedback}
Regels:
- Gebruik prijzen van de website waar mogelijk (prijsbron "website").
- Staat een prijs niet op de website, geef dan een realistische indicatieve marktprijs voor Nederland excl. btw
  en zet prijsbron op "indicatief". Verzin nooit dat iets een websiteprijs is.
- Bedragen als getallen (euro's, excl. btw). Reken zelf niet de totalen uit.
- Aanspreekvorm "{aanspreekvorm}".

Geef JSON:
{{
  "titel": str,
  "inleiding": str,                   // 2-3 zinnen persoonlijk naar de klant
  "regels": [{{"omschrijving": str, "aantal": number, "eenheid": str, "prijs_per_eenheid": number, "prijsbron": "website" | "indicatief"}}],
  "voorwaarden": [str],
  "geldigheid_dagen": number,
  "aannames": [str],
  "afsluiting": str
}}"""

RESEARCH = """Schrijf een beknopt, praktisch onderzoeksrapport voor de eigenaar van {bedrijf}.

Bedrijfsprofiel:
{profiel}

Focus: {focus}
Onderzoeksvragen: {vragen}

Concurrenten (gevonden via zoeken; inhoud van hun websites):
{concurrenten}
{feedback}
Schrijf in Markdown met precies deze koppen:
## Samenvatting
## Zo presenteert {bedrijf} zich
## Concurrentievergelijking
(een Markdown-tabel: Bedrijf | Aanbod | Opvallend | Prijsindicatie — alleen wat in de bronnen staat, anders "onbekend")
## Kansen
(3-5 concrete punten)
## Drie taken die een digitale medewerker morgen kan overnemen
(specifiek voor dit bedrijf, met per taak een geschatte tijdsbesparing per maand)

Wees concreet en eerlijk; geen marketingtaal, geen verzonnen cijfers over concurrenten. Max. 550 woorden."""

REVIEW_REPLIES = """Schrijf namens {bedrijf} een openbaar antwoord op elke review hieronder (ze komen onder de review op Google te staan).

Bedrijfsprofiel:
{profiel}

Analyse:
{analyse}

{input}
{feedback}
Regels:
- Aanspreekvorm "{aanspreekvorm}", toon: {toon}. Klink als een mens van het bedrijf, niet als een robot. Geen standaardzinnen die onder elke review hetzelfde zijn.
- Noem de reviewer bij voornaam als die bekend is. Reageer op iets specifieks uit de review.
- Positief: bedank oprecht en kort (2-3 zinnen), eventueel een uitnodiging om terug te komen.
- Negatief: erken het probleem, bied excuses waar terecht, geef GEEN schuld aan de klant, deel geen privé-informatie,
  beloof geen compensatie, en nodig uit om het offline op te lossen (bel/mail ons — gebruik contactgegevens uit het profiel als die er zijn).
- Maximaal ca. 80 woorden per antwoord. Ondertekenen met "Team {bedrijf}" (of een voornaam als die op de website staat).

Geef JSON:
{{"antwoorden": [{{"nr": number, "antwoord": str}}]}}"""

RANK_OPPORTUNITIES = """Je bent accountmanager van {bedrijf}. Beoordeel welke van deze gevonden kansen echt interessant zijn.

Bedrijf: {diensten}
Regio: {regio} · Ideale klant: {klant}
Vandaag: {vandaag}

Gevonden kandidaten (JSON, alleen deze bestaan — verzin niets):
{kandidaten}

Regels:
- score 0-100: past de opdracht bij wat dit bedrijf levert, ligt het in hun regio (landelijke opdrachten kunnen ook),
  is het haalbaar (genoeg dagen tot de deadline), is het een concrete kans (geen algemeen nieuws of vacature)?
- Neem alleen kandidaten met score >= 55 op, maximaal 12, beste eerst.
- "waarom": 1 concrete zin met feiten uit de kandidaat (opdrachtgever, omvang, locatie).
- "actie": 1 concrete volgende stap (bv. "Vóór 12 jan inschrijven via Mercell; vraag de bestekstukken op",
  "Bel de projectontwikkelaar: installatiepartner nog niet bekend").
- "outreach": schrijf voor de beste kans die GEEN aanbesteding is een korte eerste e-mail (max 120 woorden,
  aanspreekvorm {aanspreekvorm}). Geen verzonnen namen of feiten. Laat weg als er zo'n kans niet is.

Geef JSON:
{{
  "samenvatting": str,               // 2 zinnen: wat is er gevonden, waar zit de beste kans
  "kansen": [{{"id": str, "score": number, "waarom": str, "actie": str}}],
  "outreach": {{"id": str, "onderwerp": str, "email": str}} | null
}}"""

REVIEW = """Je bent de kwaliteitscontroleur. Controleer het resultaat van de taak "{taak}" voor {bedrijf}.

Bronnen (bedrijfsprofiel en invoer):
{profiel}
{input}

Resultaat:
{resultaat}

Controleer: (1) zijn alle vragen/wensen behandeld, (2) staan er feiten of prijzen in die NIET uit de bronnen komen
zonder dat ze als indicatief/aanname gemarkeerd zijn, (3) past de toon, (4) is het direct bruikbaar.

Geef JSON:
{{
  "score": number,                    // 1-10
  "goed": [str],                      // max 3
  "problemen": [str],                 // concreet; leeg als er niets mis is
  "verbeteropdracht": str | null      // instructie voor herschrijven als score < 7
}}"""

ROI = """Een medewerker van {bedrijf} ({sector}) voert deze taak handmatig uit: "{taak}".
Concreet ging het om: {samenvatting}

Schat realistisch:
- hoeveel minuten een medewerker hier handmatig mee bezig is (lezen, opzoeken, schrijven, controleren);
- hoe vaak dit soort taak per maand voorkomt bij een bedrijf van dit type.

Geef JSON:
{{"handmatig_minuten": number, "aantal_per_maand": number, "uitleg": str}}   // uitleg: 1 zin"""
