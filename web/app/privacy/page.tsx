import type { Metadata } from "next";
import { getLang } from "@/lib/server-skin";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getLang()) === "de" ? "Datenschutz" : "Privacy" };
}

const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

export default async function PrivacyPage() {
  if ((await getLang()) === "de") return <PrivacyDE />;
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

function PrivacyDE() {
  return (
    <div className="container page narrow legal">
      <h1 className="page-title">Datenschutzerklärung</h1>
      <p className="muted">Stand: November 2026</p>

      <h2>Verantwortlicher</h2>
      <p>
        Verantwortlich für die Datenverarbeitung auf dieser Website ist SlimmeKoppen (Kontaktdaten siehe{" "}
        <a href="/impressum">Impressum</a>). Fragen zum Datenschutz: <a href={`mailto:${EMAIL}`}>{EMAIL}</a>.
      </p>

      <h2>Die Demo</h2>
      <p>
        Wenn Sie die Demo nutzen, verarbeiten wir die Website-Adresse, den eingegebenen Text und eine ggf. hochgeladene
        Datei ausschließlich zur Durchführung der Demo (Art. 6 Abs. 1 lit. b DSGVO). Hochgeladene Dateien werden direkt
        nach dem Lesen gelöscht. Die Eingaben werden von einem Sprachmodell unseres KI-Dienstleisters (DeepInfra)
        verarbeitet, der die Daten nicht zum Training von Modellen verwendet. Ihre Eingaben, das Ergebnis und das
        Protokoll speichern wir höchstens 14 Tage; danach bleibt nur eine anonyme Statistik (welche Aufgabe, welche
        Website, ob es geklappt hat). Ihre IP-Adresse speichern wir nicht, sondern nur einen nicht umkehrbaren Hashwert
        zur Missbrauchsvermeidung.
      </p>
      <p>
        <strong>Bitte verwenden Sie in der Demo möglichst anonymisierte Daten</strong> und keine besonderen Kategorien
        personenbezogener Daten (z. B. Gesundheitsdaten).
      </p>

      <h2>Kontaktanfragen</h2>
      <p>
        Wenn Sie das Kontaktformular ausfüllen, speichern wir Ihren Namen, Ihre E-Mail-Adresse und Ihre weiteren
        Angaben, um mit Ihnen Kontakt aufzunehmen (Art. 6 Abs. 1 lit. a DSGVO, Einwilligung). Wir speichern diese Daten
        höchstens 12 Monate nach dem letzten Kontakt, sofern Sie nicht Kunde werden. Sie können Ihre Einwilligung
        jederzeit widerrufen.
      </p>

      <h2>Cookies</h2>
      <p>Diese Website verwendet keine Tracking- oder Werbe-Cookies.</p>

      <h2>Ihre Rechte</h2>
      <p>
        Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung, Datenübertragbarkeit
        und Widerspruch. Wenden Sie sich dazu an <a href={`mailto:${EMAIL}`}>{EMAIL}</a>. Außerdem können Sie sich bei
        einer Datenschutz-Aufsichtsbehörde beschweren.
      </p>
    </div>
  );
}
