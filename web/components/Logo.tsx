"use client";

import Link from "next/link";
import { HeadSpark } from "./icons";
import { useSkin } from "./SkinProvider";

/** felix: three slanted bars (black, red, gold) like the mark on his sweater. */
function Stripes() {
  return (
    <svg width="46" height="30" viewBox="0 0 46 30" aria-hidden className="logo-stripes">
      <path d="M1 30 11 0h9L10 30z" fill="#111" />
      <path d="M13.5 30 23.5 0h9l-10 30z" fill="#dd1f26" />
      <path d="M26 30 36 0h9L35 30z" fill="#f6b800" />
    </svg>
  );
}

export default function Logo() {
  const skin = useSkin();
  return (
    <Link href="/" className="logo" aria-label="SlimmeKoppen">
      {skin === "felix" ? <Stripes /> : <HeadSpark size={42} />}
      <span className="logo-text">
        <span className="logo-fire">Slimme</span>
        <span className="logo-rest">Koppen</span>
      </span>
    </Link>
  );
}
