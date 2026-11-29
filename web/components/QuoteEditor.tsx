"use client";

import { useMemo, useState } from "react";
import { fmt, LOCALE, type Lang } from "@/lib/i18n";
import { Download } from "./icons";
import { useLang, useT } from "./SkinProvider";

type Line = { omschrijving: string; aantal: number; eenheid: string; prijs: number | null; bron?: string | null; toelichting?: string | null };

export type QuoteData = {
  company: { name: string; website?: string; telefoon?: string | null; email?: string | null; adres?: string | null };
  customer: { name?: string | null; company?: string | null };
  inquiry: { aanvraag?: string; onderwerp?: string };
  title: string;
  intro: string;
  lines: Line[];
  vat_rate: number;
  terms: string[];
  valid_days: number;
  closing: string;
  number: string;
  date: string;
};

const eur = (n: number, lang: Lang) =>
  new Intl.NumberFormat(LOCALE[lang], { style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(n);

const num = (v: string) => {
  const n = parseFloat(v.replace(/\s/g, "").replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", "."));
  return Number.isFinite(n) ? n : null;
};

/** The quote as a real document: prices the website didn't give stay empty and editable; totals are computed live. */
export default function QuoteEditor({ data }: { data: QuoteData }) {
  const t = useT();
  const lang = useLang();
  const [lines, setLines] = useState<Line[]>(() => data.lines.map((l) => ({ ...l })));
  const [raw, setRaw] = useState<Record<string, string>>({});
  const fromSite = useMemo(() => new Set(data.lines.flatMap((l, i) => (l.prijs != null ? [i] : []))), [data.lines]);

  const sub = lines.reduce((s, l) => s + (l.prijs != null ? l.prijs * (l.aantal || 0) : 0), 0);
  const vat = sub * data.vat_rate;
  const missing = lines.filter((l) => l.prijs == null && l.omschrijving.trim()).length;
  const d = new Date(data.date);
  const valid = new Date(d.getTime() + data.valid_days * 86400000);
  const day = (x: Date) => x.toLocaleDateString(LOCALE[lang], { day: "numeric", month: "long", year: "numeric" });

  const set = (i: number, patch: Partial<Line>) => setLines((ls) => ls.map((l, j) => (j === i ? { ...l, ...patch } : l)));

  return (
    <div className="quote-doc">
      <div className="qd-head">
        <div>
          <strong className="qd-company">{data.company.name}</strong>
          <span className="muted small">
            {[data.company.adres, data.company.telefoon, data.company.email].filter(Boolean).join(" · ") ||
              (data.company.website ?? "").replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")}
          </span>
        </div>
        <dl className="qd-meta">
          <dt>{t.q_number}</dt>
          <dd>{data.number}</dd>
          <dt>{t.q_date}</dt>
          <dd>{day(d)}</dd>
          <dt>{t.q_valid}</dt>
          <dd>{day(valid)}</dd>
        </dl>
      </div>

      {(data.customer.name || data.customer.company) && (
        <p className="qd-to">
          <span className="muted">{t.q_to}:</span> {[data.customer.name, data.customer.company].filter(Boolean).join(", ")}
        </p>
      )}
      <h3 className="qd-title">{data.title}</h3>
      {data.inquiry.aanvraag && (
        <blockquote className="qd-request">
          <span className="muted small">{t.q_request}</span>
          {data.inquiry.aanvraag}
        </blockquote>
      )}
      {data.intro && <p>{data.intro}</p>}

      <p className="muted small no-print">{t.q_edit_hint}</p>
      <div className="qd-table-wrap">
        <table className="qd-table">
          <thead>
            <tr>
              <th>{t.q_desc}</th>
              <th className="r">{t.q_qty}</th>
              <th className="r">{t.q_unit}</th>
              <th className="r">{t.q_line}</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l, i) => (
              <tr key={i} className={l.prijs == null ? "qd-missing" : ""}>
                <td>
                  <input className="qd-in" value={l.omschrijving} onChange={(e) => set(i, { omschrijving: e.target.value })} aria-label={t.q_desc} />
                  {fromSite.has(i) && l.prijs === data.lines[i]?.prijs && <small className="qd-src">✓ {t.q_site_price}</small>}
                  {l.toelichting && <small className="qd-note">{l.toelichting}</small>}
                </td>
                <td className="r">
                  <input
                    className="qd-in qd-num qd-qty"
                    inputMode="decimal"
                    value={raw[`q${i}`] ?? String(l.aantal).replace(".", ",")}
                    onChange={(e) => {
                      setRaw((r) => ({ ...r, [`q${i}`]: e.target.value }));
                      set(i, { aantal: num(e.target.value) ?? 0 });
                    }}
                    aria-label={t.q_qty}
                  />{" "}
                  <span className="muted small">{l.eenheid}</span>
                </td>
                <td className="r">
                  <span className="qd-eur">€</span>
                  <input
                    className="qd-in qd-num"
                    inputMode="decimal"
                    placeholder={t.q_fill}
                    value={raw[i] ?? (l.prijs != null ? l.prijs.toFixed(2).replace(".", ",") : "")}
                    onChange={(e) => {
                      setRaw((r) => ({ ...r, [i]: e.target.value }));
                      set(i, { prijs: e.target.value.trim() ? num(e.target.value) : null });
                    }}
                    aria-label={t.q_unit}
                  />
                </td>
                <td className="r qd-amount">{l.prijs != null ? eur(l.prijs * (l.aantal || 0), lang) : "—"}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={3} className="r">
                {t.q_sub}
              </td>
              <td className="r">{eur(sub, lang)}</td>
            </tr>
            <tr>
              <td colSpan={3} className="r">
                {fmt(t.q_vat, { pct: Math.round(data.vat_rate * 100) })}
              </td>
              <td className="r">{eur(vat, lang)}</td>
            </tr>
            <tr className="qd-grand">
              <td colSpan={3} className="r">
                {t.q_total}
              </td>
              <td className="r">{eur(sub + vat, lang)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <div className="qd-tools no-print">
        <button
          type="button"
          className="link-btn"
          onClick={() => setLines((ls) => [...ls, { omschrijving: "", aantal: 1, eenheid: lang === "de" ? "Stk." : "st", prijs: null }])}
        >
          + {t.q_add}
        </button>
        <span className={`qd-status ${missing ? "warn" : "ok"}`}>{missing ? fmt(t.q_missing, { n: missing }) : t.q_complete}</span>
      </div>

      {data.terms.length > 0 && (
        <>
          <h4>{t.q_terms}</h4>
          <ul className="qd-terms">
            {data.terms.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </>
      )}
      {data.closing && <p>{data.closing}</p>}
      <div className="no-print">
        <button type="button" className="btn btn-outline btn-sm" onClick={() => window.print()}>
          <Download /> {t.q_print}
        </button>
      </div>
    </div>
  );
}
