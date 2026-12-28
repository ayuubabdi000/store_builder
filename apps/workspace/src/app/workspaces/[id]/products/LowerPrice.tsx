"use client";

import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import type { ApiError, Product } from "@/lib/api";
import { money } from "@/lib/money";
import { date } from "@/lib/texts";
import { fromMoment, TimeFields, timeFrom } from "../TimeFields";

type Props = {
  product: Product;
  busy: boolean;
  /** Returns what went wrong, if anything did. */
  act: (method: string, path: string, body?: unknown) => Promise<ApiError | null>;
};

/** Lowers one price for a time. It begins and ends by itself. */
export function LowerPrice({ product, busy, act }: Props) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [now] = useState(() => Date.now());
  const path = `/products/${product.id}/lowered`;
  const lowered = product.lowered && Date.parse(product.lowered.ends) > now ? product.lowered : null;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const time = timeFrom(new FormData(event.currentTarget));
    if (typeof time === "string") return setError(fromMoment(time));
    const failed = await act("PUT", path, time);
    setError(failed);
    if (!failed) setOpen(false);
  }

  if (open)
    return (
      <form className="confirm" onSubmit={save} aria-label={`Lower the price of ${product.name}`}>
        {error && <Notice error={error} />}
        <TimeFields id={product.id} currency={product.currency} first={lowered} />
        <p className="hint">Shoppers also see the lowest price of the 30 days before. If that is not higher, they see only the new one.</p>
        <div className="actions">
          <button type="submit" disabled={busy}>Save</button>
          <button type="button" className="quiet" onClick={() => setOpen(false)}>Cancel</button>
        </div>
      </form>
    );
  return (
    <>
      {lowered && (
        <p className="hint" suppressHydrationWarning>
          {lowered.kind === "percent" ? `${lowered.value}%` : `${money(lowered.value)} ${product.currency}`} off, from {date(lowered.begins)} until{" "}
          {date(new Date(Date.parse(lowered.ends) - 1).toISOString())}
        </p>
      )}
      <div className="actions">
        <button type="button" className="quiet" disabled={busy} onClick={() => setOpen(true)}>
          {lowered ? "Change the discount" : "Lower the price"}<span className="hidden-label"> of {product.name}</span>
        </button>
        {lowered && (
          <button type="button" className="quiet" disabled={busy} onClick={() => void act("DELETE", path)}>
            End it<span className="hidden-label"> for {product.name}</span>
          </button>
        )}
      </div>
    </>
  );
}
