/** English or Somali, for the pages that everybody must understand. The rest is in English. */

import { en, type Texts } from "../texts/en.ts";
import { so } from "../texts/so.ts";

export type Language = "en" | "so";
export type { Texts };

export const LANGUAGE_COOKIE = "language";
export const NAMES: Record<Language, string> = { en: "English", so: "Soomaali" };
const TEXTS: Record<Language, Texts> = { en, so };
const ONE_YEAR = 31_536_000;

export const textsFor = (language: Language): Texts => TEXTS[language];

/** Which languages are switched on. English always is. */
export const readLanguages = (setting: string | undefined): Language[] =>
  (setting ?? "").split(",").some((one) => one.trim() === "so") ? ["en", "so"] : ["en"];

/** What the person chose, or else what their device asks for first. */
export function pickLanguage(on: Language[], chosen: string | undefined, accepted: string | null): Language {
  const wanted = chosen ?? (accepted?.trim().toLowerCase().startsWith("so") ? "so" : "en");
  return on.find((one) => one === wanted) ?? "en";
}

export function rememberLanguage(language: Language) {
  const safe = window.location.protocol === "https:" ? "; secure" : "";
  document.cookie = `${LANGUAGE_COOKIE}=${language}; path=/; max-age=${ONE_YEAR}; samesite=lax${safe}`;
}

export const fill = (text: string, values: Record<string, string>) =>
  text.replace(/\{(\w+)\}/g, (all, name: string) => values[name] ?? all);

/** A day, such as "Jan 9, 2027" or "9 Jannaayo 2027". Written on the server, so that no browser differs. */
export function dayIn(language: Language, when: string) {
  const date = new Date(when);
  const month = TEXTS[language].months[date.getUTCMonth()];
  const [day, year] = [date.getUTCDate(), date.getUTCFullYear()];
  return language === "so" ? `${day} ${month} ${year}` : `${month} ${day}, ${year}`;
}

/** The server explains problems in English. Their codes lead to the Somali words. */
export function explain<T extends { code: string; message: string; next_action: string }>(t: Texts, error: T): T {
  const known = Object.keys(t.problems).length > 0 ? (t.problems[error.code] ?? t.problems.unexpected) : undefined;
  return known ? { ...error, message: known[0], next_action: known[1] } : error;
}

/** The name of AI work in a list of prices, with what else counts for it. */
export function workWithPrice(words: { each: string; withPictures: string }, kind: string, work: string): string {
  const shape = kind === "create_missing_images" ? words.each : kind === "build_store" ? words.withPictures : "{work}";
  return fill(shape, { work });
}
