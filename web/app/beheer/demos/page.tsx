import Link from "next/link";
import { agent } from "../auth";
import { TASK, when, type Run } from "../format";

type SP = { taak?: string; stijl?: string; status?: string; q?: string; dagen?: string };

export default async function Demos({ searchParams }: { searchParams: Promise<SP> }) {
  const sp = await searchParams;
  const days = Number(sp.dagen) || 30;
  const q = new URLSearchParams({ days: String(days) });
  if (sp.taak) q.set("task", sp.taak);
  if (sp.stijl) q.set("skin", sp.stijl);
  if (sp.status) q.set("status", sp.status);
  if (sp.q) q.set("q", sp.q);
  const data = await agent<{ runs: Run[]; total: number }>(`/admin/runs?${q}`);

  return (
    <>
      <div className="admin-title">
        <h1>Demo’s</h1>
        <span className="muted">{data.total} in de laatste {days} dagen</span>
      </div>

      <form className="card admin-filters">
        <label>
          Zoek
          <input name="q" defaultValue={sp.q} placeholder="website of bedrijf" />
        </label>
        <label>
          Taak
          <select name="taak" defaultValue={sp.taak ?? ""}>
            <option value="">Alle</option>
            {Object.entries(TASK).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Stijl
          <select name="stijl" defaultValue={sp.stijl ?? ""}>
            <option value="">Alle</option>
            <option value="default">default</option>
            <option value="sanne">sanne</option>
            <option value="henk">henk</option>
            <option value="noor">noor</option>
            <option value="felix">felix (DE)</option>
          </select>
        </label>
        <label>
          Status
          <select name="status" defaultValue={sp.status ?? ""}>
            <option value="">Alle</option>
            <option value="done">Geslaagd</option>
            <option value="error">Fout</option>
            <option value="running">Bezig</option>
            <option value="queued">Wachtrij</option>
          </select>
        </label>
        <label>
          Periode
          <select name="dagen" defaultValue={String(days)}>
            <option value="7">7 dagen</option>
            <option value="30">30 dagen</option>
            <option value="90">90 dagen</option>
            <option value="365">1 jaar</option>
          </select>
        </label>
        <button className="btn btn-primary btn-sm">Filter</button>
        <Link href="/beheer/demos" className="link-btn">
          Wissen
        </Link>
      </form>

      <section className="card admin-card">
        {data.runs.length === 0 ? (
          <p className="muted">Geen demo’s gevonden.</p>
        ) : (
          <div className="dt-wrap">
            <table className="dt">
              <thead>
                <tr>
                  <th>Wanneer</th>
                  <th>Bedrijf / website</th>
                  <th>Taak</th>
                  <th>Stijl</th>
                  <th>Status</th>
                  <th className="num">Duur</th>
                  <th>Aanvraag</th>
                </tr>
              </thead>
              <tbody>
                {data.runs.map((r) => (
                  <tr key={r.id} className="row-link">
                    <td>
                      <Link href={`/beheer/demos/${r.id}`}>{when(r.created_at)}</Link>
                    </td>
                    <td className="dt-name">
                      <Link href={`/beheer/demos/${r.id}`}>{r.company_name ?? r.website.replace(/^https?:\/\//, "")}</Link>
                      <small>{r.website}</small>
                    </td>
                    <td>
                      {TASK[r.task] ?? r.task}
                      {r.doc_name && <small>📎 {r.doc_name}</small>}
                    </td>
                    <td>{r.skin}</td>
                    <td>
                      <span className={`status status-${r.status === "done" ? "won" : r.status === "error" ? "lost" : "new"}`}>
                        {r.status === "done" ? "geslaagd" : r.status === "error" ? "fout" : r.status}
                      </span>
                      {r.error && <small className="warn">{r.error}</small>}
                    </td>
                    <td className="num">{r.duration_ms ? `${Math.round(r.duration_ms / 1000)} s` : "—"}</td>
                    <td>{r.lead_id ? <Link href="/beheer/aanvragen">✓ #{r.lead_id}</Link> : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
