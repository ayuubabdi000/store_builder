"use client";

import Link from "next/link";
import { useCart } from "@/lib/cart";
import { t } from "@/lib/text";

export function CartLink() {
  const { count } = useCart().cart;
  return (
    <Link className="cart-link" href="/cart">
      {t.cart}
      {count > 0 && (
        <span className="cart-count">
          {count}
          <span className="hidden"> {t.items(count)}</span>
        </span>
      )}
    </Link>
  );
}
