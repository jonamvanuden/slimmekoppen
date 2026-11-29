import type { Metadata, Viewport } from "next";
import { Archivo, IBM_Plex_Mono, Manrope, Nunito, Plus_Jakarta_Sans, Poppins } from "next/font/google";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { SkinProvider } from "@/components/SkinProvider";
import { getSkin } from "@/lib/server-skin";
import { LANG_OF } from "@/lib/skin";
import "./globals.css";

const font = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-sans",
});
const henkFont = Nunito({ subsets: ["latin"], weight: ["400", "600", "700", "800", "900"], variable: "--font-henk" });
const noorFont = Archivo({ subsets: ["latin"], weight: ["400", "500", "700", "800", "900"], variable: "--font-noor" });
const sanneFont = Poppins({ subsets: ["latin"], weight: ["600", "700", "800"], style: ["normal", "italic"], variable: "--font-sanne" });
const felixFont = Manrope({ subsets: ["latin", "latin-ext"], weight: ["500", "600", "700", "800"], variable: "--font-felix" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-mono" });

const SITE = process.env.NEXT_PUBLIC_SITE_URL || "https://slimmekoppenzonderkoppijn.nl";

const ICONS: Metadata["icons"] = {
  icon: [
    { url: "/favicon.svg", type: "image/svg+xml" },
    { url: "/favicon.ico", sizes: "48x48" },
  ],
  apple: "/apple-touch-icon.png",
};

export async function generateMetadata(): Promise<Metadata> {
  const skin = await getSkin();
  if (LANG_OF[skin] === "de") {
    return {
      metadataBase: new URL(SITE),
      title: { default: "Felix – Ihr digitaler Mitarbeiter · SlimmeKoppen", template: "%s · SlimmeKoppen" },
      description:
        "Keine komplizierten KI-Geschichten. Felix beantwortet Kundenanfragen und Bewertungen, erstellt Angebote und verarbeitet Dokumente. Kostenlos mit Ihrem eigenen Unternehmen testen.",
      openGraph: {
        title: "Felix – Ihr digitaler Mitarbeiter",
        description: "Testen Sie live, wie ein digitaler Mitarbeiter für Ihr Unternehmen arbeitet.",
        locale: "de_DE",
        type: "website",
        images: ["/felix/felix.webp"],
      },
      icons: ICONS,
    };
  }
  return {
    metadataBase: new URL(SITE),
    title: { default: "SlimmeKoppen — Digitale medewerkers die écht werk doen", template: "%s · SlimmeKoppen" },
    description:
      "Geen ingewikkelde AI-verhalen. Slimme digitale medewerkers die klantvragen beantwoorden, offertes maken en documenten verwerken. Probeer het gratis met je eigen bedrijf.",
    openGraph: {
      title: "SlimmeKoppen — Zonder Hoofdpijn",
      description: "Probeer live hoe een digitale medewerker werk doet voor jouw bedrijf.",
      locale: "nl_NL",
      type: "website",
    },
    icons: ICONS,
  };
}

export async function generateViewport(): Promise<Viewport> {
  // the original orange look keeps its orange browser bar; the other skins keep theirs
  const skin = await getSkin();
  return { themeColor: skin === "default" ? "#ff5a1f" : skin === "stella" ? "#a85a85" : "#0b1a3a" };
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const skin = await getSkin();
  return (
    <html lang={LANG_OF[skin]} data-skin={skin}>
      <body className={`${font.variable} ${henkFont.variable} ${noorFont.variable} ${mono.variable} ${sanneFont.variable} ${felixFont.variable}`}>
        <SkinProvider skin={skin}>
          <Header />
          <main>{children}</main>
          <Footer />
        </SkinProvider>
      </body>
    </html>
  );
}
