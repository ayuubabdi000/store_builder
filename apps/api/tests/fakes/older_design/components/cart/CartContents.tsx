"use client";

import Link from "next/link";
import { ProductPicture } from "@/components/Picture";
import { MOST_OF_ONE, useCart } from "@/lib/cart";
import { price } from "@/lib/catalog";
import { Quantity } from "./Quantity";

/** Everything on the cart page below its heading. */
export function CartContents() {
  const { cart, state, busy, problem, change, remove } = useCart();
  if (state === "loading") return <p role="status">Opening your cart…</p>;
  if (cart.items.length === 0)
    return (
      <div className="empty">
        <p>
          {state === "preview"
            ? "This is a preview. The cart opens when the store is published."
            : state === "away"
              ? "The cart is not available at the moment. Please try again later."
              : "Your cart is empty."}
        </p>
        <Link className="button" href="/products">
          See all products
        </Link>
      </div>
    );

  return (
    <>
      {problem && (
        <p className="problem" role="alert">
          {problem.text}
        </p>
      )}
      <ul className="cart-lines">
        {cart.items.map((line) => {
          const name = line.label ? `${line.name}, ${line.label}` : line.name;
          return (
            <li key={`${line.product_id} ${line.variant_id}`}>
              <ProductPicture product={line} />
              <div className="cart-line">
                <Link className="card-name" href={`/products/${line.slug}`}>
                  {line.name}
                </Link>
                {line.label && <span>{line.label}</span>}
                <span>{price(line.unit_price_minor, cart.currency)} each</span>
                {!line.available && (
                  <p className="problem">This is not available any more. Remove it to continue.</p>
                )}
              </div>
              <div className="cart-controls">
                {line.available && (
                  <Quantity
                    label={`Quantity of ${name}`}
                    value={line.quantity}
                    most={MOST_OF_ONE}
                    disabled={busy}
                    change={(quantity) => void change(line, quantity)}
                  />
                )}
                <button type="button" className="text-button" disabled={busy} onClick={() => void remove(line)}>
                  Remove<span className="hidden"> {name}</span>
                </button>
                {line.available && <strong>{price(line.line_total_minor, cart.currency)}</strong>}
              </div>
            </li>
          );
        })}
      </ul>
      <div className="cart-total">
        <p role="status">
          Total <strong>{price(cart.total_minor, cart.currency)}</strong>
        </p>
        {cart.can_order ? (
          <Link className="button" href="/checkout">
            Go to checkout
          </Link>
        ) : (
          <p>Remove what is not available, then you can go to checkout.</p>
        )}
      </div>
    </>
  );
}
