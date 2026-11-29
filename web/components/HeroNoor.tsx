/** A work order ("werkbon") that is stamped done — the whole product in one object. */
const ROWS: [string, string][] = [
  ["Klantvraag beantwoorden", "0:41"],
  ["Offerte opstellen", "1:12"],
  ["Factuur verwerken", "0:38"],
  ["Concurrentie-onderzoek", "2:05"],
];

export default function HeroNoor() {
  return (
    <div className="noor-ticket-wrap" aria-hidden>
      <div className="noor-ticket">
        <div className="nt-head">
          <span>WERKBON</span>
          <span>Nr. 001</span>
        </div>
        <div className="nt-meta">
          <span>Opdrachtgever: jouw bedrijf</span>
          <span>Uitvoerder: digitale medewerker</span>
        </div>
        <ol>
          {ROWS.map(([t, d]) => (
            <li key={t}>
              <span>{t}</span>
              <span className="dots" />
              <span>{d}</span>
            </li>
          ))}
        </ol>
        <div className="nt-total">
          <span>Handmatig</span>
          <s>± 6 uur</s>
        </div>
        <div className="nt-total big">
          <span>Digitaal</span>
          <b>4 min 36</b>
        </div>
        <div className="nt-stamp">KLAAR</div>
      </div>
    </div>
  );
}
