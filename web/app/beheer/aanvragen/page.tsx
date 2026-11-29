import Link from "next/link";
import { updateLead } from "../actions";
import { agent } from "../auth";
import { INTEREST, LEAD_STATUS, when, type Lead } from "../format";

export default async function Aanvragen({ searchParams }: { searchParams: Promise<{ status?: string }> }) {
  const sp = await searchParams;
  const { leads } = await agent<{ leads: Lead[] }>("/admin/leads");
  const shown = sp.status ? leads.filter((l) => l.status === sp.status) : leads;
  const count = (s: string) => leads.filter((l) => l.status === s).length;

  return (
    <>
      <div className="admin-title">
        <h1>Aanvragen</h1>
        <a href="/beheer/aanvragen/csv" className="btn btn-outline btn-sm">
          Download CSV
        </a>
      </div>
      <div className="seg seg-wrap">
        <Link href="/beheer/aanvragen" className={!sp.status ? "on" : ""}>
          Alle ({leads.length})
        </Link>
        {Object.entries(LEAD_STATUS).map(([k, v]) => (
          <Link key={k} href={`/beheer/aanvragen?status=${k}`} className={sp.status === k ? "on" : ""}>
            {v} ({count(k)})
          </Link>
        ))}
      </div>

      {shown.length === 0 ? (
        <p className="muted">Geen aanvragen{sp.status ? " met deze status" : ""}.</p>
      ) : (
        <div className="lead-cards">
          {shown.map((l) => (
            <article key={l.id} className={`card lead-card st-${l.status}`}>
              <header>
                <div>
                  <h3>
                    {l.name}
                    {l.company && <span className="muted"> · {l.company}</span>}
                  </h3>
                  <p className="muted small">
                    #{l.id} · {when(l.created_at)} · {l.source ?? "site"}
                    {l.notified === false && <span className="warn"> · geen melding verstuurd</span>}
                  </p>
                </div>
                <span className={`status status-${l.status === "won" ? "won" : l.status === "lost" ? "lost" : l.status === "new" ? "new" : "qualified"}`}>
                  {LEAD_STATUS[l.status] ?? l.status}
                </span>
              </header>
              <dl className="lead-dl">
                <div>
                  <dt>E-mail</dt>
                  <dd>
                    <a href={`mailto:${l.email}`}>{l.email}</a>
                  </dd>
                </div>
                <div>
                  <dt>Telefoon</dt>
                  <dd>{l.phone ? <a href={`tel:${l.phone}`}>{l.phone}</a> : "—"}</dd>
                </div>
                <div>
                  <dt>Interesse</dt>
                  <dd>{INTEREST[l.interest ?? ""] ?? l.interest ?? "—"}</dd>
                </div>
                <div>
                  <dt>Bellen</dt>
                  <dd>{l.preferred ?? "—"}</dd>
                </div>
                <div>
                  <dt>Website</dt>
                  <dd>{l.website ?? "—"}</dd>
                </div>
                <div>
                  <dt>Besparing</dt>
                  <dd>
                    {l.roi && "hours_saved" in l.roi
                      ? `${l.roi.hours_saved} uur/mnd${l.roi.net_per_month != null ? ` · € ${l.roi.net_per_month} netto` : ""}`
                      : "—"}
                  </dd>
                </div>
              </dl>
              {l.message && <p className="lead-msg">{l.message}</p>}
              {l.run_id && (
                <Link href={`/beheer/demos/${l.run_id}`} className="link-accent small">
                  Bekijk de demo die deze aanvraag deed →
                </Link>
              )}
              <form action={updateLead} className="lead-update">
                <input type="hidden" name="id" value={l.id} />
                <select name="status" defaultValue={l.status}>
                  {Object.entries(LEAD_STATUS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
                <input name="note" defaultValue={l.note ?? ""} placeholder="Notitie (bijv. gebeld, offerte gestuurd…)" />
                <button className="btn btn-primary btn-sm">Opslaan</button>
              </form>
            </article>
          ))}
        </div>
      )}
    </>
  );
}
