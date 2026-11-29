"use client";

import Link from "next/link";
import { useState } from "react";
import { sendLead } from "@/lib/agent";
import { interestsFor, momentsFor } from "@/lib/interests";
import { ArrowRight, Calendar, Check } from "./icons";
import { useLang, useSkin, useT } from "./SkinProvider";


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
  const lang = useLang();
  const t = useT();
  const INTERESTS = interestsFor(lang);
  const MOMENTS = momentsFor(lang);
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
        lang,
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
        <h3>{t.f_done}</h3>
        <p className="muted">{t.f_done_text}</p>
        {BOOKING_URL && (
          <a href={BOOKING_URL} className="btn btn-outline" target="_blank" rel="noopener noreferrer">
            <Calendar /> {t.f_booking}
          </a>
        )}
      </div>
    );
  }

  return (
    <form className={`contact-form ${compact ? "compact" : "card"}`} onSubmit={onSubmit}>
      <div className="form-row">
        <label>
          {t.f_name}
          <input name="name" required autoComplete="name" />
        </label>
        <label>
          {t.f_email}
          <input name="email" type="email" required autoComplete="email" />
        </label>
      </div>
      <div className="form-row">
        <label>
          {t.f_company}
          <input name="company" autoComplete="organization" />
        </label>
        <label>
          {t.f_phone} <span className="opt">{t.f_optional}</span>
          <input name="phone" type="tel" autoComplete="tel" />
        </label>
      </div>
      {!compact && (
        <label>
          {t.f_website}
          <input name="website" defaultValue={website} placeholder={t.f_website_ph} />
        </label>
      )}
      {compact && <input type="hidden" name="website" value={website ?? ""} />}
      <label>
        {t.f_interest}
        <select name="interest" defaultValue={defaultInterest}>
          {INTERESTS.map((i) => (
            <option key={i.value} value={i.value}>
              {i.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t.f_moment}
        <select name="preferred" defaultValue="zo-snel-mogelijk">
          {MOMENTS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t.f_message} <span className="opt">{t.f_optional}</span>
        <textarea name="message" rows={compact ? 2 : 4} placeholder={t.f_message_ph} />
      </label>
      <input className="hp" name="hp" tabIndex={-1} autoComplete="off" aria-hidden />
      <label className="checkbox">
        <input type="checkbox" name="consent" required />
        <span>
          {t.f_consent} <Link href={lang === "de" ? "/datenschutz" : "/privacy"}>{t.f_privacy_link}</Link>.
        </span>
      </label>
      <button className="btn btn-primary btn-lg" disabled={state === "sending"}>
        {state === "sending" ? t.f_sending : t.f_submit} <ArrowRight />
      </button>
      {state === "error" && <p className="form-msg error">{error}</p>}
    </form>
  );
}
