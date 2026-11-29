import Link from "next/link";
import { ArrowRight, Chat, FileScan, Play, Quote, Radar, Target } from "./icons";

const FEATURES = [
  { icon: Chat, title: "Klantvragen", text: "Snel en persoonlijk antwoord, in jouw toon." },
  { icon: Quote, title: "Offertes", text: "Een nette offerte in minuten in plaats van uren." },
  { icon: FileScan, title: "Papierwerk", text: "Facturen en documenten netjes verwerkt." },
  { icon: Radar, title: "Marktonderzoek", text: "Zie wat concurrenten doen en waar kansen liggen." },
  { icon: Target, title: "Nieuwe opdrachten", text: "Vind aanbestedingen die bij je passen." },
];

/** stella skin: calm editorial hero on cream, Stella's photo right, soft feature row below. */
export default function HeroStella() {
  return (
    <section className="stella-hero">
      <div className="stella-top">
        <div className="stella-photo" aria-hidden="true">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/stella/stella.webp" alt="" width={976} height={630} fetchPriority="high" />
        </div>
        <div className="container stella-copy">
          <span className="stella-eyebrow">Jouw AI-partner voor slimmer werken</span>
          <h1>
            Denk verder.
            <br />
            Bouw sneller.
          </h1>
          <p className="stella-lead">
            Stella is je digitale collega voor klantvragen, offertes, papierwerk en marktonderzoek. Gemaakt voor
            ondernemers die meer gedaan willen krijgen — met minder moeite.
          </p>
          <div className="hero-ctas">
            <Link href="#demo" className="btn btn-primary btn-lg">
              Probeer het gratis <ArrowRight />
            </Link>
            <Link href="/contact" className="stella-play">
              Plan een gesprek
              <span>
                <Play />
              </span>
            </Link>
          </div>
        </div>
      </div>
      <div className="container">
        <ul className="stella-features">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <li key={title}>
              <span className="stella-ficon">
                <Icon />
              </span>
              <strong>{title}</strong>
              <span>{text}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
