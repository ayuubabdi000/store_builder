/** What a plan brings, one short line for each thing, so that plans can be compared. */

import { fill, type Texts } from "./language.ts";

type Power = { reserved: number; reserved_room: "yes" | "not_yet" | null };

/** How much power a store has. No number of visitors, because there is no limit (015, FR-1419). */
export function powerOf(words: Texts["plan"]["power"], { reserved, reserved_room }: Power): string {
  if (reserved === 0) return words.shared;
  const text = reserved === 1 ? words.reserved : fill(words.reservedMany, { count: String(reserved) });
  return reserved_room === "not_yet" ? `${text}. ${words.notYet}` : text;
}

type Limits = { stores: number; online: number; ai?: number; searches?: number; pictures?: number };

/** `look` is the price of one change of the look. Without `credits`, the old limits for each month count. */
export function factsOf(words: Texts["plan"]["facts"], limits: Limits, credits: number | null, look?: number): string[] {
  const say = (text: string, count: number) => fill(text, { count: count.toLocaleString("en-US") });
  const looks = credits && look ? Math.floor(credits / look) : 0;
  return [
    say(limits.stores === 1 ? words.store : words.stores, limits.stores),
    say(limits.online === 1 ? words.oneOnline : words.online, limits.online),
    words.hosting,
    ...(credits === null
      ? [say(words.ai, limits.ai ?? 0), say(words.searches, limits.searches ?? 0), say(words.pictures, limits.pictures ?? 0)]
      : [say(words.credits, credits)]),
    ...(looks > 0 ? [say(looks === 1 ? words.look : words.looks, looks)] : []),
  ];
}
