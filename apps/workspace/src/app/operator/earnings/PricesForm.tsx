"use client";

import { ask } from "@/lib/ask";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { cost } from "@/lib/money";
import { date } from "@/lib/texts";
import { WORKS } from "@/lib/works";

type List = Record<string, number>;
export type Prices = { now: List; next: { begins: string; credits: List } | null };

const CREDIT = 10_000; // a cent, in millionths of a dollar

/** The price of each kind of work. What changes, and what it would bring in, is asked once more. */
export function PricesForm({ prices, costs }: { prices: Prices; costs: List }) {
  const router = useRouter();
  const saved = prices.next?.credits ?? prices.now;
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const value = (kind: string) => typed[kind] ?? String(saved[kind]);
  const isPrice = (text: string) => /^\d{1,4}$/.test(text) && Number(text) <= 1000;

  async function save(event: FormEvent) {
    event.preventDefault();
    const credits = Object.fromEntries(Object.keys(prices.now).map((kind) => [kind, Number(value(kind))]));
    const changes = Object.entries(credits).filter(([kind, price]) => price !== saved[kind]);
    if (changes.length === 0) return;
    const lines = changes.map(([kind, price]) => `${WORKS[kind] ?? kind}: ${saved[kind]} becomes ${price}, which brings in ${cost(price * CREDIT)}`);
    if (!(await ask(`${lines.join("\n")}\n\nIs that right?`))) return;
    setBusy(true);
    const result = await callApi("PUT", "/operator/prices", { credits });
    setBusy(false);
    setError(result.ok ? null : result.error);
    if (!result.ok) return;
    setTyped({});
    router.refresh();
  }

  return (
    <form className="confirm" onSubmit={save}>
      {prices.next && <p className="notice">New prices begin on {date(prices.next.begins)}. The fields show them.</p>}
      {Object.keys(prices.now).map((kind) => {
        const text = value(kind);
        const average = costs[kind];
        return (
          <div key={kind}>
            <label htmlFor={`price-${kind}`}>{WORKS[kind] ?? kind}</label>
            <input
              id={`price-${kind}`}
              inputMode="numeric"
              autoComplete="off"
              maxLength={4}
              value={text}
              aria-invalid={!isPrice(text)}
              aria-describedby={`price-${kind}-hint`}
              onChange={(event) => setTyped({ ...typed, [kind]: event.target.value.trim() })}
            />
            <p id={`price-${kind}-hint`} className="hint">
              {isPrice(text) ? `Brings in ${cost(Number(text) * CREDIT)}.` : "A whole number from 0 to 1000."}
              {average !== undefined && ` It cost ${cost(average)} on average in this month.`}
              {prices.now[kind] !== saved[kind] && ` Now it is ${prices.now[kind]}.`}
            </p>
          </div>
        );
      })}
      {error && <Notice error={error} />}
      <div className="actions">
        <button type="submit" disabled={busy || !Object.keys(prices.now).every((kind) => isPrice(value(kind)))}>{busy ? "One moment…" : "Save my prices"}</button>
      </div>
    </form>
  );
}
