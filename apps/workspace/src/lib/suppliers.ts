/** Facts about suppliers in plain words (011). No page code, so it is easy to test. */

import type { SupplierFacts } from "./api.ts";

export function factLines(facts: SupplierFacts): { known: { text: string; good: boolean }[]; unknown: string[] } {
  const known: { text: string; good: boolean }[] = [];
  const unknown: string[] = [];
  const say = (missing: string, text: string | null, good = false) => {
    if (text === null) unknown.push(missing);
    else known.push({ text, good });
  };
  const { verified, years, score, count, response, on_time, ready_to_ship, delivery } = facts;
  say("verified or not", verified === null ? null : verified ? "Verified by the marketplace" : "Not verified", verified === true);
  say("years", years === null ? null : years === 0 ? "New there" : `${years} ${years === 1 ? "year" : "years"} there`);
  say("reviews", score === null || !count ? null : `${(score / 100).toFixed(1)} of 5 from ${count} ${count === 1 ? "review" : "reviews"}`);
  say("how often it answers", response === null ? null : `Answers ${response}%`);
  say("ready to ship or not", ready_to_ship === null ? null : ready_to_ship ? "Ready to ship" : "Made after you order", ready_to_ship === true);
  // Only some answers have these two, so their absence says nothing.
  if (on_time !== null) known.push({ text: `${on_time}% sent on time`, good: false });
  if (delivery) known.push({ text: delivery, good: false });
  return { known, unknown };
}
