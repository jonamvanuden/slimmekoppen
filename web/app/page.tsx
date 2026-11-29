import Link from "next/link";
import DemoStudio from "@/components/DemoStudio";
import HeroHenk from "@/components/HeroHenk";
import HeroNoor from "@/components/HeroNoor";
import HeroSanne from "@/components/HeroSanne";
import RoiCalculator from "@/components/RoiCalculator";
import { ArrowRight, Chat, Check, FileScan, Play, Quote, Radar, Shield, Star } from "@/components/icons";
import { HERO } from "@/lib/skin";
import { getSkin } from "@/lib/server-skin";

const topics = [
  { label: "Reviews", Icon: Star },
  { label: "Klantvragen", Icon: Chat },
  { label: "Offertes", Icon: Quote },
  { label: "Documenten", Icon: FileScan },
  { label: "Onderzoek", Icon: Radar },
];

const capabilities = [
  {
    Icon: Star,
    title: "Google-reviews beantwoorden",
    text: "Leest je Google-reviews, ziet waar klanten blij en boos over zijn en schrijft per review een persoonlijk antwoord. Negatieve reviews eerst.",
    example: "± 8 min → 20 sec per review",
  },
  {
    Icon: Chat,
    title: "Klantvragen beantwoorden",
    text: "Leest elke mail of formulier, zoekt het antwoord op in jouw informatie en schrijft een reactie in jouw toon. Jij drukt alleen nog op verzenden.",
    example: "± 15 min → 30 sec per vraag",
  },
  {
    Icon: Quote,
    title: "Offertes opstellen",
    text: "Zet een aanvraag om in een complete offerte met jouw producten, prijzen, btw en voorwaarden. Onzekere prijzen worden netjes gemarkeerd.",
    example: "± 45 min → 1 min per offerte",
  },
  {
    Icon: FileScan,
    title: "Documenten verwerken",
    text: "Facturen, orders, contracten of cv’s: alle gegevens eruit, netjes gestructureerd, met actiepunten. Klaar om in je systeem te zetten.",
    example: "± 20 min → 40 sec per document",
  },
  {
    Icon: Radar,
    title: "Bedrijfs- & concurrentieonderzoek",
    text: "Zoekt uit wat concurrenten aanbieden en vragen, en zet kansen op een rij. Elke week een vers overzicht in je inbox.",
    example: "± 4 uur → 2 min per rapport",
  },
];

const plans = [
  {
    name: "Gratis demo",
    price: "€ 0",
    unit: "",
    text: "Zie direct wat een digitale medewerker met jouw eigen bedrijf doet.",
    points: ["Met je eigen website en documenten", "Resultaat direct te gebruiken", "Geen account, geen verplichtingen"],
    cta: { href: "#demo", label: "Probeer het nu" },
  },
  {
    name: "Digitale medewerker",
    price: "vanaf € 500",
    unit: "per maand",
    featured: true,
    text: "Een vaste collega die elke dag dezelfde taken foutloos oppakt.",
    points: [
      "Gekoppeld aan mail, agenda of administratie",
      "Jij keurt goed voordat iets de deur uitgaat",
      "Onderhoud, updates en monitoring inbegrepen",
      "Maandelijks opzegbaar",
    ],
    cta: { href: "/contact?interesse=medewerker", label: "Huur een digitale medewerker" },
  },
  {
    name: "Advies & maatwerk",
    price: "€ 50 – 100",
    unit: "per uur",
    text: "Samen uitzoeken welke taken het meeste opleveren, of iets specifieks laten bouwen.",
    points: ["Praktisch, geen rapporten voor de la", "Afgestemd op jouw software", "Kleine stappen, snel resultaat"],
    cta: { href: "/contact?interesse=maatwerk", label: "Plan een gesprek" },
  },
  {
    name: "Bedrijfsautomatisering",
    price: "Op projectbasis",
    unit: "vaste prijs vooraf",
    text: "Complete processen automatiseren, van aanvraag tot factuur.",
    points: ["Vaste prijs, vooraf afgesproken", "Koppelingen met je bestaande systemen", "Inclusief overdracht en uitleg"],
    cta: { href: "/contact?interesse=automatisering", label: "Vraag een voorstel aan" },
  },
];

const faq = [
  {
    q: "Wat gebeurt er met mijn gegevens?",
    a: "In de demo worden geüploade bestanden direct na het lezen verwijderd en demo-resultaten na 14 dagen. Gebruik bij voorkeur geanonimiseerde voorbeelden. Voor klanten draaien we op Europese servers met een verwerkersovereenkomst volgens de AVG.",
  },
  {
    q: "Wat als de digitale medewerker een fout maakt?",
    a: "Daarom werkt hij met een kwaliteitscontrole én jouw goedkeuring. Hij verzint geen prijzen of toezeggingen: wat hij niet zeker weet, markeert hij of vraagt hij na. Jij beslist wat er verstuurd wordt.",
  },
  {
    q: "Moet ik iets technisch kunnen?",
    a: "Nee. Wij regelen de koppelingen met je mailbox, website of administratie. Jij merkt alleen dat er werk klaarligt.",
  },
  {
    q: "Hoe snel draait het bij mij?",
    a: "Een eerste digitale medewerker voor één taak draait meestal binnen twee weken. We beginnen klein, met de taak die je de meeste tijd kost.",
  },
];

