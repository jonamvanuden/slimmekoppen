import type { Metadata } from "next";
import { getLang } from "@/lib/server-skin";

const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getLang()) === "de" ? "Impressum" : "Colofon" };
}

export default async function ColofonPage() {
  if ((await getLang()) === "de") {
    // TODO: Pflichtangaben nach § 5 DDG ausfüllen (Name/Firma, ladungsfähige Anschrift, Kontakt, USt-IdNr., ggf. Register)
    return (
      <div className="container page narrow legal">
        <h1 className="page-title">Impressum</h1>
        <h2>Angaben gemäß § 5 DDG</h2>
        <p>
          SlimmeKoppen
          <br />
          [Name des Inhabers / Firma]
          <br />
          [Straße Hausnummer]
          <br />
          [PLZ Ort], Niederlande
        </p>
        <h2>Kontakt</h2>
        <p>
          E-Mail: <a href={`mailto:${EMAIL}`}>{EMAIL}</a>
        </p>
        <h2>Register und Umsatzsteuer</h2>
        <p>
          Handelsregister (KvK): [Nummer]
          <br />
          USt-IdNr.: [Nummer]
        </p>
        <h2>Verantwortlich für den Inhalt</h2>
        <p>[Name], Anschrift wie oben</p>
      </div>
    );
  }
  return (
    <div className="container page narrow legal">
      <h1 className="page-title">Colofon</h1>
      {/* TODO: vul bedrijfsnaam, adres, KvK- en btw-nummer in */}
      <p>
        SlimmeKoppen
        <br />
        KvK: —
        <br />
        Btw: —
        <br />
        E-mail: <a href={`mailto:${EMAIL}`}>{EMAIL}</a>
      </p>
    </div>
  );
}
