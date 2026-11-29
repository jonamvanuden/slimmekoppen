"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import Logo from "./Logo";
import { ArrowRight, Close, Menu } from "./icons";
import { useT } from "./SkinProvider";

export default function Header() {
  const pathname = usePathname() ?? "/";
  const t = useT();
  const [open, setOpen] = useState(false);
  const nav = [
    { href: "/#demo", label: t.nav_try },
    { href: "/#mogelijkheden", label: t.nav_what },
    { href: "/#besparing", label: t.nav_savings },
    { href: "/#prijzen", label: t.nav_prices },
  ];

  useEffect(() => setOpen(false), [pathname]);

  return (
    <header className="site-header">
      <div className="container header-inner">
        <Logo />

        <nav className={`main-nav ${open ? "is-open" : ""}`} aria-label="Menu">
          {nav.map((item) => (
            <Link key={item.href} href={item.href} className="nav-link" onClick={() => setOpen(false)}>
              {item.label}
            </Link>
          ))}
          <Link href="/contact" className="btn btn-primary nav-cta-mobile">
            {t.cta_plan} <ArrowRight />
          </Link>
        </nav>

        <div className="header-actions">
          <Link href="/contact" className={`btn btn-primary header-cta ${pathname.startsWith("/contact") ? "is-current" : ""}`}>
            {t.cta_plan} <ArrowRight />
          </Link>
          <button
            className="icon-btn menu-toggle"
            aria-label={open ? t.menu_close : t.menu_open}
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