export default async function Home() {
  const skin = await getSkin();
  const hero = HERO[skin];
  return (
    <>
      {skin === "sanne" ? (
        <HeroSanne />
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
                <Play /> Plan een gesprek
              </Link>
            </div>
            {skin === "noor" && (
              <p className="hero-foot muted small">Voorbeeldtijden van de demo; handmatige tijd is een schatting.</p>
            )}
          </div>

          {skin === "henk" ? <HeroHenk /> : <HeroNoor />}

          <ul className="topics">
            {topics.map(({ label, Icon }) => (
              <li key={label}>
                <span className="topic-icon">
                  <Icon />
                </span>
                {label}
              </li>
            ))}
          </ul>
        </div>
      </section>
      )}

      <section className="container promise">
        {["Geen ingewikkelde AI-verhalen", "Geen eindeloze consultancytrajecten", "Gewoon werk dat af is"].map((p) => (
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
          <span className="eyebrow">Live demo</span>
          <h2>
            Probeer het zelf — <span className="accent-text">met jouw eigen bedrijf</span>
          </h2>
          <p className="section-lead">
            Geef je website op, kies een taak en kijk mee terwijl de digitale medewerker je bedrijf leert kennen en het
            werk doet. Je krijgt een resultaat dat je direct kunt gebruiken.
          </p>
        </div>
        <DemoStudio />
      </section>

      <section id="mogelijkheden" className="section-soft">
        <div className="container section">
          <div className="section-head stacked">
            <span className="eyebrow">Wat het doet</span>
            <h2>Werk dat blijft liggen, ligt morgen klaar</h2>
            <p className="section-lead">
              Een digitale medewerker leest, zoekt op, schrijft en controleert — net als een collega. Alleen sneller,
              en nooit ziek.
            </p>
          </div>
          <div className="caps">
            {capabilities.map(({ Icon, title, text, example }) => (
              <article key={title} className="card cap">
                <span className="topic-icon">
                  <Icon />
                </span>
                <h3>{title}</h3>
                <p>{text}</p>
                <span className="cap-example">{example}</span>
              </article>
            ))}
          </div>

          <ol className="how">
            <li>
              <b>1</b>
              <div>
                <h4>Kennismaken</h4>
                <p>We kijken samen welke taak je de meeste tijd kost. 30 minuten, gratis.</p>
              </div>
            </li>
            <li>
              <b>2</b>
              <div>
                <h4>Inwerken</h4>
                <p>De digitale medewerker leert jouw bedrijf, producten en toon kennen.</p>
              </div>
            </li>
            <li>
              <b>3</b>
              <div>
                <h4>Aan het werk</h4>
                <p>Hij doet het werk, jij keurt goed. Na een maand zie je precies wat het oplevert.</p>
              </div>
            </li>
          </ol>
        </div>
      </section>

      <section id="besparing" className="container section">
        <div className="section-head stacked">
          <span className="eyebrow">Besparing</span>
          <h2>Reken het zelf uit</h2>
          <p className="section-lead">Schuif met je eigen cijfers. Geen kleine lettertjes: dit is de rekensom die wij ook maken.</p>
        </div>
        <RoiCalculator />
      </section>

      <section id="prijzen" className="section-soft">
        <div className="container section">
          <div className="section-head stacked">
            <span className="eyebrow">Prijzen</span>
            <h2>Helder geprijsd, begin klein</h2>
          </div>
          <div className="plans">
            {plans.map((p) => (
              <article key={p.name} className={`card plan ${p.featured ? "featured" : ""}`}>
                {p.featured && <span className="plan-badge">Meest gekozen</span>}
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
          <p className="muted small plans-note">Alle prijzen excl. btw.</p>
        </div>
      </section>

      <section className="container section faq-wrap">
        <div className="section-head stacked">
          <span className="eyebrow">Veelgestelde vragen</span>
          <h2>Even eerlijk</h2>
        </div>
        <div className="faq">
          {faq.map((f) => (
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
            <h2>Klaar met werk dat elke dag terugkomt?</h2>
            <p>
              <Shield size={18} /> 30 minuten, vrijblijvend. Je weet daarna precies wat het oplevert en wat het kost.
            </p>
          </div>
          <div className="final-ctas">
            <Link href="/contact" className="btn btn-light btn-lg">
              Plan een gesprek <ArrowRight />
            </Link>
            <Link href="#demo" className="btn btn-ghost btn-lg">
              Eerst de demo
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
