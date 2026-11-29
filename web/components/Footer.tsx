import Link from "next/link";
import Logo from "./Logo";

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="container footer-inner">
        <Logo />
        <nav className="footer-nav" aria-label="Footer">
          <Link href="/#demo">Demo</Link>
          <Link href="/#prijzen">Prijzen</Link>
          <Link href="/contact">Contact</Link>
        </nav>
        <nav className="footer-legal" aria-label="Juridisch">
          <Link href="/privacy">Privacy</Link>
          <Link href="/colofon">Colofon</Link>
        </nav>
        <p className="footer-copy">© {new Date().getFullYear()} SlimmeKoppen · Zonder Hoofdpijn</p>
      </div>
    </footer>
  );
}
