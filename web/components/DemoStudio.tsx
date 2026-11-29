"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AGENT,
  loadCatalog,
  startRun,
  type DemoInfo,
  type ProfileData,
  type Roi,
  type RunEvent,
  type RunResult,
} from "@/lib/agent";
import { fmt, type Dict, type Lang } from "@/lib/i18n";
import { ACCEPT, tasksFor } from "@/lib/tasks";
import Avatar, { personaFor } from "./Avatar";
import AgentChat, { type AgentData } from "./AgentChat";
import LandingPreview, { type Landing } from "./LandingPreview";
import LeadForm from "./LeadForm";
import Markdown from "./Markdown";
import QuoteEditor, { type QuoteData } from "./QuoteEditor";
import RoiCalculator, { type RoiValues } from "./RoiCalculator";
import { useLang, useSkin, useT } from "./SkinProvider";
import {
  ArrowRight,
  Bot,
  Cart,
  Chat,
  Check,
  Clock,
  Coins,
  Compass,
  Copy,
  Download,
  FileScan,
  Gears,
  Globe,
  Handshake,
  Megaphone,
  Quote,
  Radar,
  Refresh,
  Shield,
  Star,
  Target,
  Upload,
} from "./icons";

type IconC = (p: { size?: number }) => React.ReactElement;
const ICONS: Record<string, IconC> = {
  coins: Coins,
  quote: Quote,
  radar: Radar,
  bot: Bot,
  handshake: Handshake,
  target: Target,
  cart: Cart,
  megaphone: Megaphone,
  compass: Compass,
  gears: Gears,
  star: Star,
  chat: Chat,
  file: FileScan,
};

/** Demos where an uploaded file makes sense (the others take text only). */
const FILE_OK = new Set(["document", "inquiry", "quote_factory"]);
/** Old task keys that still carry a sample text in lib/tasks. */
const SAMPLE_KEY: Record<string, string> = { quote_factory: "quote", inquiry: "inquiry", document: "document", reviews: "reviews" };

const PROFILE_STEPS: Record<Lang, { key: string; label: string }[]> = {
  nl: [
    { key: "intake", label: "Opdracht ontvangen" },
    { key: "company", label: "Bedrijf onderzoeken" },
    { key: "recommend", label: "Passende medewerkers kiezen" },
  ],
  de: [
    { key: "intake", label: "Auftrag erhalten" },
    { key: "company", label: "Unternehmen analysieren" },
    { key: "recommend", label: "Passende Mitarbeiter auswählen" },
  ],
};

const SHOW_FIRST = 6;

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

const CONSOLE_TITLE: Partial<Record<string, string>> = { sanne: "Sanne · live", henk: "Chat", noor: "Werkbon", felix: "Felix · live", stella: "Stella · live" };
const FACE: Partial<Record<string, string>> = { sanne: "/sanne/sanne-face.webp", felix: "/felix/felix-face.webp", stella: "/stella/stella-face.webp" };

// ------------------------------------------------------------------ one live run (profile or demo)

type RunState = {
  id: string;
  task: string;
  site: string;
  events: RunEvent[];
  result: RunResult | null;
  roi: Roi | null;
  error: string;
  status: "running" | "done" | "error";
  startedAt: number;
};

type StartArgs = Parameters<typeof startRun>[0];

