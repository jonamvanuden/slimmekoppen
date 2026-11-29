"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import Logo from "./Logo";
import { ArrowRight, Close, Menu } from "./icons";

const nav = [
  { href: "/#demo", label: "Probeer het zelf" },
  { href: "/#mogelijkheden", label: "Wat het doet" },
  { href: "/#besparing", label: "Besparing" },
  { href: "/#prijzen", label: "Prijzen" },
];

export default function Header() {
  const pathname = usePathname() ?? "/";
  const [open, setOpen] = useState(false);

  useEffect(() => setOpen(false), [pathname]);

  return (
    <header className="site-header">
      <div className="container header-inner">
        <Logo />

        <nav className={`main-nav ${open ? "is-open" : ""}`} aria-label="Hoofdmenu">
          {nav.map((item) => (
            <Link key={item.href} href={item.href} className="nav-link" onClick={() => setOpen(false)}>
              {item.label}
            </Link>
          ))}
          <Link href="/contact" className="btn btn-primary nav-cta-mobile">
            Plan een gesprek <ArrowRight />
          </Link>
        </nav>

        <div className="header-actions">
          <Link
            href="/contact"
            className={`btn btn-primary header-cta ${pathname.startsWith("/contact") ? "is-current" : ""}`}
          >
            Plan een gesprek <ArrowRight />
          </Link>
          <button
            className="icon-btn menu-toggle"
            aria-label={open ? "Menu sluiten" : "Menu openen"}
            aria-expanded={open}
            onClick={() => setOpen((o) => !o)}
          >
            {open ? <Close /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
