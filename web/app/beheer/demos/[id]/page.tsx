import Link from "next/link";
import { notFound } from "next/navigation";
import Markdown from "@/components/Markdown";
import { agent } from "../../auth";
import { LEAD_STATUS, TASK, when, type Lead, type Run } from "../../format";

type Ev = { seq: number; t: number; kind: string; message: string; data?: Record<string, unknown> };
type Detail = {
  run: Run & {
    input_preview: string | null;
    result: { title: string; markdown: string } | null;
    roi: { manual_minutes?: number; per_month?: number; agent_seconds?: number; explanation?: string } | null;
    finished_at: string | null;
  };
  events: Ev[];
  lead: Lead | null;
};

const mmss = (ms: number) => `${String(Math.floor(ms / 60000)).padStart(2, "0")}:${String(Math.floor(ms / 1000) % 60).padStart(2, "0")}`;

export default async function DemoDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let d: Detail;
  try {
    d = await agent<Detail>(`/admin/runs/${encodeURIComponent(id)}`);
  } catch {
    notFound();
  }
  const r = d.run;

  return (
    <>
      <Link href="/beheer/demos" className="link-btn">
        ← Alle demo’s
      </Link>
      <div className="admin-title">
        <h1>{r.company_name ?? r.website}</h1>
        <span className={`status status-${r.status === "done" ? "won" : r.status === "error" ? "lost" : "new"}`}>{r.status}</span>
      </div>

      <div className="kpis">
        <div className="card kpi">
          <span className="kpi-label">Taak</span>
          <span className="kpi-value small-kpi">{TASK[r.task] ?? r.task}</span>
          <span className="kpi-hint">stijl: {r.skin}</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Gestart</span>
          <span className="kpi-value small-kpi">{when(r.created_at)}</span>
          <span className="kpi-hint">{r.duration_ms ? `${Math.round(r.duration_ms / 1000)} seconden` : "—"}</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Website</span>
          <a className="kpi-value small-kpi" href={r.website} target="_blank" rel="noopener noreferrer">
            {r.website.replace(/^https?:\/\//, "").replace(/\/$/, "")}
          </a>
        </div>
        <div className={`card kpi ${d.lead ? "kpi-accent" : ""}`}>
          <span className="kpi-label">Aanvraag</span>
          <span className="kpi-value small-kpi">{d.lead ? d.lead.name : "Nee"}</span>
          {d.lead && <span className="kpi-hint">{LEAD_STATUS[d.lead.status] ?? d.lead.status} · {d.lead.email}</span>}
        </div>
      </div>

      {r.error && <p className="admin-alert">Fout: {r.error}</p>}
      {r.scrubbed && <p className="muted">De inhoud van deze demo is na de bewaartermijn gewist.</p>}

      {(r.input_preview || r.doc_name) && (
        <section className="card admin-card">
          <h2>Invoer van de bezoeker</h2>
          {r.doc_name && <p>📎 {r.doc_name} (bestand zelf is direct na het lezen verwijderd)</p>}
          {r.input_preview && <pre className="admin-pre">{r.input_preview}</pre>}
        </section>
      )}

      {r.result && (
        <section className="card admin-card">
          <h2>{r.result.title}</h2>
          {r.roi && (
            <p className="muted">
              Handmatig ± {r.roi.manual_minutes} min · {r.roi.per_month}× per maand · agent {r.roi.agent_seconds} s
              {r.roi.explanation ? ` — ${r.roi.explanation}` : ""}
            </p>
          )}
          <div className="result-body">
            <Markdown text={r.result.markdown} />
          </div>
        </section>
      )}

      {d.events.length > 0 && (
        <section className="card admin-card">
          <h2>Live-log ({d.events.length} stappen)</h2>
          <ol className="admin-log">
            {d.events.map((e) => (
              <li key={e.seq} className={`k-${e.kind}`}>
                <span>{mmss(e.t)}</span>
                <span>{e.kind === "step" ? (e.data?.status === "start" ? "▸ " : "✓ ") : ""}{e.message || e.kind}</span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  );
}
