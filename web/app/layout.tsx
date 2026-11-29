import type { Metadata } from "next";
import { Archivo, IBM_Plex_Mono, Nunito, Plus_Jakarta_Sans, Poppins } from "next/font/google";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { SkinProvider } from "@/components/SkinProvider";
import { getSkin } from "@/lib/server-skin";
import "./globals.css";

const font = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-sans",
});
const henkFont = Nunito({ subsets: ["latin"], weight: ["400", "600", "700", "800", "900"], variable: "--font-henk" });
const noorFont = Archivo({ subsets: ["latin"], weight: ["400", "500", "700", "800", "900"], variable: "--font-noor" });
const sanneFont = Poppins({ subsets: ["latin"], weight: ["600", "700", "800"], style: ["normal", "italic"], variable: "--font-sanne" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-mono" });

const SITE = process.env.NEXT_PUBLIC_SITE_URL || "https://slimmekoppenzonderkoppijn.nl";

export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title: {
    default: "SlimmeKoppen — Digitale medewerkers die écht werk doen",
    template: "%s · SlimmeKoppen",
  },
  description:
    "Geen ingewikkelde AI-verhalen. Slimme digitale medewerkers die klantvragen beantwoorden, offertes maken en documenten verwerken. Probeer het gratis met je eigen bedrijf.",
  openGraph: {
    title: "SlimmeKoppen — Zonder Hoofdpijn",
    description: "Probeer live hoe een digitale medewerker werk doet voor jouw bedrijf.",
    locale: "nl_NL",
    type: "website",
  },
  icons: {
    icon: [
      { url: "/favicon.svg", type: "image/svg+xml" },
      { url: "/favicon.ico", sizes: "48x48" },
    ],
    apple: "/apple-touch-icon.png",
  },
};

export const viewport = { themeColor: "#0b1a3a" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const skin = await getSkin();
  return (
    <html lang="nl" data-skin={skin}>
      <body className={`${font.variable} ${henkFont.variable} ${noorFont.variable} ${mono.variable} ${sanneFont.variable}`}>
        <SkinProvider skin={skin}>
          <Header />
          <main>{children}</main>
          <Footer />
        </SkinProvider>
      </body>
    </html>
  );
}
