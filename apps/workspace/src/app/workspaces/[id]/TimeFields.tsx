"use client";

import { useState } from "react";
import type { ApiError, DiscountTime } from "@/lib/api";
import { minor, money } from "@/lib/money";

const DAY = 24 * 60 * 60 * 1000;

/** A date for the field of the browser, on this device's clock. */
const field = (moment: number) => {
  const at = new Date(moment);
  return `${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, "0")}-${String(at.getDate()).padStart(2, "0")}`;
};

/** A problem that was found before anything was sent. */
export const fromMoment = (message: string): ApiError => ({ code: "", message, next_action: "", work_saved: true });

/** How much, and from which day to which. The last day counts whole. */
export function TimeFields({ id, currency, first }: { id: string; currency: string; first?: DiscountTime | null }) {
  const [kind, setKind] = useState(first?.kind ?? "percent");
  const [today] = useState(() => Date.now());
  const value = first ? (first.kind === "percent" ? String(first.value) : money(first.value)) : "";
  return (
    <>
      <label htmlFor={`${id}-kind`}>Kind of discount</label>
      <select id={`${id}-kind`} name="kind" value={kind} onChange={(event) => setKind(event.target.value as "percent" | "sum")}>
        <option value="percent">Percent</option>
        <option value="sum">A sum</option>
      </select>
      <label htmlFor={`${id}-value`}>{kind === "percent" ? "Percent off (1 to 90)" : `How much off (${currency})`}</label>
      <input id={`${id}-value`} name="value" inputMode="decimal" required defaultValue={value} autoComplete="off" />
      <label htmlFor={`${id}-begins`}>First day</label>
      <input id={`${id}-begins`} name="begins" type="date" required defaultValue={field(first ? Date.parse(first.begins) : today)} />
      <label htmlFor={`${id}-ends`}>Last day</label>
      <input id={`${id}-ends`} name="ends" type="date" required defaultValue={field(first ? Date.parse(first.ends) - 1 : today + 7 * DAY)} />
    </>
  );
}

/** What was typed, or what is wrong with it. */
export function timeFrom(data: FormData): DiscountTime | string {
  const kind = data.get("kind") === "sum" ? "sum" : "percent";
  const typed = String(data.get("value")).trim();
  const value = kind === "sum" ? minor(typed) : /^\d{1,2}$/.test(typed) ? Number(typed) : NaN;
  if (Number.isNaN(value) || value < 1 || (kind === "percent" && value > 90))
    return kind === "sum" ? "Write the sum like 2.50." : "Write a whole number from 1 to 90.";
  const begins = new Date(`${data.get("begins")}T00:00:00`);
  const last = new Date(`${data.get("ends")}T00:00:00`);
  const ends = new Date(last.getFullYear(), last.getMonth(), last.getDate() + 1);
  if (Number.isNaN(begins.getTime()) || Number.isNaN(ends.getTime())) return "Choose both days.";
  if (ends <= begins) return "The last day must not be before the first one.";
  if (ends.getTime() <= Date.now()) return "The last day is over already.";
  return { kind, value, begins: begins.toISOString(), ends: ends.toISOString() };
}
