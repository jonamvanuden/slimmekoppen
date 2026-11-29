"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const TABS = [
  { href: "/beheer", label: "Overzicht", exact: true },
  { href: "/beheer/demos", label: "Demo’s" },
  { href: "/beheer/aanvragen", label: "Aanvragen" },
];

export default function AdminNav() {
  const p = usePathname() ?? "";
  return (
    <nav className="admin-tabs">
      {TABS.map((t) => (
        <Link key={t.href} href={t.href} className={(t.exact ? p === t.href : p.startsWith(t.href)) ? "on" : ""}>
          {t.label}
        </Link>
      ))}
    </nav>
  );
}
