"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowRight } from "./icons";

export const DIGITAL_EMPLOYEE_FROM = 500;

export type RoiValues = {
  perMonth: number;
  minutes: number;
  rate: number;
  share: number;
  hoursSaved: number;
  costSaved: number;
  net: number;
};

const fmtEur = (n: number) =>
  new Intl.NumberFormat("nl-NL", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(n);
const fmtNum = (n: number, d = 0) => new Intl.NumberFormat("nl-NL", { maximumFractionDigits: d }).format(n);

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
  title = "Wat levert het jou op?",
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
        <h3>{title}</h3>
        {subtitle && <p className="muted roi-sub">{subtitle}</p>}
        <Slider label="Hoe vaak per maand?" value={perMonth} min={1} max={1000} suffix="keer" onChange={setPerMonth} />
        <Slider label="Tijd per keer (handmatig)" value={minutes} min={1} max={240} suffix="min" onChange={setMinutes} />
        <Slider label="Kosten medewerker per uur" value={rate} min={20} max={150} suffix="€" onChange={setRate} />
        <Slider label="Deel dat de digitale medewerker overneemt" value={share} min={20} max={100} step={5} suffix="%" onChange={setShare} />
      </div>
      <div className="roi-out">
        <div className="roi-big">
          <span>Tijd terug per maand</span>
          <strong>{fmtNum(v.hoursSaved, v.hoursSaved < 10 ? 1 : 0)} uur</strong>
          <em>{fte >= 0.1 ? `≈ ${fmtNum(fte, 1)} fte` : "per maand"}</em>
        </div>
        <dl className="roi-lines">
          <div>
            <dt>Waarde van die tijd</dt>
            <dd>{fmtEur(v.costSaved)}</dd>
          </div>
          <div>
            <dt>Digitale medewerker</dt>
            <dd>vanaf {fmtEur(DIGITAL_EMPLOYEE_FROM)}</dd>
          </div>
          <div className={`roi-net ${v.net >= 0 ? "pos" : "neg"}`}>
            <dt>Netto per maand</dt>
            <dd>{fmtEur(v.net)}</dd>
          </div>
          <div>
            <dt>Per jaar</dt>
            <dd>{fmtEur(v.net * 12)}</dd>
          </div>
        </dl>
        {v.net < 0 && (
          <p className="roi-note">
            Bij dit volume loont een vaste digitale medewerker nog niet. Vaak combineren we dan meerdere taken — of
            is een eenmalige automatisering slimmer.
          </p>
        )}
        {showCta && (
          <Link
            href={`/contact?interesse=medewerker&uren=${Math.round(v.hoursSaved)}&netto=${Math.round(v.net)}&keer=${perMonth}&min=${minutes}&tarief=${rate}`}
            className="btn btn-primary roi-cta"
          >
            Bespreek mijn besparing <ArrowRight />
          </Link>
        )}
      </div>
    </div>
  );
}
