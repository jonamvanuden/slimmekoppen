"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AGENT, startRun, type Roi, type RunEvent, type RunResult, type TaskKey } from "@/lib/agent";
import { fmt, type Dict } from "@/lib/i18n";
import { ACCEPT, docStep, taskByKey, tasksFor } from "@/lib/tasks";
import Avatar, { PERSONAS } from "./Avatar";
import LeadForm from "./LeadForm";
import { useLang, useSkin, useT } from "./SkinProvider";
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
  Target,
  Upload,
} from "./icons";

const TASK_ICONS: Record<TaskKey, (p: { size?: number }) => React.ReactElement> = {
  reviews: Star,
  opportunities: Target,
  inquiry: Chat,
  quote: Quote,
  document: FileScan,
  research: Radar,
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

const CONSOLE_TITLE = { sanne: "Sanne · live", henk: "Chat", noor: "Werkbon", felix: "Felix · live" } as const;
const FACE: Partial<Record<string, string>> = { sanne: "/sanne/sanne-face.webp", felix: "/felix/felix-face.webp" };

export default function DemoStudio() {
  const skin = useSkin();
  const lang = useLang();
  const t = useT();
  const [website, setWebsite] = useState("");
  const [task, setTask] = useState<TaskKey>("opportunities");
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

  const meta = taskByKey(task, lang);
  const persona = PERSONAS[task];
  /** Name of the colleague doing the work, for skins that have one. */
  const worker = skin === "henk" ? persona.name : skin === "sanne" ? "Sanne" : skin === "felix" ? "Felix" : null;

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
        setRunError(t.d_err_conn);
        setPhase("error");
      }
    };
  }, [t]);

  async function onStart(e: React.FormEvent) {
    e.preventDefault();
    setFormError("");
    if (!website.trim()) return setFormError(t.d_err_site);
    if (!meta.optionalInput && !text.trim() && !file)
      return setFormError(t.d_err_input);
    setSubmitting(true);
    try {
      const run = await startRun({ website, task, text, file, skin, lang });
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
    if (f.size > 8 * 1024 * 1024) return setFormError(t.d_err_size);
    setFormError("");
    setFile(f);
  }

  // ---------- derived view state
  const steps = useMemo(() => {
    const planned = [...meta.steps];
    if (file || events.some((e) => e.step === "document")) planned.splice(1, 0, docStep(lang));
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
  }, [events, meta, file, lang]);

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
                {t.d_website_q}
              </label>
              <div className="input-icon">
                <Globe />
                <input
                  id="sk-website"
                  value={website}
                  onChange={(e) => setWebsite(e.target.value)}
                  placeholder={t.d_website_ph}
                  inputMode="url"
                  autoComplete="url"
                  spellCheck={false}
                />
              </div>
              <p className="hint">{t.d_website_hint}</p>
            </div>
          </div>

          <div className="studio-step">
            <span className="step-num">2</span>
            <div className="step-body">
              <span className="step-title">{t.d_task_q}</span>
              <div className="task-grid" role="radiogroup" aria-label={t.d_task_aria}>
                {tasksFor(lang).map((tk) => {
                  const Icon = TASK_ICONS[tk.key];
                  return (
                    <button
                      type="button"
                      key={tk.key}
                      role="radio"
                      aria-checked={task === tk.key}
                      className={`task-tile ${task === tk.key ? "on" : ""}`}
                      onClick={() => setTask(tk.key)}
                    >
                      {skin === "henk" ? (
                        <Avatar p={PERSONAS[tk.key]} size={52} className="task-avatar" />
                      ) : (
                        <span className="task-icon">
                          <Icon size={24} />
                        </span>
                      )}
                      {tk.badge && <span className="task-badge">{tk.badge}</span>}
                      <span className="task-text">
                        {skin === "henk" && (
                          <small className="task-who">
                            {PERSONAS[tk.key].name} · {PERSONAS[tk.key].role}
                          </small>
                        )}
                        <strong>{tk.label}</strong>
                        <span>{tk.short}</span>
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
                  {t.d_sample}
                </button>
              </div>
              <textarea
                id="sk-text"
                rows={6}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder={meta.placeholder}
              />
              {task !== "research" && task !== "reviews" && task !== "opportunities" && (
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
                        {t.d_remove}
                      </button>
                    </span>
                  ) : (
                    <span>
                      <strong>{t.d_drop}</strong> {t.d_drop_rest}
                    </span>
                  )}
                </label>
              )}
              <p className="privacy-note">
                <Shield size={18} /> {t.d_privacy}
              </p>
            </div>
          </div>

          <div className="studio-submit">
            {formError && <p className="form-msg error">{formError}</p>}
            <button className="btn btn-primary btn-lg" disabled={submitting}>
              {submitting
                ? t.d_starting
                : worker
                  ? fmt(t.d_go_worker, { name: worker })
                  : skin === "noor"
                    ? t.d_go_noor
                    : t.d_go}{" "}
              <ArrowRight />
            </button>
            <span className="muted small">{t.d_free}</span>
          </div>
        </form>
      ) : (
        <>
          <div className="run-head">
            <div className="run-who">
              {skin === "henk" ? (
                <Avatar p={persona} size={40} className="run-avatar" />
              ) : FACE[skin] ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={FACE[skin]} alt={worker ?? ""} width={40} height={40} className={`run-avatar sanne-face ${phase}`} />
              ) : (
                <span className={`live-dot ${phase}`} />
              )}
              <strong>
                {phase === "running"
                  ? worker
                    ? fmt(t.r_working_worker, { name: worker })
                    : t.r_working
                  : phase === "done"
                    ? worker
                      ? fmt(t.r_done_worker, { name: worker })
                      : t.r_done
                    : t.r_stopped}
              </strong>{" "}
              <span className="muted">
                · {fmt(t.r_for, { task: meta.label, site: host(runSite) })}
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
                  {skin === "henk" ? fmt(t.r_chat_with, { name: persona.name }) : skin === "sanne" || skin === "felix" || skin === "noor" ? CONSOLE_TITLE[skin] : t.r_console}
                  {skin === "noor" && runId ? ` #${runId.slice(0, 6).toUpperCase()}` : ""}
                </span>
              </div>
              <ol className="console-log" ref={logRef} aria-live="polite">
                {events.map((e) =>
                  skin === "henk" ? <ChatLine key={e.seq} e={e} name={persona.name} t={t} /> : <LogLine key={e.seq} e={e} t={t} />,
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
                <h4>{t.r_steps}</h4>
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
                  <h4>{t.r_sources}</h4>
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
              <p>{runError || t.d_err_generic}</p>
              <button className="btn btn-outline" onClick={reset}>
                <Refresh /> {t.d_retry}
              </button>
            </div>
          )}

          {result && (
            <div className="result card" ref={resultRef}>
              <div className="result-head">
                <div>
                  <span className="result-kind">{t[`kind_${result.kind}` as keyof Dict]}</span>
                  <h3>{result.title}</h3>
                  <p className="muted small">{t.r_concept}</p>
                </div>
                <div className="result-actions">
                  <button className="btn btn-outline btn-sm" onClick={copyResult}>
                    {copied ? <Check /> : <Copy />} {copied ? t.r_copied : t.r_copy}
                  </button>
                  <button className="btn btn-outline btn-sm" onClick={downloadResult}>
                    <Download /> {t.r_download}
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
                  title={roi ? fmt(t.r_roi_title_task, { task: roi.task_label.toLowerCase() }) : t.r_roi_title}
                  subtitle={
                    roi ? fmt(t.r_roi_sub, { min: roi.manual_minutes, sec: roi.agent_seconds, expl: roi.explanation }) : undefined
                  }
                  initial={roi ? { perMonth: roi.per_month, minutes: roi.manual_minutes, rate: roi.hourly_rate } : undefined}
                  onChange={setRoiValues}
                  showCta={false}
                />
                <div className="card hire-card">
                  <h3>
                    {worker ? fmt(t.r_hire_worker, { name: worker }) : t.r_hire}{" "}
                    <span className="accent-text">{t.r_hire_price}</span>
                  </h3>
                  <p>{t.r_hire_text}</p>
                  <LeadForm compact runId={runId} roi={leadRoi} website={runSite} defaultInterest="medewerker" source="demo" />
                </div>
              </div>
              <div className="again">
                <button className="btn btn-outline" onClick={reset}>
                  <Refresh /> {t.r_again}
                </button>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}

function LogLine({ e, t }: { e: RunEvent; t: Dict }) {
  const stamp = <span className="ln-t">{mmss(e.t)}</span>;
  if (e.kind === "step" && e.data?.status === "start")
    return (
      <li className="ln ln-step">
        {stamp}
        <span>▸ {e.message}</span>
      </li>
    );
  if (e.kind === "step")
    return (
      <li className="ln ln-ok">
        {stamp}
        <span>✓ {e.message}</span>
      </li>
    );
  if (e.kind === "source")
    return (
      <li className="ln ln-source">
        {stamp}
        <span>
          ↗ {fmt(t.l_read, { msg: e.message })}
          {e.data?.words ? <small> · {String(e.data.words)} {t.l_words}</small> : null}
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
    e.kind === "result" ? fmt(t.l_result, { msg: e.message }) : e.kind === "roi" ? t.l_roi : e.kind === "done" ? t.l_done : e.message;
  return (
    <li className={`ln ${cls[e.kind] ?? ""}`}>
      {stamp}
      <span>
        {prefix[e.kind] ?? "·"} {msg}
      </span>
    </li>
  );
}

/** henk skin: the same events, told as a chat by the colleague doing the work. */
function ChatLine({ e, name, t }: { e: RunEvent; name: string; t: Dict }) {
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
        ? fmt(t.c_reading, { msg: e.message })
        : e.kind === "result"
          ? fmt(t.c_result, { msg: e.message })
          : e.kind === "roi"
            ? t.c_roi
            : e.kind === "done"
              ? fmt(t.c_done, { name })
              : e.message;
  const cls = { fact: "c-fact", warn: "c-warn", queue: "c-warn", error: "c-err", step: "c-ok", result: "c-ok", done: "c-ok", source: "c-src" } as Record<string, string>;
  return (
    <li className={`chat-msg ${cls[e.kind] ?? ""}`}>
      <span className="chat-bubble">{text}</span>
      <span className="chat-t">{mmss(e.t)}</span>
    </li>
  );
}
