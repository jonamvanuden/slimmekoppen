import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import "./globals.css";

const font = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-sans",
});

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
  icons: { icon: [{ url: "/favicon.svg", type: "image/svg+xml" }] },
};

export const viewport = { themeColor: "#ff5a1f" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="nl">
      <body className={font.variable}>
        <Header />
        <main>{children}</main>
        <Footer />
      </body>
    </html>
  );
}
