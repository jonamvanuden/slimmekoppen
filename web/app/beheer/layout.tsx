import type { Metadata } from "next";
import Link from "next/link";
import { logout, login } from "./actions";
import { configured, isAuthed } from "./auth";
import { Suspense } from "react";
import AdminNav from "./AdminNav";
import LoginError from "./LoginError";

export const metadata: Metadata = { title: "Beheer", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

export default async function BeheerLayout({ children }: { children: React.ReactNode }) {
  if (!(await isAuthed())) {
    return (
      <div className="container page narrow">
        <form action={login} className="card admin-login">
          <h1>Beheer</h1>
          {configured() ? (
            <p className="muted">Log in met ADMIN_USER en ADMIN_PASSWORD uit het .env-bestand op de server.</p>
          ) : (
            <p className="form-msg error">
              Nog geen login ingesteld: zet ADMIN_USER en ADMIN_PASSWORD (min. 8 tekens) in /srv/slimmekoppen/agent/.env en deploy opnieuw.
            </p>
          )}
          <label>
            Gebruikersnaam
            <input name="username" autoComplete="username" required />
          </label>
          <label>
            Wachtwoord
            <input type="password" name="password" autoComplete="current-password" required />
          </label>
          <Suspense>
            <LoginError />
          </Suspense>
          <button className="btn btn-primary">Inloggen</button>
          <Link href="/" className="muted small">
            ← Terug naar de site
          </Link>
        </form>
      </div>
    );
  }
  return (
    <div className="container page admin">
      <div className="admin-head">
        <AdminNav />
        <form action={logout}>
          <button className="btn btn-outline btn-sm">Uitloggen</button>
        </form>
      </div>
      {children}
    </div>
  );
}
