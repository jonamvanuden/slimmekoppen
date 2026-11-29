import Link from "next/link";
import { getT } from "@/lib/server-skin";

export default async function NotFound() {
  const t = await getT();
  return (
    <div className="container page narrow">
      <h1 className="page-title">{t.nf_title}</h1>
      <p>{t.nf_text}</p>
      <Link href="/" className="btn btn-primary">
        {t.nf_home}
      </Link>
    </div>
  );
}
