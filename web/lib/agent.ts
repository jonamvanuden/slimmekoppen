/** Client helpers for the Python agent service (served under /agent). */

export const AGENT = "/agent";

export type TaskKey = string;

export type DemoInfo = {
  id: string;
  icon: string;
  input: "none" | "optional" | "required";
  title: string;
  short: string;
  placeholder: string;
  steps: { key: string; label: string }[];
};

export type Recommendation = { id: string; score: number; title: string; pitch: string };

export type Quality = {
  ok: boolean;
  score: number;
  min_score: number;
  pages: number;
  words: number;
  blocked: string | null;
  checks: { key: string; ok: boolean; label: string }[];
};

export type SiteReview = {
  summary: string;
  good: string[];
  improvements: { point: string; why: string; example: string }[];
};

export type ProfileData = {
  profile: {
    bedrijfsnaam?: string;
    sector?: string;
    plaats?: string | null;
    omschrijving?: string;
    diensten?: string[];
    doelgroep?: string | null;
    toon?: string;
    contact?: { telefoon?: string | null; email?: string | null; adres?: string | null };
  };
  summary: string;
  pages: { url: string; title: string }[];
  recommendations: Recommendation[];
  quality?: Quality;
  review?: SiteReview;
};

export async function loadCatalog(lang: string): Promise<DemoInfo[]> {
  const r = await fetch(`${AGENT}/catalog?lang=${lang}`, { cache: "no-store" });
  if (!r.ok) throw new Error("catalog");
  return (await r.json()).demos;
}

export async function askAgent(kbId: string, question: string, history: { q: string; a: string }[], lang: string) {
  const r = await fetch(`${AGENT}/kb/${kbId}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history, lang }),
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.error || "Error");
  return body as { answer: string; sources: { n: number; url: string; title: string }[] };
}

export type RunEvent = {
  seq: number;
  t: number; // ms since start
  kind: "step" | "log" | "fact" | "source" | "warn" | "queue" | "result" | "roi" | "error" | "done";
  step: string | null;
  message: string;
  data?: Record<string, unknown>;
};

export type RunResult = {
  kind: "email" | "quote" | "extraction" | "report" | "reviews" | "opportunities" | "profile" | "quote_doc" | "agent" | "campaign" | "site_review";
  title: string;
  markdown: string;
  copy_text?: string;
  data?: unknown;
};

export type Roi = {
  task: TaskKey;
  task_label: string;
  manual_minutes: number;
  per_month: number;
  agent_seconds: number;
  explanation: string;
  hourly_rate: number;
};

export function utm(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const q = new URLSearchParams(window.location.search);
  const out: Record<string, string> = {};
  for (const k of ["source", "medium", "campaign", "content"]) {
    const v = q.get(`utm_${k}`);
    if (v) out[k] = v;
  }
  if (document.referrer && !document.referrer.includes(window.location.host)) out.ref = document.referrer.slice(0, 100);
  return out;
}

export async function startRun(input: {
  website: string;
  profileId?: string;
  task: TaskKey;
  text: string;
  file: File | null;
  skin?: string;
  lang?: string;
}): Promise<{ run_id: string; website: string }> {
  const fd = new FormData();
  fd.set("website", input.website);
  fd.set("task", input.task);
  fd.set("text", input.text);
  fd.set("utm", JSON.stringify({ ...utm(), ...(input.skin ? { skin: input.skin } : {}) }));
  if (input.file) fd.set("file", input.file);
  if (input.lang) fd.set("lang", input.lang);
  if (input.profileId) fd.set("profile_id", input.profileId);
  const res = await fetch(`${AGENT}/runs`, { method: "POST", body: fd });
  const body = await res.json().catch(() => ({}));
  if (!res.ok)
    throw new Error(
      body.error ||
        (input.lang === "de" ? "Die Demo konnte nicht gestartet werden. Bitte später erneut versuchen." : "De demo kon niet starten. Probeer het later nog eens."),
    );
  return body;
}

export async function sendLead(lead: Record<string, unknown>): Promise<void> {
  const res = await fetch(`${AGENT}/leads`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(lead),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok)
    throw new Error(
      body.error ||
        (lead.lang === "de" ? "Senden hat nicht geklappt. Schreiben Sie uns gern direkt eine E-Mail." : "Versturen lukte niet. Mail ons gerust direct."),
    );
}
