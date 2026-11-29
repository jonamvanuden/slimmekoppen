"use client";

import { createContext, useContext } from "react";
import { DICTS } from "@/lib/i18n";
import { LANG_OF, type Skin } from "@/lib/skin";

const SkinContext = createContext<Skin>("default");

export function SkinProvider({ skin, children }: { skin: Skin; children: React.ReactNode }) {
  return <SkinContext.Provider value={skin}>{children}</SkinContext.Provider>;
}

export const useSkin = () => useContext(SkinContext);
export const useLang = () => LANG_OF[useContext(SkinContext)];
export const useT = () => DICTS[LANG_OF[useContext(SkinContext)]];
