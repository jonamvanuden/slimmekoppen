import type { Lang } from "./i18n";

export type IconKey = "star" | "chat" | "quote" | "file" | "radar" | "target";

type Content = {
  topics: { label: string; icon: IconKey }[];
  promise: string[];
  demo: { eyebrow: string; title: string; accent: string; lead: string };
  what: { eyebrow: string; title: string; lead: string };
  capabilities: { icon: IconKey; title: string; text: string; example: string }[];
  how: { title: string; text: string }[];
  savings: { eyebrow: string; title: string; lead: string };
  prices: { eyebrow: string; title: string; popular: string; note: string };
  plans: {
    name: string;
    price: string;
    unit: string;
    featured?: boolean;
    text: string;
    points: string[];
    cta: { href: string; label: string };
  }[];
  faqHead: { eyebrow: string; title: string };
  faq: { q: string; a: string }[];
  final: { title: string; text: string; primary: string; secondary: string };
};

const nl: Content = {
  topics: [
    { label: "Opdrachten", icon: "target" },
    { label: "Reviews", icon: "star" },
    { label: "Klantvragen", icon: "chat" },
    { label: "Offertes", icon: "quote" },
    { label: "Documenten", icon: "file" },
    { label: "Onderzoek", icon: "radar" },
  ],
  promise: ["Geen ingewikkelde AI-verhalen", "Geen eindeloze consultancytrajecten", "Gewoon werk dat af is"],
  demo: {
    eyebrow: "Live demo",
    title: "Probeer het zelf —",
    accent: "met jouw eigen bedrijf",
    lead: "Eén klik: de digitale medewerker analyseert je bedrijf en laat zien welke 13 taken hij voor jóú kan doen — van offertes en concurrentieonderzoek tot een complete campagne. Kies er één en kijk live mee.",
  },
  what: {
    eyebrow: "Wat het doet",
    title: "Werk dat blijft liggen, ligt morgen klaar",
    lead: "Een digitale medewerker leest, zoekt op, schrijft en controleert — net als een collega. Alleen sneller, en nooit ziek.",
  },
  capabilities: [
    { icon: "target", title: "Opdrachten & aanbestedingen vinden", text: "Doorzoekt elke dag TenderNed, Europese aanbestedingen, bouwprojecten en nieuws, en zet de opdrachten die echt bij jou passen op een rij — met deadline en volgende stap.", example: "± 3 uur zoeken → 2 min per week" },
    { icon: "star", title: "Google-reviews beantwoorden", text: "Leest je Google-reviews, ziet waar klanten blij en boos over zijn en schrijft per review een persoonlijk antwoord. Negatieve reviews eerst.", example: "± 8 min → 20 sec per review" },
    { icon: "chat", title: "Klantvragen beantwoorden", text: "Leest elke mail of formulier, zoekt het antwoord op in jouw informatie en schrijft een reactie in jouw toon. Jij drukt alleen nog op verzenden.", example: "± 15 min → 30 sec per vraag" },
    { icon: "quote", title: "Offertes opstellen", text: "Zet een aanvraag om in een complete offerte met jouw producten, prijzen, btw en voorwaarden. Onzekere prijzen worden netjes gemarkeerd.", example: "± 45 min → 1 min per offerte" },
    { icon: "file", title: "Documenten verwerken", text: "Facturen, orders, contracten of cv’s: alle gegevens eruit, netjes gestructureerd, met actiepunten. Klaar om in je systeem te zetten.", example: "± 20 min → 40 sec per document" },
    { icon: "radar", title: "Bedrijfs- & concurrentieonderzoek", text: "Zoekt uit wat concurrenten aanbieden en vragen, en zet kansen op een rij. Elke week een vers overzicht in je inbox.", example: "± 4 uur → 2 min per rapport" },
  ],
  how: [
    { title: "Kennismaken", text: "We kijken samen welke taak je de meeste tijd kost. 30 minuten, gratis." },
    { title: "Inwerken", text: "De digitale medewerker leert jouw bedrijf, producten en toon kennen." },
    { title: "Aan het werk", text: "Hij doet het werk, jij keurt goed. Na een maand zie je precies wat het oplevert." },
  ],
  savings: { eyebrow: "Besparing", title: "Reken het zelf uit", lead: "Schuif met je eigen cijfers. Geen kleine lettertjes: dit is de rekensom die wij ook maken." },
  prices: { eyebrow: "Prijzen", title: "Helder geprijsd, begin klein", popular: "Meest gekozen", note: "Alle prijzen excl. btw." },
  plans: [
    { name: "Gratis demo", price: "€ 0", unit: "", text: "Zie direct wat een digitale medewerker met jouw eigen bedrijf doet.", points: ["Met je eigen website en documenten", "Resultaat direct te gebruiken", "Geen account, geen verplichtingen"], cta: { href: "#demo", label: "Probeer het nu" } },
    { name: "Digitale medewerker", price: "vanaf € 500", unit: "per maand", featured: true, text: "Een vaste collega die elke dag dezelfde taken foutloos oppakt.", points: ["Gekoppeld aan mail, agenda of administratie", "Jij keurt goed voordat iets de deur uitgaat", "Onderhoud, updates en monitoring inbegrepen", "Maandelijks opzegbaar"], cta: { href: "/contact?interesse=medewerker", label: "Huur een digitale medewerker" } },
    { name: "Advies & maatwerk", price: "€ 50 – 100", unit: "per uur", text: "Samen uitzoeken welke taken het meeste opleveren, of iets specifieks laten bouwen.", points: ["Praktisch, geen rapporten voor de la", "Afgestemd op jouw software", "Kleine stappen, snel resultaat"], cta: { href: "/contact?interesse=maatwerk", label: "Plan een gesprek" } },
    { name: "Bedrijfsautomatisering", price: "Op projectbasis", unit: "vaste prijs vooraf", text: "Complete processen automatiseren, van aanvraag tot factuur.", points: ["Vaste prijs, vooraf afgesproken", "Koppelingen met je bestaande systemen", "Inclusief overdracht en uitleg"], cta: { href: "/contact?interesse=automatisering", label: "Vraag een voorstel aan" } },
  ],
  faqHead: { eyebrow: "Veelgestelde vragen", title: "Even eerlijk" },
  faq: [
    { q: "Wat gebeurt er met mijn gegevens?", a: "In de demo worden geüploade bestanden direct na het lezen verwijderd en demo-resultaten na 14 dagen. Gebruik bij voorkeur geanonimiseerde voorbeelden. Voor klanten draaien we op Europese servers met een verwerkersovereenkomst volgens de AVG." },
    { q: "Wat als de digitale medewerker een fout maakt?", a: "Daarom werkt hij met een kwaliteitscontrole én jouw goedkeuring. Hij verzint geen prijzen of toezeggingen: wat hij niet zeker weet, markeert hij of vraagt hij na. Jij beslist wat er verstuurd wordt." },
    { q: "Moet ik iets technisch kunnen?", a: "Nee. Wij regelen de koppelingen met je mailbox, website of administratie. Jij merkt alleen dat er werk klaarligt." },
    { q: "Hoe snel draait het bij mij?", a: "Een eerste digitale medewerker voor één taak draait meestal binnen twee weken. We beginnen klein, met de taak die je de meeste tijd kost." },
  ],
  final: { title: "Klaar met werk dat elke dag terugkomt?", text: "30 minuten, vrijblijvend. Je weet daarna precies wat het oplevert en wat het kost.", primary: "Plan een gesprek", secondary: "Eerst de demo" },
};

