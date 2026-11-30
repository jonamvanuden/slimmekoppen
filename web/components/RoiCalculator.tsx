"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { eur, fmt, LOCALE } from "@/lib/i18n";
import { ArrowRight } from "./icons";
import { useLang, useT } from "./SkinProvider";

export const DIGITAL_EMPLOYEE_FROM = 299;

export type RoiValues = {
  perMonth: number;
  minutes: number;
  rate: number;
  share: number;
  hoursSaved: number;
  costSaved: number;
  net: number;
};

let LOC = "nl-NL";
const fmtNum = (n: number, d = 0) => new Intl.NumberFormat(LOC, { maximumFractionDigits: d }).format(n);

function Slider(props: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  suffix: string;
  onChange: (v: number) => void;
}) {
  const pct = ((props.value - props.min) / (props.max - props.min)) * 100;
  return (
    <label className="roi-field">
      <span className="roi-label">
        {props.label}
        <b>
          {fmtNum(props.value)} {props.suffix}
        </b>
      </span>
      <input
        type="range"
        min={props.min}
        max={props.max}
        step={props.step ?? 1}
        value={props.value}
        style={{ ["--pct" as string]: `${pct}%` }}
        onChange={(e) => props.onChange(Number(e.target.value))}
      />
    </label>
  );
}

export default function RoiCalculator({
  initial,
  title,
  subtitle,
  onChange,
  showCta = true,
}: {
  initial?: { perMonth?: number; minutes?: number; rate?: number };
  title?: string;
  subtitle?: string;
  onChange?: (v: RoiValues) => void;
  showCta?: boolean;
}) {
  const lang = useLang();
  const t = useT();
  LOC = LOCALE[lang];
  const fmtEur = (n: number) => eur(n, lang);
  const [perMonth, setPerMonth] = useState(initial?.perMonth ?? 120);
  const [minutes, setMinutes] = useState(initial?.minutes ?? 15);
  const [rate, setRate] = useState(initial?.rate ?? 45);
  const [share, setShare] = useState(80);

  useEffect(() => {
    if (initial?.perMonth) setPerMonth(initial.perMonth);
    if (initial?.minutes) setMinutes(initial.minutes);
    if (initial?.rate) setRate(initial.rate);
  }, [initial?.perMonth, initial?.minutes, initial?.rate]);

  const v = useMemo<RoiValues>(() => {
    const hoursSaved = ((perMonth * minutes) / 60) * (share / 100);
    const costSaved = hoursSaved * rate;
    return { perMonth, minutes, rate, share, hoursSaved, costSaved, net: costSaved - DIGITAL_EMPLOYEE_FROM };
  }, [perMonth, minutes, rate, share]);

  useEffect(() => onChange?.(v), [v, onChange]);

  const fte = v.hoursSaved / 144;

  return (
    <div className="roi card">
      <div className="roi-inputs">
        <h3>{title ?? t.roi_title}</h3>
        {subtitle && <p className="muted roi-sub">{subtitle}</p>}
        <Slider label={t.roi_per_month} value={perMonth} min={1} max={1000} suffix={t.roi_times} onChange={setPerMonth} />
        <Slider label={t.roi_minutes} value={minutes} min={1} max={240} suffix={t.roi_min} onChange={setMinutes} />
        <Slider label={t.roi_rate} value={rate} min={20} max={150} suffix="€" onChange={setRate} />
        <Slider label={t.roi_share} value={share} min={20} max={100} step={5} suffix="%" onChange={setShare} />
      </div>
      <div className="roi-out">
        <div className="roi-big">
          <span>{t.roi_back}</span>
          <strong>{fmt(t.roi_hours, { n: fmtNum(v.hoursSaved, v.hoursSaved < 10 ? 1 : 0) })}</strong>
          <em>{fte >= 0.1 ? fmt(t.roi_fte, { n: fmtNum(fte, 1) }) : t.roi_pm}</em>
        </div>
        <dl className="roi-lines">
          <div>
            <dt>{t.roi_value}</dt>
            <dd>{fmtEur(v.costSaved)}</dd>
          </div>
          <div>
            <dt>{t.roi_employee}</dt>
            <dd>{fmt(t.roi_from, { n: fmtEur(DIGITAL_EMPLOYEE_FROM) })}</dd>
          </div>
          <div className={`roi-net ${v.net >= 0 ? "pos" : "neg"}`}>
            <dt>{t.roi_net}</dt>
            <dd>{fmtEur(v.net)}</dd>
          </div>
          <div>
            <dt>{t.roi_year}</dt>
            <dd>{fmtEur(v.net * 12)}</dd>
          </div>
        </dl>
        {v.net < 0 && (
          <p className="roi-note">{t.roi_note}</p>
        )}
        {showCta && (
          <Link
            href={`/contact?interesse=medewerker&uren=${Math.round(v.hoursSaved)}&netto=${Math.round(v.net)}&keer=${perMonth}&min=${minutes}&tarief=${rate}`}
            className="btn btn-primary roi-cta"
          >
            {t.roi_cta} <ArrowRight />
          </Link>
        )}
      </div>
    </div>
  );
}
