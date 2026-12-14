// UI text lookup. To add a language: create <code>.ts with every key of en.ts, add it to `dict` and to Lang.
import { en, type Key } from "./en";
import { id } from "./id";

const dict = { en, id };

export type Lang = "en" | "id";
export type { Key };

export function t(lang: Lang, key: Key, vars: Record<string, string | number> = {}) {
  return (dict[lang]?.[key] ?? en[key] ?? key).replace(/\{(\w+)\}/g, (_, v) => String(vars[v] ?? ""));
}
