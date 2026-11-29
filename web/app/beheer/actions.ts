"use server";

import { createHash, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

const COOKIE = "sk_admin";

const hash = (v: string) => createHash("sha256").update(`slimmekoppen:${v}`).digest("hex");

export async function isAuthed(): Promise<boolean> {
  const token = process.env.ADMIN_TOKEN;
  if (!token) return false;
  const got = (await cookies()).get(COOKIE)?.value ?? "";
  const want = hash(token);
  return got.length === want.length && timingSafeEqual(Buffer.from(got), Buffer.from(want));
}

export async function login(form: FormData): Promise<void> {
  const token = process.env.ADMIN_TOKEN ?? "";
  const given = String(form.get("password") ?? "");
  const ok =
    token.length > 0 && given.length === token.length && timingSafeEqual(Buffer.from(given), Buffer.from(token));
  if (!ok) {
    await new Promise((r) => setTimeout(r, 800)); // slow down guessing
    redirect("/beheer?fout=1");
  }
  (await cookies()).set(COOKIE, hash(token), {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/beheer",
    maxAge: 60 * 60 * 24 * 30,
  });
  redirect("/beheer");
}

export async function logout(): Promise<void> {
  (await cookies()).delete({ name: COOKIE, path: "/beheer" });
  redirect("/beheer");
}
