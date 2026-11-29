import type { Metadata } from "next";
import LeadForm, { INTERESTS } from "@/components/LeadForm";
import { Calendar, Check } from "@/components/icons";

export const metadata: Metadata = {
  title: "Plan een gesprek",
  description: "30 minuten, vrijblijvend: welke taken kan een digitale medewerker voor jouw bedrijf overnemen?",
};

const BOOKING_URL = process.env.NEXT_PUBLIC_BOOKING_URL || "";
const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

export default async function ContactPage({
  searchParams,
}: {
  searchParams: Promise<{ interesse?: string; run?: string }>;
}) {
  const sp = await searchParams;
  const interest = INTERESTS.some((i) => i.value === sp.interesse) ? sp.interesse : "gesprek";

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
        <LeadForm defaultInterest={interest} runId={sp.run} source="contact" />
      </div>
    </div>
  );
}
