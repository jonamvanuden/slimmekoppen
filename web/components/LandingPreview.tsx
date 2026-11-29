"use client";

import { useT } from "./SkinProvider";

export type Landing = {
  kop?: string;
  subkop?: string;
  secties?: { titel?: string; tekst?: string }[];
  bewijs?: string[];
  cta?: string;
};

/** The campaign's landing page, rendered as a page in a browser frame (neutral styling, not the site skin). */
export default function LandingPreview({ lp, company, site }: { lp: Landing; company: string; site: string }) {
  const t = useT();
  if (!lp?.kop) return null;
  const host = site.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
  return (
    <div className="lp-wrap">
      <p className="muted small">{t.lp_preview}</p>
      <div className="lp-frame">
        <div className="lp-bar">
          <i />
          <i />
          <i />
          <span>{host}/actie</span>
        </div>
        <div className="lp-page">
          <div className="lp-nav">
            <strong>{company}</strong>
            <span className="lp-btn sm">{lp.cta}</span>
          </div>
          <div className="lp-hero">
            <h2>{lp.kop}</h2>
            {lp.subkop && <p>{lp.subkop}</p>}
            {lp.cta && <span className="lp-btn">{lp.cta}</span>}
          </div>
          {(lp.secties ?? []).length > 0 && (
            <div className="lp-sections">
              {(lp.secties ?? []).slice(0, 3).map((s, i) => (
                <div key={i} className="lp-sec">
                  <strong>{s.titel}</strong>
                  <p>{s.tekst}</p>
                </div>
              ))}
            </div>
          )}
          {(lp.bewijs ?? []).length > 0 && (
            <ul className="lp-proof">
              {(lp.bewijs ?? []).slice(0, 4).map((b) => (
                <li key={b}>✓ {b}</li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
