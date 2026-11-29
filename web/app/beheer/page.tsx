import type { Metadata } from "next";
import { isAuthed, login, logout } from "./actions";

export const metadata: Metadata = { title: "Beheer", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

type Lead = {
  id: number;
  created_at: string | number;
  name: string;
  email: string;
  phone: string | null;
  company: string | null;
  website: string | null;
  interest: string | null;
  message: string | null;
  run_id: string | null;
  roi: Record<string, unknown> | null;
  source: string | null;
  preferred: string | null;
  notified?: boolean;
};
type Run = {
  id: string;
  created_at: string | number;
  status: string;
  task: string;
  website: string;
  company_name: string | null;
  duration_ms: number | null;
  error: string | null;
  utm: Record<string, string> | null;
};
type Data = {
  leads: Lead[];
  runs: Run[];
  runs_done: number;
  notifications: { email: boolean; webhook: boolean };
} & Record<string, unknown>;

const TASK: Record<string, string> = {
  reviews: "Reviews",
  inquiry: "Klantvraag",
  quote: "Offerte",
  document: "Document",
  research: "Onderzoek",
};

function when(v: string | number) {
  const d = typeof v === "number" ? new Date(v * 1000) : new Date(v);
  return d.toLocaleString("nl-NL", { timeZone: "Europe/Amsterdam", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

async function load(): Promise<Data | string> {
  try {
    const r = await fetch(`${process.env.AGENT_URL || "http://127.0.0.1:8010"}/admin/leads`, {
      headers: { Authorization: `Bearer ${process.env.ADMIN_TOKEN}` },
      cache: "no-store",
    });
    if (!r.ok) return `Agent gaf ${r.status}`;
    return (await r.json()) as Data;
  } catch (e) {
    return `Agent niet bereikbaar: ${(e as Error).message}`;
  }
}

export default async function Beheer({ searchParams }: { searchParams: Promise<{ fout?: string }> }) {
  if (!(await isAuthed())) {
    const sp = await searchParams;
    return (
      <div className="container page narrow">
        <form action={login} className="card admin-login">
          <h1>Beheer</h1>
          <p className="muted">Wachtwoord = ADMIN_TOKEN uit /srv/slimmekoppen/agent/.env</p>
          <input type="password" name="password" autoComplete="current-password" required autoFocus />
          {sp.fout && <p className="form-msg error">Onjuist wachtwoord.</p>}
          <button className="btn btn-primary">Inloggen</button>
        </form>
      </div>
    );
  }

  const data = await load();
  if (typeof data === "string") {
    return (
      <div className="container page">
        <h1 className="page-title">Beheer</h1>
        <p className="form-msg error">{data}</p>
      </div>
    );
  }
  const runs = data.runs ?? [];
  const leads = data.leads ?? [];
  const converted = new Set(leads.map((l) => l.run_id).filter(Boolean));

  return (
    <div className="container page admin">
      <div className="admin-head">
        <h1 className="page-title">Beheer</h1>
        <form action={logout}>
          <button className="btn btn-outline btn-sm">Uitloggen</button>
        </form>
      </div>

      <div className="kpis">
        <div className="card kpi">
          <span className="kpi-label">Aanvragen</span>
          <span className="kpi-value">{leads.length}</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Demo’s gestart</span>
          <span className="kpi-value">{String(data.runs_total ?? data.runs?.length ?? 0)}</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Demo’s geslaagd</span>
          <span className="kpi-value">{data.runs_done}</span>
        </div>
        <div className={`card kpi ${data.notifications.email || data.notifications.webhook ? "" : "kpi-warn"}`}>
          <span className="kpi-label">Meldingen</span>
          <span className="kpi-value small-kpi">
            {[data.notifications.email && "e-mail", data.notifications.webhook && "webhook"].filter(Boolean).join(" + ") || "uit"}
          </span>
        </div>
      </div>

      <section className="card admin-card">
        <h2>Aanvragen</h2>
        {leads.length === 0 ? (
          <p className="muted">Nog geen aanvragen.</p>
        ) : (
          <div className="dt-wrap">
            <table className="dt">
              <thead>
                <tr>
                  <th>Wanneer</th>
                  <th>Wie</th>
                  <th>Contact</th>
                  <th>Interesse</th>
                  <th>Moment</th>
                  <th>Bericht / besparing</th>
                  <th>Bron</th>
                </tr>
              </thead>
              <tbody>
                {leads.map((l) => (
                  <tr key={l.id}>
                    <td>{when(l.created_at)}</td>
                    <td className="dt-name">
                      {l.name}
                      {l.company && <small>{l.company}</small>}
                      {l.website && <small>{l.website}</small>}
                    </td>
                    <td>
                      <a href={`mailto:${l.email}`}>{l.email}</a>
                      {l.phone && (
                        <small>
                          <a href={`tel:${l.phone}`}>{l.phone}</a>
                        </small>
                      )}
                    </td>
                    <td>{l.interest ?? "—"}</td>
                    <td>{l.preferred ?? "—"}</td>
                    <td className="admin-msg">
                      {l.message}
                      {l.roi && Object.keys(l.roi).length > 0 && (
                        <small>
                          {"hours_saved" in l.roi ? `${l.roi.hours_saved} uur/mnd` : ""}
                          {"net_per_month" in l.roi && l.roi.net_per_month != null ? ` · € ${l.roi.net_per_month} netto` : ""}
                        </small>
                      )}
                    </td>
                    <td>
                      {l.source ?? "—"}
                      {l.notified === false && <small className="warn">geen melding</small>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card admin-card">
        <h2>Laatste demo’s</h2>
        {runs.length === 0 ? (
          <p className="muted">Nog geen demo’s.</p>
        ) : (
          <div className="dt-wrap">
            <table className="dt">
              <thead>
                <tr>
                  <th>Wanneer</th>
                  <th>Taak</th>
                  <th>Website</th>
                  <th>Stijl</th>
                  <th>Status</th>
                  <th>Duur</th>
                  <th>Aanvraag?</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td>{when(r.created_at)}</td>
                    <td>{TASK[r.task] ?? r.task}</td>
                    <td className="dt-name">
                      {r.company_name ?? "—"}
                      <small>{r.website}</small>
                    </td>
                    <td>{r.utm?.skin ?? "—"}</td>
                    <td>
                      <span className={`status status-${r.status === "done" ? "won" : r.status === "error" ? "lost" : "new"}`}>
                        {r.status}
                      </span>
                      {r.error && <small className="warn">{r.error}</small>}
                    </td>
                    <td>{r.duration_ms ? `${Math.round(r.duration_ms / 1000)} s` : "—"}</td>
                    <td>{converted.has(r.id) ? "✓" : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
