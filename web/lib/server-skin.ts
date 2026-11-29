import { headers } from "next/headers";
import { DICTS, type Dict, type Lang } from "./i18n";
import { LANG_OF, skinFromHost, type Skin } from "./skin";

export async function getSkin(): Promise<Skin> {
  const h = await headers();
  return skinFromHost(h.get("x-forwarded-host") ?? h.get("host"));
}

export async function getLang(): Promise<Lang> {
  return LANG_OF[await getSkin()];
}

export async function getT(): Promise<Dict> {
  return DICTS[await getLang()];
}
