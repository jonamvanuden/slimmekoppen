"use client";

import { createContext, useContext } from "react";
import type { Skin } from "@/lib/skin";

const SkinContext = createContext<Skin>("sanne");

export function SkinProvider({ skin, children }: { skin: Skin; children: React.ReactNode }) {
  return <SkinContext.Provider value={skin}>{children}</SkinContext.Provider>;
}

export const useSkin = () => useContext(SkinContext);
