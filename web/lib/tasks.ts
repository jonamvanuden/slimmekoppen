import type { TaskKey } from "./agent";
import type { Lang } from "./i18n";

export type TaskMeta = {
  key: TaskKey;
  label: string;
  short: string;
  result: string;
  placeholder: string;
  inputLabel: string;
  optionalInput?: boolean;
  badge?: string;
  sample: string;
  steps: { key: string; label: string }[];
};

const common = {
  intake: { key: "intake", label: "Opdracht ontvangen" },
  document: { key: "document", label: "Document lezen" },
  company: { key: "company", label: "Bedrijf onderzoeken" },
  review: { key: "review", label: "Kwaliteitscontrole" },
  finalize: { key: "finalize", label: "Opleveren" },
};

/** All demo inputs below are fictional / anonymised. */
export const TASKS: TaskMeta[] = [
  {
    key: "opportunities",
    label: "Opdrachten & aanbestedingen vinden",
    short: "Doorzoekt TenderNed, EU-aanbestedingen, projecten en nieuws op opdrachten die bij jouw bedrijf passen.",
    result: "Lijst met echte, open kansen",
    inputLabel: "Waar zoek je naar? (optioneel) — regio, type klant, minimale omvang",
    placeholder: "Leeg laten = op basis van je website. Of bijv. “Alleen provincie Utrecht, liefst scholen en zorginstellingen.”",
    optionalInput: true,
    badge: "Nieuw",
    sample: "Vooral opdrachten in onze eigen regio, bij scholen, zorginstellingen, gemeenten en woningcorporaties.",
    steps: [common.intake, common.company, { key: "analyze", label: "Zoekplan maken" }, { key: "sources", label: "Bronnen doorzoeken" }, { key: "execute", label: "Kansen beoordelen" }, common.finalize],
  },
  {
    key: "reviews",
    label: "Google-reviews beantwoorden",
    short: "Zoekt je bedrijf op Google, analyseert de reviews en schrijft per review een antwoord.",
    result: "Reviewanalyse + conceptantwoorden",
    inputLabel: "Laat leeg — dan haalt hij je Google-reviews zelf op. Of plak hier reviews",
    placeholder: "Leeg laten = reviews van Google ophalen. Of plak reviews, bijv. uit Google Maps, Trustpilot of Facebook.",
    optionalInput: true,
    sample:
      "Marieke B. ★★★★★ — 2 weken geleden\nSuper geholpen! Binnen een dag langs geweest en alles netjes opgeruimd achtergelaten. Aanrader.\n\nPeter van D. ★★☆☆☆ — 1 maand geleden\nVakwerk, maar twee keer een afspraak verzet zonder bericht vooraf. Ik heb er een vrije dag voor opgenomen.\n\nAnoniem ★★★★☆ — 3 maanden geleden\nGoede prijs en vriendelijke monteur. De offerte duurde wel een week voordat ik hem kreeg.\n\nS. Yilmaz ★☆☆☆☆ — 1 week geleden\nNa de reparatie lekt het nog steeds. Gebeld maar niemand belt terug.",
    steps: [common.intake, common.company, { key: "reviews", label: "Reviews verzamelen" }, { key: "analyze", label: "Reviews analyseren" }, { key: "execute", label: "Antwoorden schrijven" }, common.review, common.finalize],
  },
  {
    key: "inquiry",
    label: "Klantvraag beantwoorden",
    short: "Leest de vraag, zoekt het antwoord op je website en schrijft een reactie in jouw toon.",
    result: "Een verzendklaar antwoord",
    inputLabel: "Plak een (geanonimiseerde) klantvraag of e-mail",
    placeholder: "Bijv. “Goedemiddag, wat kost het bij jullie om … en kunnen jullie volgende week al?”",
    sample:
      "Hallo,\n\nIk heb jullie website bekeken en ben benieuwd wat jullie voor mij kunnen betekenen. Wat zijn ongeveer de kosten en hoe snel zouden jullie kunnen beginnen? Ik zou ook graag weten of jullie in de regio Utrecht werken.\n\nAlvast bedankt!\nMet vriendelijke groet,\nS. de Groot",
    steps: [common.intake, common.company, { key: "analyze", label: "Vraag analyseren" }, { key: "execute", label: "Antwoord schrijven" }, common.review, common.finalize],
  },
  {
    key: "quote",
    label: "Offerte opstellen",
    short: "Zet een aanvraag om in een offerte met regels, prijzen van je site en btw.",
    result: "Een complete conceptofferte",
    inputLabel: "Wat wil de klant? Plak de aanvraag of beschrijf hem kort",
    placeholder: "Bijv. “Klant wil 3 werkplekken ingericht, inclusief installatie en een jaar onderhoud.”",
    sample:
      "Offerteaanvraag via het contactformulier:\n\nWij zijn een kantoor met 12 medewerkers en zoeken voor ons nieuwe pand een partij die het geheel kan verzorgen. Graag een offerte voor jullie standaarddienst voor 12 personen, eenmalige opstartkosten en een jaarcontract voor onderhoud/ondersteuning. Start bij voorkeur per 1 februari.\n\nGroet,\nM. Jansen – Office manager",
    steps: [common.intake, common.company, { key: "analyze", label: "Aanvraag analyseren" }, { key: "execute", label: "Offerte opstellen" }, common.review, common.finalize],
  },
  {
    key: "document",
    label: "Document verwerken",
    short: "Leest een factuur, order, contract of brief en haalt alle gegevens en actiepunten eruit.",
    result: "Gestructureerde gegevens + actiepunten",
    inputLabel: "Upload een document (pdf, Word, Excel, e-mail of foto) — of plak de tekst",
    placeholder: "Plak hier de tekst van een factuur, inkooporder, contract…",
    sample:
      "FACTUUR\nGroothandel Noordster B.V. · Industrieweg 14 · 8000 AA Zwolle · KvK 00000000\n\nFactuurnummer: NS-2026-0418\nFactuurdatum: 12-11-2026\nVervaldatum: 26-11-2026\nKlantnummer: K-1042\n\nAan: Voorbeeldbedrijf B.V., t.a.v. administratie\n\nOmschrijving | Aantal | Prijs | Totaal\nVerpakkingsdozen 40x30x20 | 500 | € 0,62 | € 310,00\nTape transparant 50mm | 48 | € 1,85 | € 88,80\nPallet-wikkelfolie | 6 | € 14,50 | € 87,00\nBezorgkosten | 1 | € 35,00 | € 35,00\n\nSubtotaal € 520,80\nBtw 21% € 109,37\nTotaal € 630,17\n\nBetaling binnen 14 dagen op NL00 BANK 0000 0000 00 o.v.v. factuurnummer. Bij te late betaling wordt 2% rente per maand berekend.",
    steps: [common.intake, common.company, { key: "analyze", label: "Gegevens uit document halen" }, { key: "execute", label: "Verwerkingsrapport maken" }, common.review, common.finalize],
  },
  {
    key: "research",
    label: "Bedrijfs- & concurrentieonderzoek",
    short: "Onderzoekt je bedrijf en concurrenten online en zet kansen op een rij.",
    result: "Een kort onderzoeksrapport",
    inputLabel: "Waar ben je benieuwd naar? (optioneel)",
    optionalInput: true,
    placeholder: "Bijv. “Hoe onderscheiden wij ons van andere aanbieders in de regio?”",
    sample: "Hoe positioneren wij ons ten opzichte van concurrenten in de regio, en waar laten we kansen liggen?",
    steps: [common.intake, common.company, { key: "competitors", label: "Concurrenten zoeken" }, { key: "analyze", label: "Onderzoeksvragen bepalen" }, { key: "execute", label: "Rapport schrijven" }, common.review, common.finalize],
  },
];

