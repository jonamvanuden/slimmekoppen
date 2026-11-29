import Link from "next/link";
import { HeadSpark } from "./icons";

export default function Logo() {
  return (
    <Link href="/" className="logo" aria-label="SlimmeKoppen home">
      <HeadSpark size={42} />
      <span className="logo-text">
        <span className="logo-fire">Slimme</span>
        <span className="logo-rest">Koppen</span>
      </span>
    </Link>
  );
}
