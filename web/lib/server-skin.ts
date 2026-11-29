import { headers } from "next/headers";
import { skinFromHost, type Skin } from "./skin";

export async function getSkin(): Promise<Skin> {
  const h = await headers();
  return skinFromHost(h.get("x-forwarded-host") ?? h.get("host"));
}
