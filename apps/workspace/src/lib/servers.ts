/** What the operator types about servers (010), read into what the API wants. No page code, so it is easy to test. */

import { minor } from "./money.ts";

export type Size = { item_id: string; data_center_id: number; template_id: number };
export type Limits = {
  share: number | null; // percent of each plan payment
  tax: number | null;
  highest_price: number | null; // in cents, as is the next one
  highest_month: number | null;
  allowed: Size[] | null;
  most_places: number | null;
  grace_days: number;
};
type Typed = Record<"share" | "tax" | "highest_price" | "highest_month" | "most_places" | "grace_days", string>;
export type TypedSize = Record<keyof Size, string>;

const WHOLE: ["share" | "tax" | "most_places", string, number, number][] = [
  ["share", "The share", 1, 100],
  ["tax", "The tax", 0, 50],
  ["most_places", "The number of stores", 1, 50],
];

/** Empty means "not decided", and is never replaced by a number of ours. Returns a text if something makes no sense. */
export function readLimits(typed: Typed, sizes: TypedSize[]): Limits | string {
  const days = typed.grace_days.trim(); // never undecided, because owners are told a day
  if (!/^\d{1,2}$/.test(days) || Number(days) > 60) return "The number of days is a whole number from 0 to 60.";
  const found = { grace_days: Number(days), allowed: null } as Limits;
  for (const [name, label, least, most] of WHOLE) {
    const text = typed[name].trim();
    const value = /^\d{1,3}$/.test(text) ? Number(text) : NaN;
    if (text !== "" && !(value >= least && value <= most)) return `${label} is a whole number from ${least} to ${most}.`;
    found[name] = text === "" ? null : value;
  }
  for (const name of ["highest_price", "highest_month"] as const) {
    const text = typed[name].trim();
    const value = minor(text);
    if (text !== "" && !(value > 0 && value <= 10_000_000)) return "Type an amount in dollars, like 25 or 24.99.";
    found[name] = text === "" ? null : value;
  }
  if (found.highest_price && found.highest_month && found.highest_price > found.highest_month) return "One server may not cost more than a whole month.";
  const filled = sizes.filter((one) => Object.values(one).some((text) => text.trim() !== ""));
  for (const one of filled) {
    const numbers = [one.data_center_id, one.template_id].map((text) => text.trim());
    if (!/^[A-Za-z0-9._-]{1,120}$/.test(one.item_id.trim()) || !numbers.every((text) => /^[1-9]\d{0,8}$/.test(text)))
      return "Each allowed server needs its name and both numbers, as Hostinger writes them.";
  }
  if (filled.length > 0)
    found.allowed = filled.map((one) => ({ item_id: one.item_id.trim(), data_center_id: Number(one.data_center_id), template_id: Number(one.template_id) }));
  return found;
}