const de: Content = {
  topics: [
    { label: "Aufträge", icon: "target" },
    { label: "Bewertungen", icon: "star" },
    { label: "Kundenanfragen", icon: "chat" },
    { label: "Angebote", icon: "quote" },
    { label: "Dokumente", icon: "file" },
    { label: "Marktanalyse", icon: "radar" },
  ],
  promise: ["Keine komplizierten KI-Geschichten", "Keine endlosen Beratungsprojekte", "Einfach erledigte Arbeit"],
  demo: {
    eyebrow: "Live-Demo",
    title: "Testen Sie es selbst –",
    accent: "mit Ihrem eigenen Unternehmen",
    lead: "Ein Klick: Felix analysiert Ihr Unternehmen und zeigt, welche 13 Aufgaben er für Sie übernehmen kann – von Angeboten und Wettbewerbsanalyse bis zur kompletten Kampagne. Wählen Sie eine aus und schauen Sie live zu.",
  },
  what: {
    eyebrow: "Was Felix kann",
    title: "Arbeit, die liegen bleibt, ist morgen erledigt",
    lead: "Ein digitaler Mitarbeiter liest, recherchiert, schreibt und prüft – wie ein Kollege. Nur schneller und nie krank.",
  },
  capabilities: [
    { icon: "target", title: "Aufträge & Ausschreibungen finden", text: "Durchsucht täglich europäische Ausschreibungen, Bauprojekte und News und listet die Aufträge, die wirklich zu Ihnen passen – mit Frist und nächstem Schritt.", example: "ca. 3 Std. Suche → 2 Min. pro Woche" },
    { icon: "star", title: "Google-Bewertungen beantworten", text: "Liest Ihre Google-Bewertungen, erkennt, worüber Kunden sich freuen oder ärgern, und schreibt zu jeder eine persönliche Antwort. Negative Bewertungen zuerst.", example: "ca. 8 Min. → 20 Sek. pro Bewertung" },
    { icon: "chat", title: "Kundenanfragen beantworten", text: "Liest jede E-Mail und jedes Formular, sucht die Antwort in Ihren Informationen und formuliert sie in Ihrem Ton. Sie drücken nur noch auf Senden.", example: "ca. 15 Min. → 30 Sek. pro Anfrage" },
    { icon: "quote", title: "Angebote erstellen", text: "Macht aus einer Anfrage ein vollständiges Angebot mit Ihren Produkten, Preisen, MwSt. und Bedingungen. Unsichere Preise werden sauber markiert.", example: "ca. 45 Min. → 1 Min. pro Angebot" },
    { icon: "file", title: "Dokumente verarbeiten", text: "Rechnungen, Bestellungen, Verträge oder Lebensläufe: alle Daten heraus, sauber strukturiert, mit To-dos. Bereit für Ihr System.", example: "ca. 20 Min. → 40 Sek. pro Dokument" },
    { icon: "radar", title: "Firmen- & Wettbewerbsanalyse", text: "Findet heraus, was Wettbewerber anbieten und verlangen, und zeigt Ihre Chancen. Jede Woche ein frischer Überblick im Postfach.", example: "ca. 4 Std. → 2 Min. pro Bericht" },
  ],
  how: [
    { title: "Kennenlernen", text: "Wir schauen gemeinsam, welche Aufgabe Sie am meisten Zeit kostet. 30 Minuten, kostenlos." },
    { title: "Einarbeiten", text: "Felix lernt Ihr Unternehmen, Ihre Produkte und Ihren Ton kennen." },
    { title: "Loslegen", text: "Er erledigt die Arbeit, Sie geben frei. Nach einem Monat sehen Sie genau, was es bringt." },
  ],
  savings: { eyebrow: "Ersparnis", title: "Rechnen Sie selbst nach", lead: "Schieben Sie mit Ihren eigenen Zahlen. Kein Kleingedrucktes: Das ist genau die Rechnung, die wir auch machen." },
  prices: { eyebrow: "Preise", title: "Klare Preise, klein anfangen", popular: "Am beliebtesten", note: "Alle Preise zzgl. MwSt." },
  plans: [
    { name: "Kostenlose Demo", price: "0 €", unit: "", text: "Sehen Sie sofort, was ein digitaler Mitarbeiter mit Ihrem eigenen Unternehmen macht.", points: ["Mit Ihrer eigenen Website und Ihren Dokumenten", "Ergebnis sofort nutzbar", "Kein Konto, keine Verpflichtungen"], cta: { href: "#demo", label: "Jetzt testen" } },
    { name: "Digitaler Mitarbeiter", price: "ab 500 €", unit: "pro Monat", featured: true, text: "Ein fester Kollege, der jeden Tag dieselben Aufgaben fehlerfrei erledigt.", points: ["Verbunden mit E-Mail, Kalender oder Buchhaltung", "Sie geben frei, bevor etwas rausgeht", "Wartung, Updates und Monitoring inklusive", "Monatlich kündbar"], cta: { href: "/contact?interesse=medewerker", label: "Digitalen Mitarbeiter einstellen" } },
    { name: "Beratung & Entwicklung", price: "50 – 100 €", unit: "pro Stunde", text: "Gemeinsam herausfinden, welche Aufgaben am meisten bringen – oder etwas Spezifisches bauen lassen.", points: ["Praktisch, keine Berichte für die Schublade", "Abgestimmt auf Ihre Software", "Kleine Schritte, schnelle Ergebnisse"], cta: { href: "/contact?interesse=maatwerk", label: "Gespräch vereinbaren" } },
    { name: "Prozessautomatisierung", price: "Projektpreis", unit: "Festpreis vorab", text: "Komplette Prozesse automatisieren – von der Anfrage bis zur Rechnung.", points: ["Festpreis, vorab vereinbart", "Anbindung an Ihre bestehenden Systeme", "Inklusive Übergabe und Einweisung"], cta: { href: "/contact?interesse=automatisering", label: "Angebot anfordern" } },
  ],
  faqHead: { eyebrow: "Häufige Fragen", title: "Ganz ehrlich" },
  faq: [
    { q: "Was passiert mit meinen Daten?", a: "In der Demo werden hochgeladene Dateien direkt nach dem Lesen gelöscht und Demo-Inhalte nach 14 Tagen. Bitte verwenden Sie möglichst anonymisierte Beispiele. Für Kunden arbeiten wir auf europäischen Servern mit einem Auftragsverarbeitungsvertrag nach DSGVO." },
    { q: "Was, wenn der digitale Mitarbeiter einen Fehler macht?", a: "Deshalb arbeitet er mit einer Qualitätskontrolle und Ihrer Freigabe. Er erfindet keine Preise oder Zusagen: Was er nicht sicher weiß, markiert er oder fragt nach. Sie entscheiden, was verschickt wird." },
    { q: "Muss ich technisch versiert sein?", a: "Nein. Wir kümmern uns um die Anbindung an Ihr Postfach, Ihre Website oder Buchhaltung. Sie merken nur, dass Arbeit erledigt bereitliegt." },
    { q: "Wie schnell läuft das bei mir?", a: "Ein erster digitaler Mitarbeiter für eine Aufgabe läuft meist innerhalb von zwei Wochen. Wir fangen klein an – mit der Aufgabe, die Sie am meisten Zeit kostet." },
  ],
  final: { title: "Genug von Arbeit, die jeden Tag wiederkommt?", text: "30 Minuten, unverbindlich. Danach wissen Sie genau, was es bringt und was es kostet.", primary: "Gespräch vereinbaren", secondary: "Erst die Demo" },
};

export const CONTENT: Record<Lang, Content> = { nl, de };
