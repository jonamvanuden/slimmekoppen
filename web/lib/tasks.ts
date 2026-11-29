import type { TaskKey } from "./agent";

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
    key: "reviews",
    label: "Google-reviews beantwoorden",
    short: "Zoekt je bedrijf op Google, analyseert de reviews en schrijft per review een antwoord.",
    result: "Reviewanalyse + conceptantwoorden",
    inputLabel: "Laat leeg — dan haalt hij je Google-reviews zelf op. Of plak hier reviews",
    placeholder: "Leeg laten = reviews van Google ophalen. Of plak reviews, bijv. uit Google Maps, Trustpilot of Facebook.",
    optionalInput: true,
    badge: "Nieuw",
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

export const taskByKey = (k: TaskKey) => TASKS.find((t) => t.key === k)!;

export const ACCEPT = ".pdf,.docx,.xlsx,.pptx,.txt,.md,.csv,.eml,.png,.jpg,.jpeg";

export { common as COMMON_STEPS };
