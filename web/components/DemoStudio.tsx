"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AGENT, startRun, type Roi, type RunEvent, type RunResult, type TaskKey } from "@/lib/agent";
import { ACCEPT, COMMON_STEPS, TASKS, taskByKey } from "@/lib/tasks";
import Avatar, { PERSONAS } from "./Avatar";
import LeadForm from "./LeadForm";
import { useSkin } from "./SkinProvider";
import Markdown from "./Markdown";
import RoiCalculator, { type RoiValues } from "./RoiCalculator";
import {
  ArrowRight,
  Chat,
  Check,
  Clock,
  Copy,
  Download,
  FileScan,
  Globe,
  Quote,
  Radar,
  Refresh,
  Shield,
  Star,
  Upload,
} from "./icons";

const TASK_ICONS: Record<TaskKey, (p: { size?: number }) => React.ReactElement> = {
  reviews: Star,
  inquiry: Chat,
  quote: Quote,
  document: FileScan,
  research: Radar,
};

const KIND_LABEL: Record<RunResult["kind"], string> = {
  email: "E-mail",
  quote: "Offerte",
  extraction: "Gegevens",
  report: "Rapport",
  reviews: "Reviews",
};

type Phase = "form" | "running" | "done" | "error";

const mmss = (ms: number) => {
  const s = Math.max(0, Math.floor(ms / 1000));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
};

const host = (url: string) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

const CONSOLE_TITLE = { sanne: "Sanne · live", henk: "Chat", noor: "Werkbon" } as const;

