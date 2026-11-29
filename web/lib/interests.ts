import type { Lang } from "./i18n";

export const INTERESTS_DE = [
  { value: "gesprek", label: "Ein unverbindliches Gespräch (30 Min.)" },
  { value: "medewerker", label: "Einen digitalen Mitarbeiter einsetzen" },
  { value: "maatwerk", label: "Beratung oder individuelle Entwicklung (pro Stunde)" },
  { value: "automatisering", label: "Ein Automatisierungsprojekt" },
];

export const MOMENTS_DE = [
  { value: "zo-snel-mogelijk", label: "So bald wie möglich" },
  { value: "ochtend", label: "Vormittags (9–12 Uhr)" },
  { value: "middag", label: "Nachmittags (12–17 Uhr)" },
  { value: "avond", label: "Früher Abend (17–19 Uhr)" },
];

export const interestsFor = (lang: Lang) => (lang === "de" ? INTERESTS_DE : INTERESTS);
export const momentsFor = (lang: Lang) => (lang === "de" ? MOMENTS_DE : MOMENTS);

export const INTERESTS = [
  { value: "gesprek", label: "Een vrijblijvend gesprek (30 min)" },
  { value: "medewerker", label: "Een digitale medewerker inzetten" },
  { value: "maatwerk", label: "Advies of maatwerk (per uur)" },
  { value: "automatisering", label: "Een automatiseringsproject" },
];

export const MOMENTS = [
  { value: "zo-snel-mogelijk", label: "Zo snel mogelijk" },
  { value: "ochtend", label: "Ochtend (9–12 uur)" },
  { value: "middag", label: "Middag (12–17 uur)" },
  { value: "avond", label: "Begin van de avond (17–19 uur)" },
];
