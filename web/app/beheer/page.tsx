import Link from "next/link";
import { agent } from "./auth";
import { pct, TASK, when } from "./format";

type Group = { key: string; runs: number; done: number; errors: number; leads: number };
type Overview = {
  period_days: number;
  retention_days: number;
  kpis: {
    runs: number; done: number; errors: number; success_rate: number | null; avg_seconds: number | null;
    websites: number; leads: number; leads_from_demo: number; conversion: number | null; leads_open: number;
  };
  daily: { date: string; runs: number; done: number; leads: number }[];
  by_task: Group[];
  by_skin: Group[];
  lead_sources: { key: string; leads: number }[];
  errors: { message: string; count: number }[];
  notifications: { email: boolean; webhook: boolean };
};

const PERIODS = [7, 30, 90];

function GroupTable({ title, rows, label }: { title: string; rows: Group[]; label: (k: string) => string }) {
  return (
    <section className="card admin-card">
      <h2>{title}</h2>
      {rows.length === 0 ? (
        <p className="muted">Nog geen demo’s in deze periode.</p>
      ) : (
        <div className="dt-wrap">
          <table className="dt">
            <thead>
              <tr>
                <th></th>
                <th className="num">Demo’s</th>
                <th className="num">Geslaagd</th>
                <th className="num">Fout</th>
                <th className="num">Aanvragen</th>
                <th className="num">Conversie</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((g) => (
                <tr key={g.key}>
                  <td className="dt-name">{label(g.key)}</td>
                  <td className="num">{g.runs}</td>
                  <td className="num">{g.done}</td>
                  <td className="num">{g.errors || ""}</td>
                  <td className="num">{g.leads || ""}</td>
                  <td className="num">{g.done ? pct(Math.round((1000 * g.leads) / g.done) / 10) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default async function Overzicht({ searchParams }: { searchParams: Promise<{ dagen?: string }> }) {
  const sp = await searchParams;
  const days = PERIODS.includes(Number(sp.dagen)) ? Number(sp.dagen) : 30;
  const o = await agent<Overview>(`/admin/overview?days=${days}`);
  const k = o.kpis;
  const max = Math.max(1, ...o.daily.map((d) => d.runs));
  const notify = [o.notifications.email && "e-mail", o.notifications.webhook && "webhook"].filter(Boolean).join(" + ");

  return (
    <>
      <div className="admin-title">
        <h1>Overzicht</h1>
        <div className="seg">
          {PERIODS.map((p) => (
            <Link key={p} href={`/beheer?dagen=${p}`} className={p === days ? "on" : ""}>
              {p} dagen
            </Link>
          ))}
        </div>
      </div>

      {!notify && (
        <p className="admin-alert">
          Je krijgt nog geen melding bij nieuwe aanvragen. Vul SMTP_* of LEAD_WEBHOOK_URL in het .env-bestand in.
        </p>
      )}

      <div className="kpis">
        <div className="card kpi">
          <span className="kpi-label">Demo’s gestart</span>
          <span className="kpi-value">{k.runs}</span>
          <span className="kpi-hint">{k.websites} verschillende websites</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Geslaagd</span>
          <span className="kpi-value">{pct(k.success_rate)}</span>
          <span className="kpi-hint">
            {k.done} klaar · {k.errors} fout{k.avg_seconds ? ` · gem. ${k.avg_seconds} s` : ""}
          </span>
        </div>
        <Link href="/beheer/aanvragen" className="card kpi kpi-accent">
          <span className="kpi-label">Aanvragen</span>
          <span className="kpi-value">{k.leads}</span>
          <span className="kpi-hint">{k.leads_open} nog niet opgepakt</span>
        </Link>
        <div className="card kpi">
          <span className="kpi-label">Demo → aanvraag</span>
          <span className="kpi-value">{pct(k.conversion)}</span>
          <span className="kpi-hint">{k.leads_from_demo} aanvragen direct na een demo</span>
        </div>
      </div>

      <section className="card admin-card">
        <h2>Per dag</h2>
        <div className="bars" role="img" aria-label="Demo’s en aanvragen per dag">
          {o.daily.map((d) => (
            <div key={d.date} className="bar-col" title={`${when(d.date, false)}: ${d.runs} demo’s, ${d.leads} aanvragen`}>
              <div className="bar-stack">
                <span className="bar bar-runs" style={{ height: `${(100 * d.runs) / max}%` }} />
                {d.leads > 0 && <span className="bar-lead">{d.leads}</span>}
              </div>
              <small>{days <= 30 || d.date.endsWith("01") ? new Date(d.date).getDate() : ""}</small>
            </div>
          ))}
        </div>
        <p className="muted small legend">
          <i className="lg-runs" /> demo’s per dag (max {max}) · <i className="lg-lead" /> aantal aanvragen
        </p>
      </section>

      <div className="dash-grid-2">
        <GroupTable title="Per taak" rows={o.by_task} label={(key) => TASK[key] ?? key} />
        <GroupTable title="Per stijl (subdomein)" rows={o.by_skin} label={(key) => key} />
      </div>

      <div className="dash-grid-2">
        <section className="card admin-card">
          <h2>Waar komen aanvragen vandaan?</h2>
          {o.lead_sources.length === 0 ? (
            <p className="muted">Nog geen aanvragen in deze periode.</p>
          ) : (
            <ul className="admin-list">
              {o.lead_sources.map((s) => (
                <li key={s.key}>
                  <span>{s.key}</span>
                  <b>{s.leads}</b>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="card admin-card">
          <h2>Meest voorkomende fouten</h2>
          {o.errors.length === 0 ? (
            <p className="muted">Geen fouten in deze periode.</p>
          ) : (
            <ul className="admin-list">
              {o.errors.map((e) => (
                <li key={e.message}>
                  <span>{e.message || "(onbekend)"}</span>
                  <b>{e.count}</b>
                </li>
              ))}
            </ul>
          )}
          <Link href="/beheer/demos?status=error" className="link-accent small">
            Bekijk mislukte demo’s →
          </Link>
        </section>
      </div>
      <p className="muted small">
        Invoer, resultaat en live-log van een demo worden na {o.retention_days} dagen gewist; de statistiek blijft.
      </p>
    </>
  );
}
