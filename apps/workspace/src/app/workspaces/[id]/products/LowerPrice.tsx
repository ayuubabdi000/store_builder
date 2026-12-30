"use client";

import { useRef, useState } from "react";
import { LossQuestion } from "@/components/LossQuestion";
import { Notice } from "@/components/Notice";
import type { ApiError, Loss, Product } from "@/lib/api";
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
  const [losses, setLosses] = useState<Loss[] | null>(null);
  const form = useRef<HTMLFormElement>(null);
  const [now] = useState(() => Date.now());
  const path = `/products/${product.id}/lowered`;
  const lowered = product.lowered && Date.parse(product.lowered.ends) > now ? product.lowered : null;

  async function save(agreed?: number) {
    if (!form.current) return;
    const time = timeFrom(new FormData(form.current));
    if (typeof time === "string") return setError(fromMoment(time));
    const failed = await act("PUT", path, { ...time, ...(agreed !== undefined && { loss_agreed: agreed }) });
    setLosses(failed?.losses ?? null);
    setError(failed?.losses ? null : failed);
    if (!failed) setOpen(false);
  }

  if (open)
    return (
      <form ref={form} className="confirm" onSubmit={(event) => { event.preventDefault(); void save(); }} aria-label={`Lower the price of ${product.name}`}>
        {error && <Notice error={error} />}
        <TimeFields id={product.id} currency={product.currency} first={lowered} />
        <p className="hint">Shoppers also see the lowest price of the 30 days before. If that is not higher, they see only the new one.</p>
        {losses && <LossQuestion losses={losses} busy={busy} agree={save} back={() => setLosses(null)} />}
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
