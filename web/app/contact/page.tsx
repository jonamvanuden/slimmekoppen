import type { Metadata } from "next";
import LeadForm from "@/components/LeadForm";
import { Calendar, Check } from "@/components/icons";
import { eur as fmtEur, fmt } from "@/lib/i18n";
import { INTERESTS } from "@/lib/interests";
import { getLang, getT } from "@/lib/server-skin";

export async function generateMetadata(): Promise<Metadata> {
  const de = (await getLang()) === "de";
  return de
    ? { title: "Gespräch vereinbaren", description: "30 Minuten, unverbindlich: Welche Aufgaben kann ein digitaler Mitarbeiter für Ihr Unternehmen übernehmen?" }
    : { title: "Plan een gesprek", description: "30 minuten, vrijblijvend: welke taken kan een digitale medewerker voor jouw bedrijf overnemen?" };
}

const BOOKING_URL = process.env.NEXT_PUBLIC_BOOKING_URL || "";
const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

type SP = { interesse?: string; run?: string; uren?: string; netto?: string; keer?: string; min?: string; tarief?: string };

const int = (v?: string) => {
  const n = Number.parseInt(v ?? "", 10);
  return Number.isFinite(n) ? n : null;
};

export default async function ContactPage({ searchParams }: { searchParams: Promise<SP> }) {
  const sp = await searchParams;
  const t = await getT();
  const lang = await getLang();
  const interest = INTERESTS.some((i) => i.value === sp.interesse) ? (sp.interesse as string) : "gesprek";
  const uren = int(sp.uren);
  const netto = int(sp.netto);
  const roi =
    uren !== null
      ? { hours_saved: uren, net_per_month: netto, per_month: int(sp.keer), minutes: int(sp.min), rate: int(sp.tarief), from: "calculator" }
      : undefined;
  const eur = (n: number) => fmtEur(n, lang);

  return (
    <div className="container page">
      <div className="contact-grid">
        <div>
          <span className="eyebrow">{t.ct_eyebrow}</span>
          <h1 className="page-title">
            {t.ct_title} <span className="accent-text">{t.ct_title_accent}</span>
          </h1>
          <p className="lead">{t.ct_lead}</p>
          {roi && (
            <div className="card contact-roi">
              <span>{t.ct_roi}</span>
              <strong>{fmt(t.ct_roi_hours, { n: uren ?? 0 })}</strong>
              {netto !== null && <em>{netto >= 0 ? fmt(t.ct_roi_net, { n: eur(netto) }) : t.ct_roi_neg}</em>}
            </div>
          )}
          <ul className="contact-points">
            <li>
              <Check /> {t.ct_p1}
            </li>
            <li>
              <Check /> {t.ct_p2}
            </li>
            <li>
              <Check /> {t.ct_p3}
            </li>
          </ul>
          {BOOKING_URL && (
            <a href={BOOKING_URL} className="btn btn-outline btn-lg" target="_blank" rel="noopener noreferrer">
              <Calendar /> {t.ct_booking}
            </a>
          )}
          <p className="muted contact-mail">
            {t.ct_mail} <a href={`mailto:${EMAIL}`}>{EMAIL}</a>
          </p>
        </div>
        <LeadForm defaultInterest={interest} runId={sp.run} roi={roi} source="contact" />
      </div>
    </div>
  );
}
