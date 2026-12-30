/** What a product really costs, in plain words (011). No page code, so it is easy to test. */

import type { Costs, Loss } from "./api.ts";
import { money } from "./money.ts";

const and = (parts: string[]) => (parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`);

/** What has to be known before anybody can say what is earned. */
export function missingParts(costs: Costs): string[] {
  const missing: string[] = [];
  if (costs.piece === null) missing.push("what one piece costs you");
  if (costs.shipping === null) missing.push("shipping");
  // Also if the percentage is known, because it is counted from the other two.
  if (costs.customs === null) missing.push("customs");
  return missing;
}

/** The one line that every owner should read. */
export function earnLine(costs: Costs, currency: string): { text: string; look: "good" | "bad" | "open" } {
  const sum = (minor: number) => `${money(minor)} ${currency}`;
  if (costs.earned !== null)
    return costs.earned < 0
      ? { text: `You lose ${sum(-costs.earned)} on each piece`, look: "bad" }
      : { text: `You earn ${sum(costs.earned)} on each piece`, look: "good" };
  const missing = and(missingParts(costs));
  if (costs.at_least_lost !== null) return { text: `You lose at least ${sum(costs.at_least_lost)} on each piece. Not known yet: ${missing}`, look: "bad" };
  if (costs.piece === null) return { text: `What you earn is not known yet. Missing: ${missing}`, look: "open" };
  return { text: `You earn at most ${sum(costs.price_without_tax - costs.known)} on each piece. Not known yet: ${missing}`, look: "open" };
}

/** Each part, and never a zero for something that nobody knows. */
export function costRows(costs: Costs, currency: string): [string, string][] {
  const sum = (minor: number | null) => (minor === null ? "Not known" : minor === 0 ? "Nothing" : `${money(minor)} ${currency}`);
  const rows: [string, string][] = [
    ["One piece", sum(costs.piece)],
    ["Shipping", sum(costs.shipping)],
    ["Customs", sum(costs.customs)],
  ];
  if (costs.other > 0) rows.push(["Other costs", sum(costs.other)]);
  rows.push([costs.complete ? "Together" : "Together, at least", `${money(costs.known)} ${currency}`]);
  rows.push(["Your price", `${money(costs.price)} ${currency}`]);
  if (costs.price_without_tax !== costs.price) rows.push(["Your price without tax", `${money(costs.price_without_tax)} ${currency}`]);
  if (costs.first_order !== null) rows.push(["Smallest order, without shipping", `${money(costs.first_order)} ${currency}`]);
  return rows;
}

export function lossLine(loss: Loss): string {
  const each = loss.pieces === 1 ? "on each piece" : `on an order of ${loss.pieces} pieces`;
  return `${loss.name}: you lose ${loss.complete ? "" : "at least "}${money(loss.lost_minor)} ${loss.currency} ${each}`;
}

/** Names exactly what was read. The server refuses any other sum. */
export const agreedSum = (losses: Loss[]) => losses.reduce((sum, one) => sum + one.lost_minor, 0);
