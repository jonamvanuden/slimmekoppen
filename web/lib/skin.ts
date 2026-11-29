/**
 * One site, six looks. The subdomain picks the skin:
 *   <domain>        — default: the original SlimmeKoppen look (orange, clean cards, laptop hero) — also any unknown subdomain
 *   sanne.<domain>  — Sanne, the robot colleague (navy + electric blue)
 *   henk.<domain>   — a team of illustrated digital colleagues, the live log is a chat
 *   noor.<domain>   — "werkbon": bold print/poster look, the live log prints like a receipt
 *   felix.<domain>  — German site; Felix, black/red/gold
 *   stella.<domain> — Stella: warm, soft mauve/rose on cream, photo hero, calm editorial type
 * Locally: henk.localhost:3047 works, or set SKIN=henk.
 */
import type { Lang } from "./i18n";

export type Skin = "default" | "sanne" | "henk" | "noor" | "felix" | "stella";
export const SKINS: Skin[] = ["default", "sanne", "henk", "noor", "felix", "stella"];

/** felix.<domain> is the German-language site. */
export const LANG_OF: Record<Skin, Lang> = { default: "nl", sanne: "nl", henk: "nl", noor: "nl", felix: "de", stella: "nl" };

export function skinFromHost(host: string | null | undefined): Skin {
  const forced = process.env.SKIN as Skin | undefined;
  if (forced && SKINS.includes(forced)) return forced;
  const sub = (host ?? "").toLowerCase().split(":")[0].split(".")[0];
  return (SKINS as string[]).includes(sub) ? (sub as Skin) : "default"; // bare domain, www, anything unknown
}

export const HERO: Record<Skin, { eyebrow: string; before: string; highlight: string; after?: string; lead: string; cta: string }> = {
  default: {
    eyebrow: "Zonder Hoofdpijn",
    before: "Slimme digitale medewerkers die",
    highlight: "écht werk doen",
    lead: "Geen ingewikkelde AI-verhalen. Geen eindeloze consultancytrajecten. Probeer het zelf, met jouw eigen bedrijf.",
    cta: "Probeer het gratis",
  },
  sanne: {
    eyebrow: "Zonder Hoofdpijn",
    before: "Slimme digitale medewerkers die",
    highlight: "écht werk doen",
    lead: "Geen ingewikkelde AI-verhalen. Geen eindeloze consultancytrajecten. Probeer het zelf, met jouw eigen bedrijf.",
    cta: "Probeer het gratis",
  },
  henk: {
    eyebrow: "Je nieuwe collega’s",
    before: "Maak kennis met Henk,",
    highlight: "Fatima, Daan, Lotte, Noah en Mila",
    lead: "Zes digitale collega’s die klantvragen beantwoorden, offertes maken, papierwerk verwerken, de markt in de gaten houden, Google-reviews beantwoorden en nieuwe opdrachten voor je vinden. Geen AI-verhalen: geef ze een taak en kijk mee.",
    cta: "Geef Henk een taak",
  },
  noor: {
    eyebrow: "Werkbon nr. 001",
    before: "Werk erin.",
    highlight: "Werk eruit.",
    after: "Zonder koppijn.",
    lead: "Geen ingewikkelde AI-verhalen. Geen eindeloze consultancytrajecten. Gewoon slimme digitale medewerkers die écht werk voor je doen. Probeer het zelf, met jouw eigen bedrijf.",
    cta: "Schrijf een werkbon",
  },
  felix: {
    eyebrow: "Ohne Kopfschmerzen",
    before: "Felix –",
    highlight: "Ihr digitaler Mitarbeiter",
    lead: "Keine komplizierten KI-Geschichten. Keine endlosen Beratungsprojekte. Einfach ein digitaler Mitarbeiter, der echte Arbeit erledigt. Testen Sie es selbst – mit Ihrem eigenen Unternehmen.",
    cta: "Felix eine Aufgabe geben",
  },
  stella: {
    eyebrow: "Jouw AI-partner voor slimmer werken",
    before: "Denk verder.",
    highlight: "Bouw sneller.",
    lead: "Stella is je digitale collega voor klantvragen, offertes, papierwerk en marktonderzoek. Gemaakt voor ondernemers die meer gedaan willen krijgen, met minder moeite.",
    cta: "Probeer het gratis",
  },
};
