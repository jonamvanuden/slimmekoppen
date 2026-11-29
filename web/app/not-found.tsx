import Link from "next/link";

export default function NotFound() {
  return (
    <div className="container page narrow">
      <h1 className="page-title">Deze pagina bestaat niet</h1>
      <p>Geen hoofdpijn: probeer de demo of ga terug naar de homepage.</p>
      <Link href="/" className="btn btn-primary">
        Naar de homepage
      </Link>
    </div>
  );
}
