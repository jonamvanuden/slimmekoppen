"use client";

import { useEffect, useRef, useState } from "react";
import { askAgent } from "@/lib/agent";
import { fmt } from "@/lib/i18n";
import { Bot, ArrowRight } from "./icons";
import Markdown from "./Markdown";
import { useLang, useT } from "./SkinProvider";

type Src = { n: number; url: string; title: string };
type Msg = { role: "bot" | "user"; text: string; sources?: Src[] };

export type AgentData = {
  kb_id: string;
  pages: number;
  chunks: number;
  greeting: string;
  suggestions: string[];
  first: { q: string; answer: string; sources: Src[] } | null;
};

/** The visitor's own website as a working chat assistant: answers only from the crawled knowledge base, with sources. */
export default function AgentChat({ data, company }: { data: AgentData; company: string }) {
  const t = useT();
  const lang = useLang();
  const [msgs, setMsgs] = useState<Msg[]>(() => {
    const m: Msg[] = [{ role: "bot", text: data.greeting }];
    if (data.first) m.push({ role: "user", text: data.first.q }, { role: "bot", text: data.first.answer, sources: data.first.sources });
    return m;
  });
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const logRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [msgs.length, busy]);

  const asked = new Set(msgs.filter((m) => m.role === "user").map((m) => m.text));

  async function send(question: string) {
    const text = question.trim();
    if (!text || busy) return;
    setErr("");
    setQ("");
    // history = previous question/answer pairs (skip the greeting)
    const history: { q: string; a: string }[] = [];
    for (let i = 1; i + 1 < msgs.length; i++)
      if (msgs[i].role === "user" && msgs[i + 1].role === "bot") history.push({ q: msgs[i].text, a: msgs[i + 1].text });
    setMsgs((m) => [...m, { role: "user", text }]);
    setBusy(true);
    try {
      const r = await askAgent(data.kb_id, text, history.slice(-4), lang);
      setMsgs((m) => [...m, { role: "bot", text: r.answer, sources: r.sources }]);
    } catch (e) {
      setErr((e as Error).message || t.ag_err);
      setMsgs((m) => m.slice(0, -1));
      setQ(text);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="agent-chat">
      <div className="agent-chat-head">
        <span className="agent-chat-ava">
          <Bot size={26} />
        </span>
        <div>
          <strong>{t.ag_title}</strong>
          <span className="muted small">{fmt(t.ag_sub, { chunks: data.chunks, pages: data.pages })}</span>
        </div>
      </div>
      <div className="agent-chat-log" ref={logRef} aria-live="polite">
        {msgs.map((m, i) => (
          <div key={i} className={`ac-msg ac-${m.role}`}>
            <span className="ac-who">{m.role === "bot" ? company : t.ag_you}</span>
            <div className="ac-bubble">
              {m.role === "bot" ? <Markdown text={m.text} /> : m.text}
              {m.sources && m.sources.length > 0 && (
                <div className="ac-src">
                  <span>{t.ag_sources}:</span>
                  {m.sources.map((s) => (
                    <a key={s.n} href={s.url} target="_blank" rel="noopener noreferrer nofollow">
                      [{s.n}] {s.title || s.url}
                    </a>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="ac-msg ac-pending">
            <span className="ac-who">{company}</span>
            <div className="ac-bubble ac-typing">
              <i />
              <i />
              <i /> <span className="muted small">{t.ag_thinking}</span>
            </div>
          </div>
        )}
      </div>
      {data.suggestions.filter((s) => !asked.has(s)).length > 0 && (
        <div className="ac-chips">
          {data.suggestions
            .filter((s) => !asked.has(s))
            .slice(0, 4)
            .map((s) => (
              <button key={s} type="button" className="ac-chip" disabled={busy} onClick={() => send(s)}>
                {s}
              </button>
            ))}
        </div>
      )}
      <form
        className="ac-form"
        onSubmit={(e) => {
          e.preventDefault();
          send(q);
        }}
      >
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t.ag_ph} maxLength={500} aria-label={t.ag_ph} />
        <button className="btn btn-primary" disabled={busy || !q.trim()}>
          {t.ag_send} <ArrowRight size={18} />
        </button>
      </form>
      {err && <p className="form-msg error">{err}</p>}
    </div>
  );
}
