"use client";

import { useState } from "react";
import type { ApiError, Costs, Product } from "@/lib/api";
import { changeText } from "@/lib/costs";
import { date } from "@/lib/texts";

type Props = {
  product: Product;
  costs: Costs;
  busy: boolean;
  act: (method: string, path: string, body?: unknown) => Promise<ApiError | null>;
};

/** What has changed at the supplier. It is always shown, and nothing here changes the store by itself. */
export function SupplierNews({ product, costs, busy, act }: Props) {
  if (!product.private || !("facts" in product.private)) return null;
  return costs.changes.map((change) => (
    <div key={change.id} className="supplier-news">
      <p className="problem">{changeText(change)}</p>
      <button type="button" className="quiet" disabled={busy} onClick={() => void act("POST", `/sourcing/changes/${change.id}/seen`)}>
        I have seen it<span className="hidden-label">: {product.name}</span>
      </button>
    </div>
  ));
}

/** When the supplier's price was last looked at, and a way to do it now. */
export function SupplierLook({ product, costs, busy, act }: Props) {
  // When it had been looked at, at the moment of asking. So the page notices that no answer came.
  const [before, setBefore] = useState<string | null | undefined>(undefined);
  if (!product.private || !("facts" in product.private)) return null;
  const silent = before !== undefined && !costs.looking && costs.can_look && costs.looked_at === before;

  async function look() {
    const failed = await act("POST", `/products/${product.id}/look`);
    setBefore(failed ? undefined : costs.looked_at);
  }

  return (
    <>
      <p className="hint" role="status" suppressHydrationWarning>
        {costs.looking
          ? "Asking the supplier’s marketplace…"
          : silent
            ? "The marketplace did not answer. Try again later. This does not count as today’s look."
            : costs.gone_since && !costs.changes.some((one) => one.what === "gone")
              ? "The marketplace did not find it. We look once more on another day before we call it gone."
              : costs.looked_at
                ? `Supplier’s price looked at on ${date(costs.looked_at)}`
                : "The supplier’s price is from the day on which you added it"}
      </p>
      {costs.can_look && !costs.looking && (
        <div className="actions">
          <button type="button" className="quiet" disabled={busy} onClick={() => void look()}>
            Check the supplier’s price<span className="hidden-label"> of {product.name}</span>
          </button>
        </div>
      )}
    </>
  );
}