const de = {
  intake: { key: "intake", label: "Auftrag erhalten" },
  document: { key: "document", label: "Dokument lesen" },
  company: { key: "company", label: "Unternehmen analysieren" },
  review: { key: "review", label: "Qualitätskontrolle" },
  finalize: { key: "finalize", label: "Übergeben" },
};

/** German demo tasks (felix). All samples are fictional. */
export const TASKS_DE: TaskMeta[] = [
  {
    key: "opportunities",
    label: "Aufträge & Ausschreibungen finden",
    short: "Durchsucht EU-Ausschreibungen, Projekte und News nach Aufträgen, die zu Ihrem Unternehmen passen.",
    result: "Liste echter, offener Chancen",
    inputLabel: "Wonach suchen Sie? (optional) – Region, Kundentyp, Mindestgröße",
    placeholder: "Leer lassen = auf Basis Ihrer Website. Oder z. B. „Nur NRW, am liebsten Schulen und Kliniken.“",
    optionalInput: true,
    badge: "Neu",
    sample: "Vor allem Aufträge in unserer Region, bei Schulen, Kliniken, Kommunen und Wohnungsbaugesellschaften.",
    steps: [de.intake, de.company, { key: "analyze", label: "Suchplan erstellen" }, { key: "sources", label: "Quellen durchsuchen" }, { key: "execute", label: "Chancen bewerten" }, de.finalize],
  },
  {
    key: "reviews",
    label: "Google-Bewertungen beantworten",
    short: "Findet Ihr Unternehmen bei Google, analysiert die Bewertungen und schreibt zu jeder eine Antwort.",
    result: "Bewertungsanalyse + Antwortentwürfe",
    inputLabel: "Leer lassen – dann holt Felix Ihre Google-Bewertungen selbst. Oder hier Bewertungen einfügen",
    placeholder: "Leer lassen = Bewertungen von Google abrufen. Oder Bewertungen einfügen, z. B. aus Google Maps, Trustpilot oder ProvenExpert.",
    optionalInput: true,
    sample:
      "Katrin M. ★★★★★ — vor 2 Wochen\nSuper schnell geholfen! Am nächsten Tag war jemand da und alles wurde sauber hinterlassen. Absolut empfehlenswert.\n\nThomas W. ★★☆☆☆ — vor 1 Monat\nGute Arbeit, aber der Termin wurde zweimal ohne Vorwarnung verschoben. Ich hatte mir extra frei genommen.\n\nAnonym ★★★★☆ — vor 3 Monaten\nFairer Preis und freundlicher Monteur. Auf das Angebot musste ich allerdings eine Woche warten.\n\nM. Yıldız ★☆☆☆☆ — vor 1 Woche\nNach der Reparatur tropft es immer noch. Angerufen, aber niemand ruft zurück.",
    steps: [de.intake, de.company, { key: "reviews", label: "Bewertungen sammeln" }, { key: "analyze", label: "Bewertungen analysieren" }, { key: "execute", label: "Antworten schreiben" }, de.review, de.finalize],
  },
  {
    key: "inquiry",
    label: "Kundenanfrage beantworten",
    short: "Liest die Anfrage, sucht die Antwort auf Ihrer Website und schreibt eine Antwort in Ihrem Ton.",
    result: "Eine versandfertige Antwort",
    inputLabel: "Fügen Sie eine (anonymisierte) Kundenanfrage oder E-Mail ein",
    placeholder: "z. B. „Guten Tag, was kostet bei Ihnen … und ginge es schon nächste Woche?“",
    sample:
      "Guten Tag,\n\nich habe mir Ihre Website angesehen und würde gern wissen, was Sie für mich tun können. Mit welchen Kosten muss ich ungefähr rechnen und wie schnell könnten Sie anfangen? Sind Sie auch im Raum Köln tätig?\n\nVielen Dank vorab!\nMit freundlichen Grüßen\nS. Becker",
    steps: [de.intake, de.company, { key: "analyze", label: "Anfrage analysieren" }, { key: "execute", label: "Antwort schreiben" }, de.review, de.finalize],
  },
  {
    key: "quote",
    label: "Angebot erstellen",
    short: "Macht aus einer Anfrage ein Angebot mit Positionen, Preisen von Ihrer Website und MwSt.",
    result: "Ein vollständiger Angebotsentwurf",
    inputLabel: "Was möchte der Kunde? Anfrage einfügen oder kurz beschreiben",
    placeholder: "z. B. „Kunde möchte 3 Arbeitsplätze eingerichtet, inklusive Installation und einem Jahr Wartung.“",
    sample:
      "Angebotsanfrage über das Kontaktformular:\n\nWir sind ein Büro mit 12 Mitarbeitenden und suchen für unsere neuen Räume einen Partner, der alles übernimmt. Bitte ein Angebot für Ihre Standardleistung für 12 Personen, einmalige Einrichtungskosten und einen Jahresvertrag für Wartung/Support. Start möglichst zum 1. Februar.\n\nViele Grüße\nM. Schneider – Office Management",
    steps: [de.intake, de.company, { key: "analyze", label: "Anfrage analysieren" }, { key: "execute", label: "Angebot erstellen" }, de.review, de.finalize],
  },
  {
    key: "document",
    label: "Dokument verarbeiten",
    short: "Liest Rechnung, Bestellung, Vertrag oder Brief und zieht alle Daten und To-dos heraus.",
    result: "Strukturierte Daten + To-dos",
    inputLabel: "Dokument hochladen (PDF, Word, Excel, E-Mail oder Foto) – oder Text einfügen",
    placeholder: "Text einer Rechnung, Bestellung, eines Vertrags… hier einfügen",
    sample:
      "RECHNUNG\nNordstern Großhandel GmbH · Industriestraße 14 · 50667 Köln · HRB 00000\n\nRechnungsnummer: NS-2026-0418\nRechnungsdatum: 12.11.2026\nFällig am: 26.11.2026\nKundennummer: K-1042\n\nAn: Beispiel GmbH, z. Hd. Buchhaltung\n\nBeschreibung | Menge | Preis | Gesamt\nVersandkartons 40x30x20 | 500 | 0,62 € | 310,00 €\nPacktape transparent 50 mm | 48 | 1,85 € | 88,80 €\nPalettenstretchfolie | 6 | 14,50 € | 87,00 €\nLieferkosten | 1 | 35,00 € | 35,00 €\n\nZwischensumme 520,80 €\nMwSt. 19 % 98,95 €\nGesamt 619,75 €\n\nZahlbar innerhalb von 14 Tagen auf DE00 0000 0000 0000 0000 00 unter Angabe der Rechnungsnummer.",
    steps: [de.intake, de.company, { key: "analyze", label: "Daten aus dem Dokument extrahieren" }, { key: "execute", label: "Verarbeitungsbericht erstellen" }, de.review, de.finalize],
  },
  {
    key: "research",
    label: "Firmen- & Wettbewerbsanalyse",
    short: "Analysiert Ihr Unternehmen und Ihre Wettbewerber online und zeigt Chancen auf.",
    result: "Ein kurzer Analysebericht",
    inputLabel: "Was interessiert Sie besonders? (optional)",
    optionalInput: true,
    placeholder: "z. B. „Wie heben wir uns von anderen Anbietern in der Region ab?“",
    sample: "Wie positionieren wir uns gegenüber Wettbewerbern in der Region, und wo lassen wir Chancen liegen?",
    steps: [de.intake, de.company, { key: "competitors", label: "Wettbewerber suchen" }, { key: "analyze", label: "Fragestellungen festlegen" }, { key: "execute", label: "Bericht schreiben" }, de.review, de.finalize],
  },
];

export const tasksFor = (lang: Lang) => (lang === "de" ? TASKS_DE : TASKS);
export const taskByKey = (k: TaskKey, lang: Lang = "nl") => tasksFor(lang).find((t) => t.key === k)!;
export const docStep = (lang: Lang) => (lang === "de" ? de.document : common.document);

export const ACCEPT = ".pdf,.docx,.xlsx,.pptx,.txt,.md,.csv,.eml,.png,.jpg,.jpeg";

export { common as COMMON_STEPS };
