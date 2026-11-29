import { createHash, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";

export const COOKIE = "sk_admin";

// trim: a stray space or Windows line ending in .env must not make the login fail
const USER = () => (process.env.ADMIN_USER || "").trim();
const PASS = () => (process.env.ADMIN_PASSWORD || "").trim();

export const configured = () => USER().length > 0 && PASS().length >= 8;

export const sessionValue = () => createHash("sha256").update(`slimmekoppen|${USER()}|${PASS()}`).digest("hex");

export function same(a: string, b: string): boolean {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

export function credentialsOk(user: string, pass: string): boolean {
  // compare both, always, so timing does not reveal which one was wrong
  const u = same(user.trim(), USER());
  const p = same(pass, PASS());
  return configured() && u && p;
}

export async function isAuthed(): Promise<boolean> {
  if (!configured()) return false;
  return same((await cookies()).get(COOKIE)?.value ?? "", sessionValue());
}

/** Server-side call to the agent's admin API. */
export async function agent<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${process.env.AGENT_URL || "http://127.0.0.1:8010"}${path}`, {
    ...init,
    headers: { Authorization: `Bearer ${process.env.ADMIN_TOKEN}`, "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!r.ok) throw new Error(`Agent ${path} → ${r.status}`);
  return (path.endsWith(".csv") ? await r.text() : await r.json()) as T;
}
