"use client";

import Link from "next/link";
import { useState } from "react";
import { sendLead } from "@/lib/agent";
import { INTERESTS, MOMENTS } from "@/lib/interests";
import { ArrowRight, Calendar, Check } from "./icons";
import { useSkin } from "./SkinProvider";


const BOOKING_URL = process.env.NEXT_PUBLIC_BOOKING_URL || "";

export default function LeadForm({
  runId,
  roi,
  website,
  defaultInterest = "gesprek",
  source,
  compact = false,
}: {
  runId?: string;
  roi?: Record<string, unknown>;
  website?: string;
  defaultInterest?: string;
  source: string;
  compact?: boolean;
}) {
  const skin = useSkin();
  const [state, setState] = useState<"idle" | "sending" | "done" | "error">("idle");
  const [error, setError] = useState("");

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setState("sending");
    setError("");
    try {
      await sendLead({
        name: f.get("name"),
        email: f.get("email"),
        phone: f.get("phone"),
        company: f.get("company"),
        website: f.get("website"),
        interest: f.get("interest"),
        preferred: MOMENTS.find((m) => m.value === f.get("preferred"))?.label ?? f.get("preferred"),
        message: f.get("message"),
        consent: f.get("consent") === "on",
        hp: f.get("hp"),
        run_id: runId,
        roi,
        source: `${source}:${skin}`,
      });
      setState("done");
    } catch (err) {
      setError((err as Error).message);
      setState("error");
    }
  }

  if (state === "done") {
    return (
      <div className="lead-done">
        <span className="done-badge">
          <Check size={22} />
        </span>
        <h3>Dank je! We nemen binnen één werkdag contact op.</h3>
        <p className="muted">
          Geen verkooppraatje: we laten zien welke taken je morgen al kunt uitbesteden — en wat het kost.
        </p>
        {BOOKING_URL && (
          <a href={BOOKING_URL} className="btn btn-outline" target="_blank" rel="noopener noreferrer">
            <Calendar /> Of kies zelf direct een moment
          </a>
        )}
      </div>
    );
  }

  return (
    <form className={`contact-form ${compact ? "compact" : "card"}`} onSubmit={onSubmit}>
      <div className="form-row">
        <label>
          Naam
          <input name="name" required autoComplete="name" />
        </label>
        <label>
          E-mail
          <input name="email" type="email" required autoComplete="email" />
        </label>
      </div>
      <div className="form-row">
        <label>
          Bedrijf
          <input name="company" autoComplete="organization" />
        </label>
        <label>
          Telefoon <span className="opt">(optioneel)</span>
          <input name="phone" type="tel" autoComplete="tel" />
        </label>
      </div>
      {!compact && (
        <label>
          Website
          <input name="website" defaultValue={website} placeholder="jouwbedrijf.nl" />
        </label>
      )}
      {compact && <input type="hidden" name="website" value={website ?? ""} />}
      <label>
        Waar kunnen we mee helpen?
        <select name="interest" defaultValue={defaultInterest}>
          {INTERESTS.map((i) => (
            <option key={i.value} value={i.value}>
              {i.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Wanneer schikt een belletje?
        <select name="preferred" defaultValue="zo-snel-mogelijk">
          {MOMENTS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Welke taak kost jullie nu de meeste tijd? <span className="opt">(optioneel)</span>
        <textarea name="message" rows={compact ? 2 : 4} placeholder="Bijv. offertes maken, mails beantwoorden, facturen invoeren…" />
      </label>
      <input className="hp" name="hp" tabIndex={-1} autoComplete="off" aria-hidden />
      <label className="checkbox">
        <input type="checkbox" name="consent" required />
        <span>
          SlimmeKoppen mag contact met mij opnemen over deze aanvraag. Zie de <Link href="/privacy">privacyverklaring</Link>.
        </span>
      </label>
      <button className="btn btn-primary btn-lg" disabled={state === "sending"}>
        {state === "sending" ? "Versturen…" : "Plan mijn gesprek"} <ArrowRight />
      </button>
      {state === "error" && <p className="form-msg error">{error}</p>}
    </form>
  );
}
