import type { TaskKey } from "@/lib/agent";

export type Persona = {
  name: string;
  role: string;
  bg: string;
  skin: string;
  hair: string;
  shirt: string;
  style: "short" | "scarf" | "curly" | "bun";
  glasses?: boolean;
  beard?: boolean;
};

/** The henk-skin team: one digital colleague per task. Original illustrations. */
/** henk skin: which colleague does which demo. */
const PERSONA_FOR: Record<string, string> = {
  profile: "inquiry", own_agent: "inquiry", quote_factory: "quote", competitors: "research", campaign: "research",
  hidden_revenue: "opportunities", partners: "opportunities", next_market: "opportunities",
  procurement: "document", no_admin: "document",
};

export const personaFor = (task: TaskKey): Persona => PERSONAS[PERSONA_FOR[task] ?? task] ?? PERSONAS.inquiry;

export const PERSONAS: Record<string, Persona> = {
  opportunities: { name: "Mila", role: "Nieuwe klanten", bg: "#dcf3ff", skin: "#e8b48f", hair: "#1d1d22", shirt: "#e11d48", style: "bun" },
  reviews: { name: "Noah", role: "Reviews & reputatie", bg: "#fff1c2", skin: "#d9a273", hair: "#3b2a20", shirt: "#0ea5e9", style: "short" },
  inquiry: { name: "Henk", role: "Klantenservice", bg: "#ffe2cc", skin: "#f2c6a0", hair: "#8d8d94", shirt: "#ff6a1f", style: "short", glasses: true, beard: true },
  quote: { name: "Fatima", role: "Offertes", bg: "#dbe7ff", skin: "#b9825a", hair: "#2f4b9c", shirt: "#ffffff", style: "scarf" },
  document: { name: "Daan", role: "Administratie", bg: "#d9f5e1", skin: "#7a4b2e", hair: "#1d1d22", shirt: "#16a34a", style: "curly" },
  research: { name: "Lotte", role: "Onderzoek", bg: "#efe4ff", skin: "#f6d3b8", hair: "#c2652b", shirt: "#7c3aed", style: "bun", glasses: true },
};

export default function Avatar({ p, size = 48, className }: { p: Persona; size?: number; className?: string }) {
  const id = `av-${p.name}`;
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" className={className} role="img" aria-label={p.name}>
      <defs>
        <clipPath id={id}>
          <circle cx="32" cy="32" r="32" />
        </clipPath>
      </defs>
      <g clipPath={`url(#${id})`}>
        <rect width="64" height="64" fill={p.bg} />
        {/* back hair / scarf */}
        {p.style === "scarf" && <path d="M14 34c0-13 8-22 18-22s18 9 18 22v14H14z" fill={p.hair} />}
        {p.style === "bun" && <circle cx="32" cy="11" r="6.5" fill={p.hair} />}
        {/* shoulders */}
        <path d="M8 66c1-11 10-17 24-17s23 6 24 17z" fill={p.shirt} stroke="rgba(0,0,0,.08)" />
        {p.style === "scarf" && <path d="M19 49c4 5 8 7 13 7s9-2 13-7l-3-6H22z" fill={p.hair} />}
        {/* neck + head */}
        <rect x="27" y="38" width="10" height="11" rx="4" fill={p.skin} />
        <ellipse cx="32" cy="30" rx="12" ry="13.5" fill={p.skin} />
        {/* front hair */}
        {p.style === "short" && <path d="M20 27c0-9 6-13.5 12-13.5S44 18 44 27c-3-4-7-6-12-6s-9 2-12 6z" fill={p.hair} />}
        {p.style === "curly" && (
          <g fill={p.hair}>
            {[20, 25, 30, 35, 40, 44].map((x, i) => (
              <circle key={x} cx={x} cy={i % 2 ? 18 : 20} r="5.2" />
            ))}
            <circle cx="21" cy="25" r="3.4" />
            <circle cx="43" cy="25" r="3.4" />
          </g>
        )}
        {p.style === "bun" && <path d="M20 29c0-10 6-15 12-15s12 5 12 15c-2-5-6-8-12-8s-10 3-12 8z" fill={p.hair} />}
        {p.style === "scarf" && <path d="M19 30c0-9 5-15 13-15s13 6 13 15c-2-6-7-9-13-9s-11 3-13 9z" fill={p.hair} />}
        {/* face */}
        <circle cx="27.5" cy="31" r="1.5" fill="#1d1d22" />
        <circle cx="36.5" cy="31" r="1.5" fill="#1d1d22" />
        <path d="M28 37.5c2.4 2 5.6 2 8 0" stroke="#1d1d22" strokeWidth="1.6" fill="none" strokeLinecap="round" />
        {p.beard && <path d="M21.5 33c1 7 5 10.5 10.5 10.5S41.5 40 42.5 33c-2 3-5 4.5-10.5 4.5S23.5 36 21.5 33z" fill={p.hair} opacity=".9" />}
        {p.beard && <path d="M28 38c2.4 1.6 5.6 1.6 8 0" stroke="#1d1d22" strokeWidth="1.6" fill="none" strokeLinecap="round" />}
        {p.glasses && (
          <g stroke="#1d1d22" strokeWidth="1.4" fill="none">
            <circle cx="27.5" cy="31" r="4" />
            <circle cx="36.5" cy="31" r="4" />
            <path d="M31.5 31h1" />
          </g>
        )}
      </g>
    </svg>
  );
}
