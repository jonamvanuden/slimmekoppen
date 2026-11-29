"use server";

import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { agent, COOKIE, credentialsOk, isAuthed, sessionValue } from "./auth";

export async function login(form: FormData): Promise<void> {
  const ok = credentialsOk(String(form.get("username") ?? ""), String(form.get("password") ?? ""));
  if (!ok) {
    await new Promise((r) => setTimeout(r, 900)); // slow down guessing
    redirect("/beheer?fout=1");
  }
  (await cookies()).set(COOKIE, sessionValue(), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/beheer",
    maxAge: 60 * 60 * 24 * 14,
  });
  redirect("/beheer");
}

export async function logout(): Promise<void> {
  (await cookies()).delete({ name: COOKIE, path: "/beheer" });
  redirect("/beheer");
}

export async function updateLead(form: FormData): Promise<void> {
  if (!(await isAuthed())) redirect("/beheer");
  const id = Number(form.get("id"));
  await agent(`/admin/leads/${id}`, {
    method: "POST",
    body: JSON.stringify({ status: form.get("status") || null, note: form.get("note") ?? null }),
  });
  revalidatePath("/beheer/aanvragen");
}
