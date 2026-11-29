import Link from "next/link";
import DemoStudio from "@/components/DemoStudio";
import HeroFelix from "@/components/HeroFelix";
import HeroHenk from "@/components/HeroHenk";
import HeroNoor from "@/components/HeroNoor";
import HeroSanne from "@/components/HeroSanne";
import HeroScreen from "@/components/HeroScreen";
import HeroStella from "@/components/HeroStella";
import RoiCalculator from "@/components/RoiCalculator";
import { ArrowRight, Chat, Check, FileScan, Play, Quote, Radar, Shield, Star, Target } from "@/components/icons";
import { CONTENT, type IconKey } from "@/lib/content";
import { getSkin, getT } from "@/lib/server-skin";
import { HERO, LANG_OF } from "@/lib/skin";

const ICONS: Record<IconKey, (p: { size?: number }) => React.ReactElement> = {
  star: Star,
  chat: Chat,
  quote: Quote,
  file: FileScan,
  radar: Radar,
  target: Target,
};

export default async function Home() {
  const skin = await getSkin();
  const t = await getT();
  const c = CONTENT[LANG_OF[skin]];
  const hero = HERO[skin];

  return (
    <>
      {skin === "sanne" ? (
        <HeroSanne />
      ) : skin === "felix" ? (
        <HeroFelix />
      ) : skin === "stella" ? (
        <HeroStella />
      ) : (
        <section className="hero">
          <div className="container hero-grid">
            <div className="hero-copy">
              <span className="eyebrow">{hero.eyebrow}</span>
              <h1>
                {hero.before} <span className="accent-text">{hero.highlight}</span>
                {hero.after && <span className="hero-after"> {hero.after}</span>}
              </h1>
              <p className="lead">{hero.lead}</p>
              <div className="hero-ctas">
                <Link href="#demo" className="btn btn-primary btn-lg">
                  {hero.cta} <ArrowRight />
                </Link>
                <Link href="/contact" className="btn btn-outline btn-lg">
                  <Play /> {t.cta_plan}
                </Link>
              </div>
              {skin === "default" && (
                <p className="hero-foot muted small">*Voorbeeld: 150 klantvragen per maand à 20 minuten, 80% overgenomen.</p>
              )}
              {skin === "noor" && (
                <p className="hero-foot muted small">Voorbeeldtijden van de demo; handmatige tijd is een schatting.</p>
              )}
            </div>

            {skin === "henk" ? <HeroHenk /> : skin === "noor" ? <HeroNoor /> : <HeroScreen />}

            <ul className="topics">
              {c.topics.map(({ label, icon }) => {
                const Icon = ICONS[icon];
                return (
                  <li key={label}>
                    <span className="topic-icon">
                      <Icon />
                    </span>
                    {label}
                  </li>
                );
              })}
            </ul>
          </div>
        </section>
      )}

      <section className="container promise">
        {c.promise.map((p) => (
          <div key={p}>
            <span className="check-badge">
              <Check />
            </span>
            {p}
          </div>
        ))}
      </section>

      <section id="demo" className="container section">
        <div className="section-head stacked">
          <span className="eyebrow">{c.demo.eyebrow}</span>
          <h2>
            {c.demo.title} <span className="accent-text">{c.demo.accent}</span>
          </h2>
          <p className="section-lead">{c.demo.lead}</p>
        </div>
        <DemoStudio />
      </section>

      <section id="mogelijkheden" className="section-soft">
        <div className="container section">
          <div className="section-head stacked">
            <span className="eyebrow">{c.what.eyebrow}</span>
            <h2>{c.what.title}</h2>
            <p className="section-lead">{c.what.lead}</p>
          </div>
          <div className="caps">
            {c.capabilities.map(({ icon, title, text, example }) => {
              const Icon = ICONS[icon];
              return (
                <article key={title} className="card cap">
                  <span className="topic-icon">
                    <Icon />
                  </span>
                  <h3>{title}</h3>
                  <p>{text}</p>
                  <span className="cap-example">{example}</span>
                </article>
              );
            })}
          </div>

          <ol className="how">
            {c.how.map((h, i) => (
              <li key={h.title}>
                <b>{i + 1}</b>
                <div>
                  <h4>{h.title}</h4>
                  <p>{h.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="besparing" className="container section">
        <div className="section-head stacked">
          <span className="eyebrow">{c.savings.eyebrow}</span>
          <h2>{c.savings.title}</h2>
          <p className="section-lead">{c.savings.lead}</p>
        </div>
        <RoiCalculator />
      </section>

      <section id="prijzen" className="section-soft">
        <div className="container section">
          <div className="section-head stacked">
            <span className="eyebrow">{c.prices.eyebrow}</span>
            <h2>{c.prices.title}</h2>
          </div>
          <div className="plans">
            {c.plans.map((p) => (
              <article key={p.name} className={`card plan ${p.featured ? "featured" : ""}`}>
                {p.featured && <span className="plan-badge">{c.prices.popular}</span>}
                <h3>{p.name}</h3>
                <div className="plan-price">
                  <strong>{p.price}</strong>
                  {p.unit && <span>{p.unit}</span>}
                </div>
                <p>{p.text}</p>
                <ul>
                  {p.points.map((pt) => (
                    <li key={pt}>
                      <Check size={16} /> {pt}
                    </li>
                  ))}
                </ul>
                <Link href={p.cta.href} className={`btn ${p.featured ? "btn-primary" : "btn-outline"}`}>
                  {p.cta.label} <ArrowRight />
                </Link>
              </article>
            ))}
          </div>
          <p className="muted small plans-note">{c.prices.note}</p>
        </div>
      </section>

      <section className="container section faq-wrap">
        <div className="section-head stacked">
          <span className="eyebrow">{c.faqHead.eyebrow}</span>
          <h2>{c.faqHead.title}</h2>
        </div>
        <div className="faq">
          {c.faq.map((f) => (
            <details key={f.q} className="card">
              <summary>{f.q}</summary>
              <p>{f.a}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="container">
        <div className="final-cta">
          <div>
            <h2>{c.final.title}</h2>
            <p>
              <Shield size={18} /> {c.final.text}
            </p>
          </div>
          <div className="final-ctas">
            <Link href="/contact" className="btn btn-light btn-lg">
              {c.final.primary} <ArrowRight />
            </Link>
            <Link href="#demo" className="btn btn-ghost btn-lg">
              {c.final.secondary}
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
