import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy" };

const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

export default function PrivacyPage() {
  return (
    <div className="container page narrow legal">
      <h1 className="page-title">Privacyverklaring</h1>
      <p className="muted">Laatst bijgewerkt: november 2026</p>

      <h2>Wie zijn wij</h2>
      <p>
        SlimmeKoppen helpt mkb-bedrijven met digitale medewerkers en automatisering. Vragen over privacy? Mail naar{" "}
        <a href={`mailto:${EMAIL}`}>{EMAIL}</a>.
      </p>

      <h2>De demo</h2>
      <p>
        Als je de demo gebruikt, verwerken we het websiteadres, de tekst die je invoert en een eventueel geüpload
        bestand, uitsluitend om de demo uit te voeren. Geüploade bestanden worden direct na het lezen verwijderd. De
        invoer wordt verwerkt door een taalmodel bij onze AI-leverancier (DeepInfra); die gebruikt de gegevens niet om
        modellen te trainen. Je invoer, het demo-resultaat en het logboek bewaren we maximaal 14 dagen; daarna houden we alleen anonieme statistiek over (welke taak, welke website, of het gelukt is). Je IP-adres slaan we
        niet op; we bewaren alleen een onomkeerbare hash om misbruik te beperken.
      </p>
      <p>
        <strong>Gebruik in de demo bij voorkeur geanonimiseerde gegevens</strong> en geen bijzondere persoonsgegevens
        (zoals gezondheid of BSN).
      </p>

      <h2>Contactaanvragen</h2>
      <p>
        Als je het contactformulier invult, bewaren we je naam, e-mailadres, en wat je verder invult, om contact met je
        op te nemen (grondslag: jouw toestemming). We bewaren dit maximaal 12 maanden na het laatste contact, tenzij
        je klant wordt.
      </p>

      <h2>Cookies</h2>
      <p>Deze website gebruikt geen tracking- of advertentiecookies.</p>

      <h2>Je rechten</h2>
      <p>
        Je kunt altijd vragen om inzage, correctie of verwijdering van je gegevens via{" "}
        <a href={`mailto:${EMAIL}`}>{EMAIL}</a>. Ook kun je een klacht indienen bij de Autoriteit Persoonsgegevens.
      </p>
    </div>
  );
}
