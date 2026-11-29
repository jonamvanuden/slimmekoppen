/** Laptop with a looping, CSS-only "live execution log" — the product in one glance. */
const LINES: [string, string][] = [
  ["step", "▸ Klantvraag ontvangen"],
  ["src", "↗ Gelezen: Home · Diensten · Prijzen"],
  ["fact", "• Toon: informeel, je-vorm"],
  ["fact", "• 3 vragen · urgentie: hoog"],
  ["step", "▸ Antwoord schrijven"],
  ["step", "▸ Kwaliteitscontrole"],
  ["ok", "✓ Score 9/10 — goedgekeurd"],
  ["done", "■ Klaar in 41 sec (handmatig ± 20 min)"],
];

export default function HeroScreen() {
  return (
    <div className="hero-visual" aria-hidden>
      <div className="blob blob-big" />
      <div className="blob blob-small" />
      <div className="laptop">
        <div className="laptop-lid">
          <div className="laptop-screen hero-console">
            <div className="hc-bar">
              <i />
              <i />
              <i />
              <span>Digitale medewerker · live</span>
            </div>
            <ol>
              {LINES.map(([kind, text], i) => (
                <li key={i} className={`hc-${kind}`} style={{ animationDelay: `${0.4 + i * 0.7}s` }}>
                  <span className="hc-t">00:{String(3 + i * 5).padStart(2, "0")}</span>
                  {text}
                </li>
              ))}
            </ol>
          </div>
        </div>
        <div className="laptop-base">
          <div className="laptop-notch" />
        </div>
      </div>
      <div className="hero-chip">
        <strong>40 uur</strong>
        <span>per maand terug*</span>
      </div>
    </div>
  );
}
