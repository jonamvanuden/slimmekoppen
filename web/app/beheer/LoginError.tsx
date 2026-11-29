"use client";

import { useSearchParams } from "next/navigation";

export default function LoginError() {
  const sp = useSearchParams();
  return sp.get("fout") ? <p className="form-msg error">Onjuiste gebruikersnaam of wachtwoord.</p> : null;
}
