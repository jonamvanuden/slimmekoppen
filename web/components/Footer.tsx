import Link from "next/link";
import { getLang, getT } from "@/lib/server-skin";
import Logo from "./Logo";

export default async function Footer() {
  const t = await getT();
  const de = (await getLang()) === "de";
  return (
    <footer className="site-footer">
      <div className="container footer-inner">
        <Logo />
        <nav className="footer-nav" aria-label="Footer">
          <Link href="/#demo">{t.footer_demo}</Link>
          <Link href="/#prijzen">{t.nav_prices}</Link>
          <Link href="/contact">{t.footer_contact}</Link>
        </nav>
        <nav className="footer-legal" aria-label="Legal">
          <Link href={de ? "/datenschutz" : "/privacy"}>{t.footer_privacy}</Link>
          <Link href={de ? "/impressum" : "/colofon"}>{t.footer_imprint}</Link>
        </nav>
        <p className="footer-copy">
          © {new Date().getFullYear()} SlimmeKoppen · {t.tagline}
        </p>
      </div>
    </footer>
  );
}
