"use client";

import Link from "next/link";
import { useState } from "react";
import { MOST_OF_ONE, useCart } from "@/lib/cart";
import type { Product } from "@/lib/catalog";
import { t } from "@/lib/text";
import { Quantity } from "./Quantity";

type Props = { product: Product; variantId: string | null; ready: boolean };

/** `ready` is false while a choice is missing, or when it cannot be bought. */
export function AddToCart({ product, variantId, ready }: Props) {
  const { add, busy, problem, state } = useCart();
  const [quantity, setQuantity] = useState(1);
  const [added, setAdded] = useState<string | null>(null);
  const choice = `${product.id} ${variantId}`;
  const closed = state === "preview" || state === "away";

  return (
    <div className="add">
      <Quantity label={t.quantity} value={quantity} most={MOST_OF_ONE} change={setQuantity} />
      <button
        type="button"
        className="button"
        disabled={!ready || closed || busy}
        onClick={async () => setAdded((await add(product, variantId, quantity)) ? choice : null)}
      >
        {t.add}
      </button>
      <p role="status">
        {state === "preview" && t.previewCart}
        {state === "away" && t.cartAway}
        {!closed && problem && problem.text}
        {!closed && !problem && added === choice && (
          <>
            {t.added} <Link href="/cart">{t.viewCart}</Link>
          </>
        )}
      </p>
    </div>
  );
}
