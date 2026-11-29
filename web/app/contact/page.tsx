import type { Metadata } from "next";
import LeadForm from "@/components/LeadForm";
import { Calendar, Check } from "@/components/icons";
import { INTERESTS } from "@/lib/interests";

export const metadata: Metadata = {
  title: "Plan een gesprek",
  description: "30 minuten, vrijblijvend: welke taken kan een digitale medewerker voor jouw bedrijf overnemen?",
};

const BOOKING_URL = process.env.NEXT_PUBLIC_BOOKING_URL || "";
const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

type SP = { interesse?: string; run?: string; uren?: string; netto?: string; keer?: string; min?: string; tarief?: string };

const int = (v?: string) => {
  const n = Number.parseInt(v ?? "", 10);
  return Number.isFinite(n) ? n : null;
};

export default async function ContactPage({ searchParams }: { searchParams: Promise<SP> }) {
  const sp = await searchParams;
  const interest = INTERESTS.some((i) => i.value === sp.interesse) ? (sp.interesse as string) : "gesprek";
  const uren = int(sp.uren);
  const netto = int(sp.netto);
  const roi =
    uren !== null
      ? { hours_saved: uren, net_per_month: netto, per_month: int(sp.keer), minutes: int(sp.min), rate: int(sp.tarief), from: "calculator" }
      : undefined;
  const eur = (n: number) => new Intl.NumberFormat("nl-NL", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(n);

  return (
    <div className="container page">
      <div className="contact-grid">
        <div>
          <span className="eyebrow">Contact</span>
          <h1 className="page-title">
            Plan een gesprek <span className="accent-text">zonder hoofdpijn</span>
          </h1>
          <p className="lead">
            In 30 minuten kijken we welke taak je de meeste tijd kost, wat een digitale medewerker daarvan kan
            overnemen en wat dat oplevert. Geen verkooppraatje, geen verplichtingen.
          </p>
          {roi && (
            <div className="card contact-roi">
              <span>Jouw berekening</span>
              <strong>{uren} uur per maand terug</strong>
              {netto !== null && <em>{netto >= 0 ? `± ${eur(netto)} netto per maand` : "We kijken samen hoe het wél loont"}</em>}
            </div>
          )}
          <ul className="contact-points">
            <li>
              <Check /> Direct inzicht in je besparing
            </li>
            <li>
              <Check /> Eerlijk advies — ook als AI niet de oplossing is
            </li>
            <li>
              <Check /> Binnen één werkdag reactie
            </li>
          </ul>
          {BOOKING_URL && (
            <a href={BOOKING_URL} className="btn btn-outline btn-lg" target="_blank" rel="noopener noreferrer">
              <Calendar /> Kies direct een moment in de agenda
            </a>
          )}
          <p className="muted contact-mail">
            Liever mailen? <a href={`mailto:${EMAIL}`}>{EMAIL}</a>
          </p>
        </div>
        <LeadForm defaultInterest={interest} runId={sp.run} roi={roi} source="contact" />
      </div>
    </div>
  );
}
