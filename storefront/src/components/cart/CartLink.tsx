"use client";

import Link from "next/link";
import { useCart } from "@/lib/cart";

export function CartLink() {
  const { count } = useCart().cart;
  return (
    <Link className="cart-link" href="/cart">
      Cart
      {count > 0 && (
        <span className="cart-count">
          {count}
          <span className="hidden"> {count === 1 ? "item" : "items"}</span>
        </span>
      )}
    </Link>
  );
}
