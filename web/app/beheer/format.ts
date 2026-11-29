export const TASK: Record<string, string> = {
  opportunities: "Opdrachten vinden",
  reviews: "Google-reviews",
  inquiry: "Klantvraag",
  quote: "Offerte",
  document: "Document",
  research: "Onderzoek",
  profile: "Stap 1 · bedrijfsanalyse",
  hidden_revenue: "Verborgen omzet",
  quote_factory: "Offertefabriek",
  competitors: "Concurrentie-inlichtingen",
  own_agent: "Eigen digitale medewerker",
  partners: "Zakenpartners",
  procurement: "Digitale inkoper",
  campaign: "Marketingcampagne",
  next_market: "Volgende markt",
  no_admin: "Zonder administratie",
};

export const LEAD_STATUS: Record<string, string> = {
  new: "Nieuw",
  contacted: "Contact gehad",
  meeting: "Afspraak",
  won: "Klant geworden",
  lost: "Afgevallen",
};

export const INTEREST: Record<string, string> = {
  gesprek: "Gesprek",
  medewerker: "Digitale medewerker",
  maatwerk: "Advies / maatwerk",
  automatisering: "Automatisering",
};

export function when(iso: string | null | undefined, withTime = true): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("nl-NL", {
    timeZone: "Europe/Amsterdam",
    day: "2-digit",
    month: "short",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

export const pct = (n: number | null | undefined) => (n == null ? "—" : `${String(n).replace(".", ",")}%`);

export type Run = {
  id: string;
  created_at: string;
  status: string;
  task: string;
  website: string;
  company_name: string | null;
  duration_ms: number | null;
  error: string | null;
  skin: string;
  lead_id?: number | null;
  doc_name?: string | null;
  scrubbed?: boolean;
};

export type Lead = {
  id: number;
  created_at: string;
  name: string;
  email: string;
  phone: string | null;
  company: string | null;
  website: string | null;
  interest: string | null;
  message: string | null;
  run_id: string | null;
  roi: Record<string, unknown> | null;
  source: string | null;
  status: string;
  preferred: string | null;
  notified: boolean | null;
  note: string | null;
};
