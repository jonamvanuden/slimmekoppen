import Link from "next/link";
import { ArrowRight, Check, Play } from "./icons";

const POINTS = [
  "Findet neue Aufträge und Ausschreibungen",
  "Beantwortet Kundenanfragen und Google-Bewertungen",
  "Erstellt Angebote in Minuten statt Stunden",
  "Verarbeitet Rechnungen und Dokumente",
  "Spart Zeit und Kosten – ab 500 € im Monat",
];

/** felix skin: German introduction left, Felix right — black, red and gold like his visual. */
export default function HeroFelix() {
  return (
    <section className="felix-hero">
      <div className="container felix-grid">
        <div className="felix-copy">
          <span className="felix-eyebrow">
            <i />
            <i />
            <i />
            Ohne Kopfschmerzen
          </span>
          <h1>
            Felix<span className="felix-dot">.</span>
            <small>Ihr digitaler Mitarbeiter</small>
          </h1>
          <p className="felix-lead">
            Keine komplizierten KI-Geschichten. Keine endlosen Beratungsprojekte. Einfach ein digitaler Kollege, der
            echte Arbeit erledigt. Testen Sie es selbst – mit Ihrem eigenen Unternehmen.
          </p>
          <ul className="felix-points">
            {POINTS.map((p) => (
              <li key={p}>
                <Check size={16} />
                {p}
              </li>
            ))}
          </ul>
          <div className="hero-ctas">
            <Link href="#demo" className="btn btn-primary btn-lg">
              Felix eine Aufgabe geben <ArrowRight />
            </Link>
            <Link href="/contact" className="btn btn-outline btn-lg">
              <Play /> Gespräch vereinbaren
            </Link>
          </div>
        </div>
        <div className="felix-visual">
          <picture>
            <source srcSet="/felix/felix.webp 900w, /felix/felix@2x.webp 1254w" sizes="(max-width: 960px) 100vw, 48vw" type="image/webp" />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/felix/felix.webp" alt="Felix, Ihr digitaler Mitarbeiter" width={900} height={900} fetchPriority="high" />
          </picture>
          <div className="felix-badge">
            <strong>24/7</strong>
            <span>
              im Einsatz,
              <br />
              nie krank
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
