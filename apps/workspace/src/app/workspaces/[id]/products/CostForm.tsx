"use client";

import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { RatesNote } from "@/components/RatesNote";
import type { ApiError, Costs, Product } from "@/lib/api";
import { costRows, earnLine } from "@/lib/costs";
import { minor, money } from "@/lib/money";
import { fromMoment } from "../TimeFields";

type Props = {
  product: Product;
  costs: Costs;
  currencies: string[];
  busy: boolean;
  act: (method: string, path: string, body?: unknown) => Promise<ApiError | null>;
};

/** Reads an amount that may be left empty. NaN if it cannot be read. */
export const amountOf = (text: string) => (text === "" ? null : minor(text));
export const wholeOf = (text: string) => (text === "" ? null : /^\d{1,7}$/.test(text) ? Number(text) : NaN);

/** What one product costs its owner, and what is left. Their own numbers come before all others. */
export function CostForm({ product, costs, currencies, busy, act }: Props) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const { currency } = product;
  const { given } = costs;
  const line = earnLine(costs, currency);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const [own, shipping, other] = ["own", "shipping", "other"].map((name) => amountOf(text(name)));
    const [customs, weight] = ["customs", "weight"].map((name) => wholeOf(text(name)));
    if ([own, shipping, other].some(Number.isNaN)) return setError(fromMoment("Write sums like 2.50, 0 if it is free, or nothing."));
    if (Number.isNaN(customs) || (customs ?? 0) > 200) return setError(fromMoment("Write customs as a whole number from 0 to 200, or nothing."));
    if (Number.isNaN(weight) || weight === 0 || (weight ?? 1) > 1_000_000) return setError(fromMoment("Write the weight in whole grams, or nothing."));
    const failed = await act("PUT", `/products/${product.id}/costs`, {
      own_minor: own,
      own_currency: own === null ? null : text("own-currency"),
      shipping_minor: shipping,
      shipping_currency: shipping === null ? null : text("shipping-currency"),
      customs,
      other_minor: other,
      weight_grams: weight,
    });
    setError(failed);
    if (!failed) setOpen(false);
  }

  const id = (name: string) => `${product.id}-${name}`;
  const typed = (value: number | null) => (value === null ? "" : money(value));
  const currencyOf = (name: string, label: string, first: string | null) => (
    <>
      <label htmlFor={id(name)}>{label}</label>
      <select id={id(name)} name={name} defaultValue={first ?? currency}>
        {currencies.map((one) => <option key={one}>{one}</option>)}
      </select>
    </>
  );

  return (
    <>
      <p className={line.look === "bad" ? "problem" : "hint"}>{line.look === "good" ? <strong>{line.text}</strong> : line.text}</p>
      {!open ? (
        <div className="actions">
          <button type="button" className="quiet" disabled={busy} onClick={() => setOpen(true)}>
            Costs<span className="hidden-label"> of {product.name}</span>
          </button>
        </div>
      ) : (
        <form className="confirm" onSubmit={save} aria-label={`Costs of ${product.name}`}>
          <dl className="sums">
            {costRows(costs, currency).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
          </dl>
          {product.variants.length > 1 && <p className="hint">This is the version on which you earn least.</p>}
          {product.private && "facts" in product.private && product.private.facts.delivery && <p className="hint">The marketplace says: {product.private.facts.delivery}</p>}
          {costs.suggested !== null && <p className="hint">A price that covers what is known: {money(costs.suggested)} {currency}</p>}
          {costs.rate_day && <RatesNote day={costs.rate_day} />}
          <p className="hint">
            These are your own numbers, and not advice about customs. Leave empty what is the same as for your whole store, or what you do not know. Write 0
            only if it is free.
          </p>
          {error && <Notice error={error} />}
          <label htmlFor={id("weight")}>Weight of one piece, in grams</label>
          <input id={id("weight")} name="weight" inputMode="numeric" autoComplete="off" defaultValue={given.weight_grams ?? ""} aria-describedby={id("weight-hint")} />
          <p id={id("weight-hint")} className="hint">
            {costs.weight_from === "marketplace" ? `The marketplace says ${costs.weight_grams} grams with packing. Yours counts instead.` : "With its packing. Shipping is counted from it."}
          </p>
          <label htmlFor={id("shipping")}>Shipping for one piece</label>
          <input id={id("shipping")} name="shipping" inputMode="decimal" autoComplete="off" defaultValue={typed(given.shipping_minor)} aria-describedby={id("shipping-hint")} />
          <p id={id("shipping-hint")} className="hint">Counts instead of its weight. Use it for things that are large and light.</p>
          {currencyOf("shipping-currency", "Currency of this shipping", given.shipping_currency)}
          <label htmlFor={id("customs")}>Customs, in percent</label>
          <input id={id("customs")} name="customs" inputMode="numeric" autoComplete="off" defaultValue={given.customs ?? ""} aria-describedby={id("customs-hint")} />
          <p id={id("customs-hint")} className="hint">Counted from the piece and its shipping together.</p>
          <label htmlFor={id("other")}>Other costs for one piece ({currency})</label>
          <input id={id("other")} name="other" inputMode="decimal" autoComplete="off" defaultValue={typed(given.other_minor)} />
          <label htmlFor={id("own")}>What one piece costs you</label>
          <input id={id("own")} name="own" inputMode="decimal" autoComplete="off" defaultValue={typed(given.own_minor)} aria-describedby={id("own-hint")} />
          <p id={id("own-hint")} className="hint">{product.source === "found" ? "Only if you pay something else than the supplier’s price." : "What you pay for it, or for making it."}</p>
          {currencyOf("own-currency", "Currency of this cost", given.own_currency)}
          <div className="actions">
            <button type="submit" disabled={busy}>Save</button>
            <button type="button" className="quiet" onClick={() => setOpen(false)}>Close</button>
          </div>
        </form>
      )}
    </>
  );
}