function useRun(connLost: string) {
  const [run, setRun] = useState<RunState | null>(null);
  const esRef = useRef<EventSource | null>(null);
  useEffect(() => () => esRef.current?.close(), []);

  const start = useCallback(
    async (args: StartArgs) => {
      const r = await startRun(args); // throws a friendly message
      esRef.current?.close();
      const id = r.run_id;
      setRun({ id, task: args.task, site: r.website, events: [], result: null, roi: null, error: "", status: "running", startedAt: Date.now() });
      const es = new EventSource(`${AGENT}/runs/${id}/events`);
      esRef.current = es;
      let finished = false;
      const patch = (f: (p: RunState) => RunState) => setRun((p) => (p && p.id === id ? f(p) : p));
      es.onmessage = (msg) => {
        let e: RunEvent;
        try {
          e = JSON.parse(msg.data);
        } catch {
          return;
        }
        if (e.kind === "done" || e.kind === "error") {
          finished = true;
          es.close();
        }
        patch((p) => {
          if (p.events.some((x) => x.seq === e.seq)) return p;
          const n: RunState = { ...p, events: [...p.events, e] };
          if (e.kind === "result") n.result = (e.data?.result as RunResult) ?? null;
          if (e.kind === "roi") n.roi = (e.data?.roi as Roi) ?? null;
          if (e.kind === "done") n.status = "done";
          if (e.kind === "error") {
            n.status = "error";
            n.error = e.message;
          }
          return n;
        });
      };
      es.onerror = () => {
        // EventSource reconnects by itself (resuming via Last-Event-ID); only give up when it closed for good.
        if (!finished && es.readyState === EventSource.CLOSED) patch((p) => ({ ...p, status: "error", error: connLost }));
      };
      return r;
    },
    [connLost],
  );

  const clear = useCallback(() => {
    esRef.current?.close();
    setRun(null);
  }, []);

  return { run, start, clear };
}

// ------------------------------------------------------------------ the wizard

