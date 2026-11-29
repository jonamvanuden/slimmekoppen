import type { Metadata } from "next";

export const metadata: Metadata = { title: "Colofon" };

const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hallo@slimmekoppenzonderkoppijn.nl";

export default function ColofonPage() {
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
