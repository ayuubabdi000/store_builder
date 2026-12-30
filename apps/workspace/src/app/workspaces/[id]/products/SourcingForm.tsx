"use client";

import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { RatesNote } from "@/components/RatesNote";
import { callApi, type ApiError, type Sourcing } from "@/lib/api";
import { money } from "@/lib/money";
import { fromMoment } from "../TimeFields";
import { amountOf, wholeOf } from "./CostForm";

type Props = { path: string; currency: string; first: Sourcing; /** Shows the products with the new sums. */ refresh: () => Promise<void> };

/** The owner's numbers for the whole store. All products follow, except those with their own. */
export function SourcingForm({ path, currency, first, refresh }: Props) {
  const [said, setSaid] = useState(first);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [nothing] = useState(first.kilo_minor === null && first.customs === null && first.margin === null);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(false);
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const kilo = amountOf(text("kilo"));
    const customs = wholeOf(text("customs"));
    const margin = wholeOf(text("margin"));
    if (Number.isNaN(kilo)) return setError(fromMoment("Write the price for one kilo like 8.50, 0 if it is free, or nothing."));
    if (Number.isNaN(customs) || (customs ?? 0) > 200) return setError(fromMoment("Write customs as a whole number from 0 to 200, or nothing."));
    if (Number.isNaN(margin) || margin === 0 || (margin ?? 1) > 90) return setError(fromMoment("Write what you want to keep as a whole number from 1 to 90, or nothing."));
    setBusy(true);
    const result = await callApi<Sourcing>("PUT", `${path}/sourcing`, {
      kilo_minor: kilo,
      kilo_currency: kilo === null ? null : text("kilo-currency"),
      customs,
      margin,
      revision: said.revision,
    });
    if (result.ok) {
      setSaid(result.data);
      await refresh();
    }
    setBusy(false);
    setError(result.ok ? null : result.error);
    setSaved(result.ok);
  }

  return (
    <details className="card">
      <summary>
        Shipping, customs, and what you want to keep {nothing && !saved && <span className="tag">Not filled in yet</span>}
      </summary>
      <form className="confirm" onSubmit={save}>
        <p>
          Say it once, and see for each product what you really earn. Only you see these numbers. Leave empty what you do not know, and write 0 only if it is
          free.
        </p>
        {error && <Notice error={error} />}
        <label htmlFor="kilo">Shipping for one kilo</label>
        <input id="kilo" name="kilo" inputMode="decimal" autoComplete="off" defaultValue={said.kilo_minor === null ? "" : money(said.kilo_minor)} aria-describedby="kilo-hint" />
        <p id="kilo-hint" className="hint">From the supplier to you. Your forwarder can tell you.</p>
        <label htmlFor="kilo-currency">Currency of this price</label>
        <select id="kilo-currency" name="kilo-currency" defaultValue={said.kilo_currency ?? currency}>
          {said.currencies.map((one) => <option key={one}>{one}</option>)}
        </select>
        <label htmlFor="customs">Customs, in percent</label>
        <input id="customs" name="customs" inputMode="numeric" autoComplete="off" defaultValue={said.customs ?? ""} aria-describedby="customs-hint" />
        <p id="customs-hint" className="hint">Counted from the supplier’s price and the shipping together. This is your own number, and not advice about customs.</p>
        <label htmlFor="margin">What you want to keep of each price, in percent</label>
        <input id="margin" name="margin" inputMode="numeric" autoComplete="off" defaultValue={said.margin ?? ""} aria-describedby="margin-hint" />
        <p id="margin-hint" className="hint">
          For suggested prices. Empty means 3 times the supplier’s price, but never less than what it costs you. Prices that you have already do not change.
        </p>
        <RatesNote day={said.rates_day} />
        <div className="actions">
          <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
          <span role="status" className="hint">{saved ? "Saved. All sums below are new." : ""}</span>
        </div>
      </form>
    </details>
  );
}
