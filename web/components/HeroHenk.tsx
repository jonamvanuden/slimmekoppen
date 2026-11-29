import Avatar, { PERSONAS } from "./Avatar";

const SAYS: Record<string, string> = {
  Henk: "Mail van mevrouw De Groot beantwoord ✓",
  Fatima: "Offerte warmtepomp staat klaar",
  Daan: "12 facturen ingeboekt",
  Lotte: "3 concurrenten bekeken",
  Noah: "5 Google-reviews beantwoord",
  Mila: "4 nieuwe aanbestedingen gevonden",
};

/** The team, each with what they just finished. */
export default function HeroHenk() {
  return (
    <div className="henk-team" aria-hidden>
      {(['inquiry', 'quote', 'document', 'research', 'reviews', 'opportunities'] as const).map((k) => PERSONAS[k]).map((p, i) => (
        <div key={p.name} className={`henk-member m${i}`}>
          <Avatar p={p} size={76} />
          <div>
            <strong>{p.name}</strong>
            <span>{p.role}</span>
            <em>{SAYS[p.name]}</em>
          </div>
        </div>
      ))}
      <div className="henk-bubble">
        Goedemorgen! Ik heb vannacht <b>23 klantvragen</b> voorbereid. Wil je ze even nakijken?
      </div>
    </div>
  );
}
