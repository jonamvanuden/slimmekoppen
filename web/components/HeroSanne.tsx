import Link from "next/link";
import { ArrowRight, Check, Play } from "./icons";

const POINTS = [
  "Vindt nieuwe opdrachten en aanbestedingen",
  "Neemt repeterend werk uit handen",
  "Verwerkt documenten en aanvragen",
  "Stelt offertes en antwoorden op",
  "Beantwoordt je Google-reviews",
  "Bespaart tijd en kosten",
];

/** sanne skin: the robot colleague left, her introduction right — like the brand visual. */
export default function HeroSanne() {
  return (
    <section className="sanne-hero">
      <div className="sanne-visual" aria-hidden>
        <picture>
          <source srcSet="/sanne/sanne-robot.webp 743w, /sanne/sanne-robot@2x.webp 990w" sizes="(max-width: 960px) 100vw, 55vw" type="image/webp" />
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/sanne/sanne-robot.webp" alt="" width={743} height={768} fetchPriority="high" />
        </picture>
      </div>
      <div className="container sanne-copy-wrap">
        <div className="sanne-copy">
          <h1 className="sanne-name">
            Sanne
            <svg className="sanne-swoosh" viewBox="0 0 320 24" preserveAspectRatio="none" aria-hidden>
              <path d="M4 18C80 6 200 2 316 8" fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round" />
            </svg>
          </h1>
          <p className="sanne-sub">Jouw digitale collega voor slimmer werken</p>
          <ul className="sanne-points">
            {POINTS.map((p) => (
              <li key={p}>
                <span className="sanne-check">
                  <Check size={16} />
                </span>
                {p}
              </li>
            ))}
          </ul>
          <p className="sanne-lead">
            Geen ingewikkelde AI-verhalen. Geen eindeloze consultancytrajecten. Probeer het zelf, met jouw eigen bedrijf.
          </p>
          <div className="hero-ctas">
            <Link href="#demo" className="btn btn-primary btn-lg">
              Geef Sanne een taak <ArrowRight />
            </Link>
            <Link href="/contact" className="btn btn-outline btn-lg">
              <Play /> Plan een gesprek
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