export default function DemoStudio() {
  const skin = useSkin();
  const [website, setWebsite] = useState("");
  const [task, setTask] = useState<TaskKey>("reviews");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [phase, setPhase] = useState<Phase>("form");
  const [runId, setRunId] = useState("");
  const [runSite, setRunSite] = useState("");
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [result, setResult] = useState<RunResult | null>(null);
  const [roi, setRoi] = useState<Roi | null>(null);
  const [runError, setRunError] = useState("");
  const [startedAt, setStartedAt] = useState(0);
  const [now, setNow] = useState(0);
  const [copied, setCopied] = useState(false);
  const [roiValues, setRoiValues] = useState<RoiValues | null>(null);

  const esRef = useRef<EventSource | null>(null);
  const logRef = useRef<HTMLOListElement | null>(null);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const resultRef = useRef<HTMLDivElement | null>(null);

  const meta = taskByKey(task);
  const persona = PERSONAS[task];
  /** Name of the colleague doing the work, for skins that have one. */
  const worker = skin === "henk" ? persona.name : skin === "sanne" ? "Sanne" : null;

  useEffect(() => () => esRef.current?.close(), []);

  useEffect(() => {
    if (phase !== "running") return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [phase]);

  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [events.length]);

  useEffect(() => {
    if (phase === "done") resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [phase]);

  const listen = useCallback((id: string) => {
    esRef.current?.close();
    const es = new EventSource(`${AGENT}/runs/${id}/events`);
    esRef.current = es;
    let finished = false;
    es.onmessage = (msg) => {
      let e: RunEvent;
      try {
        e = JSON.parse(msg.data);
      } catch {
        return;
      }
      setEvents((prev) => (prev.some((p) => p.seq === e.seq) ? prev : [...prev, e]));
      if (e.kind === "result") setResult((e.data?.result as RunResult) ?? null);
      if (e.kind === "roi") setRoi((e.data?.roi as Roi) ?? null);
      if (e.kind === "done") {
        finished = true;
        setPhase("done");
        es.close();
      }
      if (e.kind === "error") {
        finished = true;
        setRunError(e.message);
        setPhase("error");
        es.close();
      }
    };
    es.onerror = () => {
      // EventSource reconnects by itself (resuming via Last-Event-ID); only give up when it closed for good.
      if (!finished && es.readyState === EventSource.CLOSED) {
        setRunError("De verbinding met de digitale medewerker viel weg. Probeer het opnieuw.");
        setPhase("error");
      }
    };
  }, []);

  async function onStart(e: React.FormEvent) {
    e.preventDefault();
    setFormError("");
    if (!website.trim()) return setFormError("Vul eerst het adres van je website in.");
    if (!meta.optionalInput && !text.trim() && !file)
      return setFormError("Plak een bericht, beschrijf de taak of upload een document.");
    setSubmitting(true);
    try {
      const run = await startRun({ website, task, text, file, skin });
      setEvents([]);
      setResult(null);
      setRoi(null);
      setRunError("");
      setRunId(run.run_id);
      setRunSite(run.website);
      setStartedAt(Date.now());
      setNow(Date.now());
      setPhase("running");
      listen(run.run_id);
      requestAnimationFrame(() => rootRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  function reset() {
    esRef.current?.close();
    setPhase("form");
    setEvents([]);
    setResult(null);
    setRoi(null);
    setRunId("");
    setText("");
    setFile(null);
    rootRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function pickFile(f: File | null | undefined) {
    if (!f) return;
    if (f.size > 8 * 1024 * 1024) return setFormError("Het bestand is groter dan 8 MB.");
    setFormError("");
    setFile(f);
  }

  // ---------- derived view state
  const steps = useMemo(() => {
    const planned = [...meta.steps];
    if (file || events.some((e) => e.step === "document")) planned.splice(1, 0, COMMON_STEPS.document);
    const started = new Map<string, string>();
    const done = new Map<string, string>();
    for (const e of events) {
      if (e.kind !== "step" || !e.step) continue;
      if (e.data?.status === "start") {
        started.set(e.step, e.message);
        done.delete(e.step); // a revision restarts a step
      } else done.set(e.step, e.message);
    }
    return planned.map((s) => ({
      ...s,
      label: started.get(s.key) ?? s.label,
      summary: done.get(s.key),
      status: done.has(s.key) ? "done" : started.has(s.key) ? "active" : "todo",
    }));
  }, [events, meta, file]);

  const sources = events.filter((e) => e.kind === "source");
  const lastT = events.length ? events[events.length - 1].t : 0;
  const elapsed = phase === "running" ? now - startedAt : lastT;
  const progress = Math.round((steps.filter((s) => s.status === "done").length / steps.length) * 100);

  async function copyResult() {
    if (!result) return;
    await navigator.clipboard.writeText(result.copy_text || result.markdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  function downloadResult() {
    if (!result) return;
    const blob = new Blob([result.markdown], { type: "text/markdown;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${result.title.replace(/[^\w\-]+/g, "-").toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const leadRoi = useMemo(
    () =>
      roiValues
        ? {
            task,
            per_month: roiValues.perMonth,
            minutes: roiValues.minutes,
            rate: roiValues.rate,
            hours_saved: Math.round(roiValues.hoursSaved),
            net_per_month: Math.round(roiValues.net),
          }
        : undefined,
    [roiValues, task],
  );

  // ---------- render
  return (
    <div className="studio" ref={rootRef}>
      {phase === "form" ? (
        <form className="studio-form card" onSubmit={onStart}>
          <div className="studio-step">
            <span className="step-num">1</span>
            <div className="step-body">
              <label className="step-title" htmlFor="sk-website">
                Wat is de website van je bedrijf?
              </label>
              <div className="input-icon">
                <Globe />
                <input
                  id="sk-website"
                  value={website}
                  onChange={(e) => setWebsite(e.target.value)}
                  placeholder="jouwbedrijf.nl"
                  inputMode="url"
                  autoComplete="url"
                  spellCheck={false}
                />
              </div>
              <p className="hint">De digitale medewerker leest je website zoals een nieuwe collega dat zou doen.</p>
            </div>
          </div>

          <div className="studio-step">
            <span className="step-num">2</span>
            <div className="step-body">
              <span className="step-title">Welke taak mag hij doen?</span>
              <div className="task-grid" role="radiogroup" aria-label="Taak">
                {TASKS.map((t) => {
                  const Icon = TASK_ICONS[t.key];
                  return (
                    <button
                      type="button"
                      key={t.key}
                      role="radio"
                      aria-checked={task === t.key}
                      className={`task-tile ${task === t.key ? "on" : ""}`}
                      onClick={() => setTask(t.key)}
                    >
                      {skin === "henk" ? (
                        <Avatar p={PERSONAS[t.key]} size={52} className="task-avatar" />
                      ) : (
                        <span className="task-icon">
                          <Icon size={24} />
                        </span>
                      )}
                      {t.badge && <span className="task-badge">{t.badge}</span>}
                      <span className="task-text">
                        {skin === "henk" && (
                          <small className="task-who">
                            {PERSONAS[t.key].name} · {PERSONAS[t.key].role}
                          </small>
                        )}
                        <strong>{t.label}</strong>
                        <span>{t.short}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="studio-step">
            <span className="step-num">3</span>
            <div className="step-body">
              <div className="step-title-row">
                <label className="step-title" htmlFor="sk-text">
                  {meta.inputLabel}
                </label>
                <button type="button" className="link-btn" onClick={() => setText(meta.sample)}>
                  Voorbeeld invullen
                </button>
              </div>
              <textarea
                id="sk-text"
                rows={6}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder={meta.placeholder}
              />
              {task !== "research" && task !== "reviews" && (
                <label
                  className={`dropzone ${dragging ? "drag" : ""} ${file ? "has-file" : ""}`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragging(false);
                    pickFile(e.dataTransfer.files?.[0]);
                  }}
                >
                  <input type="file" accept={ACCEPT} onChange={(e) => pickFile(e.target.files?.[0])} />
                  <Upload />
                  {file ? (
                    <span>
                      <strong>{file.name}</strong> · {(file.size / 1024).toFixed(0)} KB{" "}
                      <button
                        type="button"
                        className="link-btn"
                        onClick={(e) => {
                          e.preventDefault();
                          setFile(null);
                        }}
                      >
                        verwijderen
                      </button>
                    </span>
                  ) : (
                    <span>
                      <strong>Sleep een bestand hierheen</strong> of klik om te kiezen · pdf, Word, Excel, e-mail, foto
                    </span>
                  )}
                </label>
              )}
              <p className="privacy-note">
                <Shield size={18} /> Gebruik bij voorkeur geanonimiseerde gegevens. Bestanden worden direct na het lezen
                verwijderd; demo-resultaten na 14 dagen.
              </p>
            </div>
          </div>

          <div className="studio-submit">
            {formError && <p className="form-msg error">{formError}</p>}
            <button className="btn btn-primary btn-lg" disabled={submitting}>
              {submitting
                ? "Starten…"
                : worker
                  ? `Geef ${worker} deze taak`
                  : skin === "noor"
                    ? "Werkbon indienen"
                    : "Laat de digitale medewerker aan de slag gaan"}{" "}
              <ArrowRight />
            </button>
            <span className="muted small">Gratis · geen account nodig · klaar in ± 1 minuut</span>
          </div>
        </form>
      ) : (
        <>
          <div className="run-head">
            <div className="run-who">
              {skin === "henk" ? (
                <Avatar p={persona} size={40} className="run-avatar" />
              ) : skin === "sanne" ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src="/sanne/sanne-face.webp" alt="Sanne" width={40} height={40} className={`run-avatar sanne-face ${phase}`} />
              ) : (
                <span className={`live-dot ${phase}`} />
              )}
              <strong>
                {worker ? `${worker} ` : ""}
                {phase === "running"
                  ? worker
                    ? "is aan het werk"
                    : "Aan het werk"
                  : phase === "done"
                    ? worker
                      ? "is klaar"
                      : "Klaar"
                    : "Gestopt"}
              </strong>{" "}
              <span className="muted">
                · {meta.label} voor {host(runSite)}
              </span>
            </div>
            <div className="run-meta">
              <span>
                <Clock /> {mmss(elapsed)}
              </span>
              <span className="progress">
                <span style={{ width: `${phase === "done" ? 100 : progress}%` }} />
              </span>
            </div>
          </div>

          <div className="run-grid">
            <div className="console card">
              <div className="console-bar">
                <i />
                <i />
                <i />
                <span>
                  {skin === "henk" ? `Chat met ${persona.name}` : CONSOLE_TITLE[skin]}
                  {skin === "noor" && runId ? ` #${runId.slice(0, 6).toUpperCase()}` : ""}
                </span>
              </div>
              <ol className="console-log" ref={logRef} aria-live="polite">
                {events.map((e) =>
                  skin === "henk" ? <ChatLine key={e.seq} e={e} name={persona.name} /> : <LogLine key={e.seq} e={e} />,
                )}
                {phase === "running" && (
                  <li className="ln ln-cursor">
                    <span className="ln-t">{mmss(elapsed)}</span>
                    <span className="cursor" />
                  </li>
                )}
              </ol>
            </div>

            <aside className="run-side">
              <div className="card side-steps">
                <h4>Stappenplan</h4>
                <ol>
                  {steps.map((s) => (
                    <li key={s.key} className={s.status}>
                      <span className="st-dot">{s.status === "done" ? <Check size={14} /> : null}</span>
                      <span>
                        {s.label}
                        {s.summary && <em>{s.summary}</em>}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>
              {sources.length > 0 && (
                <div className="card side-sources">
                  <h4>Bronnen gelezen</h4>
                  <ul>
                    {sources.map((s) => (
                      <li key={s.seq}>
                        <a href={String(s.data?.url ?? "#")} target="_blank" rel="noopener noreferrer nofollow">
                          <span>{s.message}</span>
                          <small>{host(String(s.data?.url ?? ""))}</small>
                        </a>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </aside>
          </div>

          {phase === "error" && (
            <div className="card run-error">
              <p>{runError || "Er ging iets mis."}</p>
              <button className="btn btn-outline" onClick={reset}>
                <Refresh /> Opnieuw proberen
              </button>
            </div>
          )}

          {result && (
            <div className="result card" ref={resultRef}>
              <div className="result-head">
                <div>
                  <span className="result-kind">{KIND_LABEL[result.kind]}</span>
                  <h3>{result.title}</h3>
                  <p className="muted small">Concept — zo levert een digitale medewerker het aan jou ter goedkeuring.</p>
                </div>
                <div className="result-actions">
                  <button className="btn btn-outline btn-sm" onClick={copyResult}>
                    {copied ? <Check /> : <Copy />} {copied ? "Gekopieerd" : "Kopiëren"}
                  </button>
                  <button className="btn btn-outline btn-sm" onClick={downloadResult}>
                    <Download /> Download
                  </button>
                </div>
              </div>
              <div className={`result-body kind-${result.kind}`}>
                <Markdown text={result.markdown} />
              </div>
            </div>
          )}

          {phase === "done" && (
            <>
              <div className="after-run">
                <RoiCalculator
                  title={roi ? `Wat levert “${roi.task_label.toLowerCase()}” je op?` : "Wat levert het je op?"}
                  subtitle={
                    roi
                      ? `Handmatig kost dit ± ${roi.manual_minutes} minuten — de digitale medewerker deed het in ${roi.agent_seconds} seconden. ${roi.explanation}`
                      : undefined
                  }
                  initial={roi ? { perMonth: roi.per_month, minutes: roi.manual_minutes, rate: roi.hourly_rate } : undefined}
                  onChange={setRoiValues}
                  showCta={false}
                />
                <div className="card hire-card">
                  <h3>
                    {worker ? `${worker} elke dag in je team?` : "Elke dag zo’n collega?"}{" "}
                    <span className="accent-text">Vanaf € 500 per maand.</span>
                  </h3>
                  <p>
                    We koppelen hem aan je mailbox, agenda of administratie. Jij houdt de controle: niets gaat de deur
                    uit zonder jouw akkoord.
                  </p>
                  <LeadForm compact runId={runId} roi={leadRoi} website={runSite} defaultInterest="medewerker" source="demo" />
                </div>
              </div>
              <div className="again">
                <button className="btn btn-outline" onClick={reset}>
                  <Refresh /> Nog een taak proberen
                </button>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}

function LogLine({ e }: { e: RunEvent }) {
  const t = <span className="ln-t">{mmss(e.t)}</span>;
  if (e.kind === "step" && e.data?.status === "start")
    return (
      <li className="ln ln-step">
        {t}
        <span>▸ {e.message}</span>
      </li>
    );
  if (e.kind === "step")
    return (
      <li className="ln ln-ok">
        {t}
        <span>✓ {e.message}</span>
      </li>
    );
  if (e.kind === "source")
    return (
      <li className="ln ln-source">
        {t}
        <span>
          ↗ Gelezen: {e.message}
          {e.data?.words ? <small> · {String(e.data.words)} woorden</small> : null}
        </span>
      </li>
    );
  const cls: Record<string, string> = {
    fact: "ln-fact",
    warn: "ln-warn",
    queue: "ln-warn",
    error: "ln-err",
    result: "ln-ok",
    done: "ln-done",
    roi: "ln-fact",
  };
  const prefix: Record<string, string> = { fact: "•", warn: "!", queue: "…", error: "✕", result: "★", done: "■", roi: "€" };
  const msg =
    e.kind === "result" ? `Resultaat opgeleverd: ${e.message}` : e.kind === "roi" ? "Besparing berekend" : e.kind === "done" ? "Taak afgerond" : e.message;
  return (
    <li className={`ln ${cls[e.kind] ?? ""}`}>
      {t}
      <span>
        {prefix[e.kind] ?? "·"} {msg}
      </span>
    </li>
  );
}

/** henk skin: the same events, told as a chat by the colleague doing the work. */
function ChatLine({ e, name }: { e: RunEvent; name: string }) {
  if (e.kind === "step" && e.data?.status === "start")
    return (
      <li className="chat-divider">
        <span>{e.message}</span>
      </li>
    );
  const text =
    e.kind === "step"
      ? `✓ ${e.message}`
      : e.kind === "source"
        ? `Ik lees nu: ${e.message}`
        : e.kind === "result"
          ? `Klaar! Hier is het: ${e.message}`
          : e.kind === "roi"
            ? "Ik heb ook uitgerekend wat dit je bespaart 👇"
            : e.kind === "done"
              ? `Taak afgerond — groetjes, ${name}`
              : e.message;
  const cls = { fact: "c-fact", warn: "c-warn", queue: "c-warn", error: "c-err", step: "c-ok", result: "c-ok", done: "c-ok", source: "c-src" } as Record<string, string>;
  return (
    <li className={`chat-msg ${cls[e.kind] ?? ""}`}>
      <span className="chat-bubble">{text}</span>
      <span className="chat-t">{mmss(e.t)}</span>
    </li>
  );
}