export default function DemoStudio() {
  const skin = useSkin();
  const lang = useLang();
  const t = useT();

  const [catalog, setCatalog] = useState<DemoInfo[] | null>(null);
  const [catalogError, setCatalogError] = useState(false);
  const [website, setWebsite] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [showPages, setShowPages] = useState(false);

  const [picked, setPicked] = useState<DemoInfo | null>(null); // waiting for input
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);

  const profileRun = useRun(t.d_err_conn);
  const demoRun = useRun(t.d_err_conn);
  const rootRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let alive = true;
    loadCatalog(lang)
      .then((c) => alive && setCatalog(c))
      .catch(() => alive && setCatalogError(true));
    return () => {
      alive = false;
    };
  }, [lang]);

  const pr = profileRun.run;
  const profile = pr?.result?.kind === "profile" ? (pr.result.data as ProfileData) : null;
  const company = (typeof profile?.profile.bedrijfsnaam === "string" && profile.profile.bedrijfsnaam) || (pr ? host(pr.site) : "");
  const rawServices: unknown = profile?.profile.diensten;
  const services = (Array.isArray(rawServices) ? rawServices : []).filter((d): d is string => typeof d === "string");
  const where = [profile?.profile.sector, profile?.profile.plaats].filter((x): x is string => typeof x === "string" && !!x && x !== "onbekend");

  /** Too little on the website: a scan with what's missing, and no demos. */
  const thin = !!profile && profile.quality?.ok === false;
  const stage: "site" | "profiling" | "review" | "pick" | "input" | "run" = demoRun.run
    ? "run"
    : picked
      ? "input"
      : profile && pr?.status === "done"
        ? thin
          ? "review"
          : "pick"
        : pr
          ? "profiling"
          : "site";
  const stepNo = stage === "site" || stage === "profiling" || stage === "review" ? 1 : stage === "run" ? 3 : 2;

  const scrollTop = () => requestAnimationFrame(() => rootRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));

  useEffect(() => {
    if (stage === "pick" || stage === "review") scrollTop();
  }, [stage]);

  /** Name of the colleague doing the work, for skins that have one. */
  const workerFor = (task: string) =>
    skin === "henk" ? personaFor(task).name : skin === "sanne" ? "Sanne" : skin === "felix" ? "Felix" : skin === "stella" ? "Stella" : null;

  // demos in the order step 1 recommended them
  const ranked = useMemo(() => {
    if (!catalog) return [];
    const recs = profile?.recommendations ?? [];
    const rank = new Map(recs.map((r, i) => [r.id, i]));
    return catalog
      .map((d) => ({ d, rec: recs.find((r) => r.id === d.id) }))
      .sort((a, b) => (rank.get(a.d.id) ?? 99) - (rank.get(b.d.id) ?? 99));
  }, [catalog, profile]);

  async function onAnalyze(e: React.FormEvent) {
    e.preventDefault();
    setFormError("");
    if (!website.trim()) return setFormError(t.d_err_site);
    setSubmitting(true);
    try {
      demoRun.clear();
      setPicked(null);
      await profileRun.start({ website, task: "profile", text: "", file: null, skin, lang });
      scrollTop();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  async function launch(demo: DemoInfo, withText = "", withFile: File | null = null) {
    if (!pr) return;
    setFormError("");
    setSubmitting(true);
    try {
      await demoRun.start({ website: pr.site, profileId: pr.id, task: demo.id, text: withText, file: withFile, skin, lang });
      setPicked(null);
      scrollTop();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  function choose(demo: DemoInfo, own = false) {
    setFormError("");
    if (demo.input === "required" || own) {
      setText("");
      setFile(null);
      setPicked(demo);
      scrollTop();
    } else void launch(demo);
  }

  function onStartInput(e: React.FormEvent) {
    e.preventDefault();
    if (!picked) return;
    if (picked.input === "required" && !text.trim() && !file) return setFormError(t.d_err_input);
    void launch(picked, text, file);
  }

  function pickFile(f: File | null | undefined) {
    if (!f) return;
    if (f.size > 8 * 1024 * 1024) return setFormError(t.d_err_size);
    setFormError("");
    setFile(f);
  }

  function otherDemo() {
    demoRun.clear();
    setPicked(null);
    setFormError("");
    scrollTop();
  }

  function otherCompany() {
    demoRun.clear();
    profileRun.clear();
    setPicked(null);
    setFormError("");
    setShowAll(false);
    scrollTop();
  }

  const sample = picked && SAMPLE_KEY[picked.id] ? tasksFor(lang).find((x) => x.key === SAMPLE_KEY[picked.id])?.sample : undefined;

  return (
    <div className="studio wizard" ref={rootRef}>
      <ol className="wiz-steps" aria-label="Demo">
        {[t.w_s1, t.w_s2, t.w_s3].map((label, i) => (
          <li key={label} className={i + 1 < stepNo || (stage === "review" && i === 0) ? "done" : i + 1 === stepNo && stage !== "review" ? "on" : ""}>
            <span className="wiz-num">{i + 1 < stepNo || (stage === "review" && i === 0) ? <Check size={14} /> : i + 1}</span>
            <span>{label}</span>
          </li>
        ))}
      </ol>

      {catalogError && <p className="form-msg error">{t.w_err_catalog}</p>}

      {/* ---------------- step 1: website */}
      {stage === "site" && (
        <form className="studio-form card wiz-site" onSubmit={onAnalyze}>
          <div className="step-body">
            <label className="step-title" htmlFor="sk-website">
              {t.d_website_q}
            </label>
            <div className="wiz-site-row">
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
              <button className="btn btn-primary btn-lg" disabled={submitting || !catalog}>
                {submitting
                  ? t.d_starting
                  : skin === "noor"
                    ? t.w_analyze_noor
                    : workerFor("profile")
                      ? fmt(t.w_analyze_worker, { name: workerFor("profile")! })
                      : t.w_analyze}{" "}
                <ArrowRight />
              </button>
            </div>
            <p className="hint">{t.w_analyze_hint}</p>
            {formError && <p className="form-msg error">{formError}</p>}
            <span className="muted small">{t.d_free}</span>
          </div>
        </form>
      )}

      {/* ---------------- step 1 running */}
      {stage === "profiling" && pr && (
        <>
          <RunView run={pr} planned={PROFILE_STEPS[lang]} label={t.w_profiling} worker={workerFor("profile")} task="profile" />
          {pr.status === "error" && (
            <div className="card run-error">
              <p>{pr.error || t.w_err_profile}</p>
              <button className="btn btn-outline" onClick={otherCompany}>
                <Refresh /> {t.d_retry}
              </button>
            </div>
          )}
        </>
      )}

      {/* ---------------- website too thin: scan + improvements, no next step */}
      {stage === "review" && profile && (
        <SiteReviewCard company={company} profile={profile} onRetry={otherCompany} />
      )}

      {/* ---------------- company profile (steps 2 and 3) */}
      {profile && pr && (stage === "pick" || stage === "input" || stage === "run") && (
        <div className={`card profile-card ${stage === "run" ? "compact" : ""}`}>
          <div className="pc-main">
            <span className="result-kind">{t.w_profile_label}</span>
            <h3>{company}</h3>
            <p className="pc-meta muted">
              {where.join(" · ")}
              {(profile.pages ?? []).length > 0 && (
                <>
                  {where.length > 0 && " · "}
                  {fmt(t.w_pages, { n: (profile.pages ?? []).length })}
                  {profile.quality ? ` · ${fmt(t.w_score, { n: profile.quality.score })}` : ""}{" "}
                  <button type="button" className="link-btn" onClick={() => setShowPages((v) => !v)}>
                    {t.w_show_pages}
                  </button>
                </>
              )}
            </p>
            {stage !== "run" && profile.summary && <p className="pc-summary">{profile.summary}</p>}
            {stage !== "run" && services.length > 0 && (
              <ul className="pc-chips">
                {services.slice(0, 8).map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            )}
            {showPages && (
              <ul className="pc-pages">
                {(profile.pages ?? []).map((p) => (
                  <li key={p.url}>
                    <a href={p.url} target="_blank" rel="noopener noreferrer nofollow">
                      {p.title || p.url}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="pc-actions">
            {stage !== "pick" && (
              <button type="button" className="btn btn-outline btn-sm pc-other-demo" onClick={otherDemo}>
                {stage === "input" ? t.w_back : t.w_other_demo}
              </button>
            )}
            <button type="button" className="link-btn pc-other-company" onClick={otherCompany}>
              <Refresh size={15} /> {t.w_other_company}
            </button>
          </div>
        </div>
      )}

      {/* ---------------- step 2: pick a demo */}
      {stage === "pick" && (
        <div className="wiz-pick">
          <div className="wiz-pick-head">
            <h3>{workerFor("profile") ? fmt(t.w_pick_title_worker, { name: workerFor("profile")!, company }) : fmt(t.w_pick_title, { company })}</h3>
            <p className="muted">{t.w_pick_sub}</p>
          </div>
          {formError && <p className="form-msg error">{formError}</p>}
          <div className="demo-grid">
            {(showAll ? ranked : ranked.slice(0, SHOW_FIRST)).map(({ d, rec }, i) => {
              const Icon = ICONS[d.icon] ?? Bot;
              const persona = personaFor(d.id);
              const title = rec?.title || d.title;
              return (
                <div key={d.id} className={`demo-card ${i < 3 ? "top" : ""}`} data-demo={d.id}>
                  {i < 3 && <span className="task-badge">{t.w_top}</span>}
                  <button type="button" className="demo-main" disabled={submitting} onClick={() => choose(d)}>
                    {skin === "henk" ? (
                      <Avatar p={persona} size={48} className="task-avatar" />
                    ) : (
                      <span className="task-icon">
                        <Icon size={24} />
                      </span>
                    )}
                    <span className="task-text">
                      {skin === "henk" ? (
                        <small className="task-who">
                          {persona.name} · {persona.role}
                        </small>
                      ) : (
                        title !== d.title && <small className="task-who">{d.title}</small>
                      )}
                      <strong>{title}</strong>
                      <span>{rec?.pitch || d.short}</span>
                    </span>
                  </button>
                  <div className="demo-foot">
                    <span className={`demo-input in-${d.input}`}>
                      {d.input === "required" ? t.w_required : d.input === "optional" ? t.w_optional : t.w_oneclick}
                    </span>
                    {d.input === "optional" && (
                      <button type="button" className="link-btn" disabled={submitting} onClick={() => choose(d, true)}>
                        {t.w_own_text}
                      </button>
                    )}
                    <button type="button" className="demo-go" disabled={submitting} onClick={() => choose(d)} aria-label={title}>
                      <ArrowRight size={18} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
          {ranked.length > SHOW_FIRST && (
            <div className="again">
              <button type="button" className="btn btn-outline wiz-show-all" onClick={() => setShowAll((v) => !v)}>
                {showAll ? t.w_less : fmt(t.w_more, { n: ranked.length })}
              </button>
            </div>
          )}
        </div>
      )}

      {/* ---------------- step 2b: input, only when the demo needs it (or the visitor asked) */}
      {stage === "input" && picked && (
        <form className="studio-form card wiz-input" onSubmit={onStartInput}>
          <div className="step-body">
            <span className="result-kind">{picked.title}</span>
            <div className="step-title-row">
              <label className="step-title" htmlFor="sk-text">
                {picked.input === "required" ? t.w_input_req : t.w_input_opt}
              </label>
              {sample && (
                <button type="button" className="link-btn" onClick={() => setText(sample)}>
                  {t.d_sample}
                </button>
              )}
            </div>
            {picked.input !== "required" && <p className="hint">{t.w_input_opt_hint}</p>}
            <textarea id="sk-text" rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder={picked.placeholder} />
            {FILE_OK.has(picked.id) && (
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
          <div className="studio-submit">
            {formError && <p className="form-msg error">{formError}</p>}
            <button className="btn btn-primary btn-lg" disabled={submitting}>
              {submitting
                ? t.d_starting
                : workerFor(picked.id)
                  ? fmt(t.d_go_worker, { name: workerFor(picked.id)! })
                  : skin === "noor"
                    ? t.d_go_noor
                    : t.d_go}{" "}
              <ArrowRight />
            </button>
          </div>
        </form>
      )}

      {/* ---------------- step 3: the demo run */}
      {stage === "run" && demoRun.run && (
        <DemoRun
          run={demoRun.run}
          demo={catalog?.find((d) => d.id === demoRun.run!.task)}
          company={company}
          worker={workerFor(demoRun.run.task)}
          onOther={otherDemo}
        />
      )}
    </div>
  );
}

// ------------------------------------------------------------------ website scan (too little to work with)

function SiteReviewCard({ company, profile, onRetry }: { company: string; profile: ProfileData; onRetry: () => void }) {
  const t = useT();
  const q = profile.quality!;
  const r = profile.review ?? { summary: profile.summary, good: [], improvements: [] };
  return (
    <div className="card site-review">
      <div className="sr-head">
        <div>
          <span className="result-kind">{t.sr_label}</span>
          <h3>{company}</h3>
          <p className="muted small">
            {fmt(t.sr_read, { pages: q.pages, words: q.words })}
            {q.blocked ? ` · ${fmt(t.sr_blocked, { code: q.blocked })}` : ""}
          </p>
        </div>
        <div className="sr-score" aria-label={`${t.sr_score} ${q.score}/100`}>
          <strong>{q.score}</strong>
          <span>/100</span>
          <small>{t.sr_score}</small>
        </div>
      </div>
      <p className="sr-verdict">{t.sr_verdict}</p>
      {r.summary && <p>{r.summary}</p>}
      <div className="sr-grid">
        <div>
          <h4>{t.sr_missing}</h4>
          <ol className="sr-improvements">
            {r.improvements.map((x, i) => (
              <li key={i}>
                <strong>{x.point}</strong>
                {x.why && <span>{x.why}</span>}
                {x.example && (
                  <em>
                    {t.sr_example}: {x.example}
                  </em>
                )}
              </li>
            ))}
          </ol>
        </div>
        <div>
          <h4>{t.sr_checks}</h4>
          <ul className="sr-checks">
            {q.checks.map((c) => (
              <li key={c.key} className={c.ok ? "ok" : "no"}>
                <span aria-hidden>{c.ok ? "✓" : "✗"}</span> {c.label}
              </li>
            ))}
          </ul>
          {r.good.length > 0 && (
            <>
              <h4>{t.sr_good}</h4>
              <ul className="sr-good">
                {r.good.map((g) => (
                  <li key={g}>{g}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      </div>
      <p className="muted small">{t.sr_after}</p>
      <button type="button" className="link-btn pc-other-company" onClick={onRetry}>
        <Refresh size={15} /> {t.sr_retry}
      </button>
    </div>
  );
}

// ------------------------------------------------------------------ step 3: run + result + what it's worth

function DemoRun({
  run,
  demo,
  company,
  worker,
  onOther,
}: {
  run: RunState;
  demo: DemoInfo | undefined;
  company: string;
  worker: string | null;
  onOther: () => void;
}) {
  const t = useT();
  const [copied, setCopied] = useState(false);
  const [roiValues, setRoiValues] = useState<RoiValues | null>(null);
  const resultRef = useRef<HTMLDivElement | null>(null);
  const result = run.result;
  const roi = run.roi;

  useEffect(() => {
    if (run.status === "done") resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [run.status]);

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
            task: run.task,
            per_month: roiValues.perMonth,
            minutes: roiValues.minutes,
            rate: roiValues.rate,
            hours_saved: Math.round(roiValues.hoursSaved),
            net_per_month: Math.round(roiValues.net),
          }
        : undefined,
    [roiValues, run.task],
  );

  const data = (result?.data ?? {}) as Record<string, unknown>;

  return (
    <>
      <RunView
        run={run}
        planned={demo?.steps ?? []}
        label={demo?.title ?? run.task}
        worker={worker}
        task={run.task}
      />

      {run.status === "error" && (
        <div className="card run-error">
          <p>{run.error || t.d_err_generic}</p>
          <button className="btn btn-outline" onClick={onOther}>
            <Refresh /> {t.w_other_demo}
          </button>
        </div>
      )}

      {result && (
        <div className="result card" ref={resultRef}>
          <div className="result-head">
            <div>
              <span className="result-kind">{t[`kind_${result.kind}` as keyof Dict]}</span>
              <h3>{result.title}</h3>
              {result.kind !== "agent" && <p className="muted small">{t.r_concept}</p>}
            </div>
            {result.kind !== "agent" && (
              <div className="result-actions">
                <button className="btn btn-outline btn-sm" onClick={copyResult}>
                  {copied ? <Check /> : <Copy />} {copied ? t.r_copied : t.r_copy}
                </button>
                <button className="btn btn-outline btn-sm" onClick={downloadResult}>
                  <Download /> {t.r_download}
                </button>
              </div>
            )}
          </div>
          <div className={`result-body kind-${result.kind}`}>
            {result.kind === "agent" && data.kb_id ? (
              <AgentChat data={data as unknown as AgentData} company={company} />
            ) : result.kind === "quote_doc" && Array.isArray(data.lines) ? (
              <QuoteEditor data={data as unknown as QuoteData} />
            ) : (
              <>
                {result.kind === "campaign" && data.landing ? (
                  <LandingPreview lp={data.landing as Landing} company={company} site={run.site} />
                ) : null}
                <Markdown text={result.markdown} />
              </>
            )}
          </div>
        </div>
      )}

      {run.status === "done" && (
        <>
          <div className="after-run">
            <RoiCalculator
              title={roi ? fmt(t.r_roi_title_task, { task: roi.task_label.toLowerCase() }) : t.r_roi_title}
              subtitle={roi ? fmt(t.r_roi_sub, { min: roi.manual_minutes, sec: roi.agent_seconds, expl: roi.explanation }) : undefined}
              initial={roi ? { perMonth: roi.per_month, minutes: roi.manual_minutes, rate: roi.hourly_rate } : undefined}
              onChange={setRoiValues}
              showCta={false}
            />
            <div className="card hire-card">
              <h3>
                {worker ? fmt(t.r_hire_worker, { name: worker }) : t.r_hire} <span className="accent-text">{t.r_hire_price}</span>
              </h3>
              <p>{t.r_hire_text}</p>
              <LeadForm compact runId={run.id} roi={leadRoi} website={run.site} defaultInterest="medewerker" source="demo" />
            </div>
          </div>
          <div className="again">
            <button className="btn btn-outline" onClick={onOther}>
              <Refresh /> {t.w_other_demo}
            </button>
          </div>
        </>
      )}
    </>
  );
}

// ------------------------------------------------------------------ live console + plan

function RunView({
  run,
  planned,
  label,
  worker,
  task,
}: {
  run: RunState;
  planned: { key: string; label: string }[];
  label: string;
  worker: string | null;
  task: string;
}) {
  const skin = useSkin();
  const t = useT();
  const [now, setNow] = useState(() => Date.now());
  const logRef = useRef<HTMLOListElement | null>(null);
  const persona = personaFor(task);
  const phase = run.status;

  useEffect(() => {
    if (phase !== "running") return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [phase]);

  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [run.events.length]);

  const steps = useMemo(() => {
    const plan = [...planned];
    const started = new Map<string, string>();
    const done = new Map<string, string>();
    for (const e of run.events) {
      if (e.kind !== "step" || !e.step) continue;
      if (!plan.some((s) => s.key === e.step)) plan.splice(Math.max(plan.length - 1, 0), 0, { key: e.step, label: e.message });
      if (e.data?.status === "start") {
        started.set(e.step, e.message);
        done.delete(e.step); // a revision restarts a step
      } else done.set(e.step, e.message);
    }
    return plan.map((s) => ({
      ...s,
      label: started.get(s.key) ?? s.label,
      summary: done.get(s.key),
      status: done.has(s.key) ? "done" : started.has(s.key) ? "active" : "todo",
    }));
  }, [run.events, planned]);

  const sources = run.events.filter((e) => e.kind === "source");
  // "Nog bezig … (14 s)" heartbeats: show only the latest of a row, so the line ticks instead of piling up
  const shown = run.events.filter((e, i, all) => !(e.data?.beat && all[i + 1]?.data?.beat));
  const lastT = run.events.length ? run.events[run.events.length - 1].t : 0;
  const elapsed = phase === "running" ? now - run.startedAt : lastT;
  const progress = steps.length ? Math.round((steps.filter((s) => s.status === "done").length / steps.length) * 100) : 0;

  return (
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
          <span className="muted">· {fmt(t.r_for, { task: label, site: host(run.site) })}</span>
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
              {skin === "henk" ? fmt(t.r_chat_with, { name: persona.name }) : CONSOLE_TITLE[skin] ?? t.r_console}
              {skin === "noor" ? ` #${run.id.slice(0, 6).toUpperCase()}` : ""}
            </span>
          </div>
          <ol className="console-log" ref={logRef} aria-live="polite">
            {shown.map((e) =>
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
    </>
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
    <li className={`ln ${cls[e.kind] ?? ""} ${e.data?.beat ? "ln-beat" : ""}`}>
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
  const cls = { fact: "c-fact", warn: "c-warn", queue: "c-warn", error: "c-err", step: "c-ok", result: "c-ok", done: "c-ok", source: "c-src" } as Record<
    string,
    string
  >;
  return (
    <li className={`chat-msg ${cls[e.kind] ?? ""}`}>
      <span className="chat-bubble">{text}</span>
      <span className="chat-t">{mmss(e.t)}</span>
    </li>
  );
}
