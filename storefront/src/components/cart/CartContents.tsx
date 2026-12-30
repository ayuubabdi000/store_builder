"use client";

import Link from "next/link";
import { ProductPicture } from "@/components/Picture";
import { Price } from "@/components/Price";
import { MOST_OF_ONE, useCart } from "@/lib/cart";
import { price } from "@/lib/catalog";
import { t } from "@/lib/text";
import { DiscountCode } from "./DiscountCode";
import { Quantity } from "./Quantity";

/** Everything on the cart page below its heading. */
export function CartContents() {
  const { cart, state, busy, problem, change, remove } = useCart();
  if (state === "loading") return <p role="status">{t.openingCart}</p>;
  if (cart.items.length === 0)
    return (
      <div className="empty">
        <p>
          {state === "preview"
            ? t.previewCart
            : state === "away"
              ? t.cartAway
              : t.cartEmpty}
        </p>
        <Link className="button" href="/products">
          {t.seeAll}
        </Link>
      </div>
    );

  return (
    <>
      {problem && !problem.fields.code && (
        <p className="problem" role="alert">
          {problem.text}
        </p>
      )}
      <ul className="cart-lines">
        {cart.items.map((line) => {
          const name = line.label ? `${line.name}, ${line.label}` : line.name;
          return (
            <li key={`${line.product_id} ${line.variant_id}`}>
              <ProductPicture product={line} place="tiny" />
              <div className="cart-line">
                <Link className="card-name" href={`/products/${line.slug}`}>
                  {line.name}
                </Link>
                {line.label && <span>{line.label}</span>}
                <span>
                  <Price now={t.each(price(line.unit_price_minor, cart.currency))} usual={line.usual_unit_minor} currency={cart.currency} />
                </span>
                {!line.available && !line.left && <p className="problem">{t.gone}</p>}
                {line.left && (
                  <p className="problem left">
                    {t.left(line.left)}
                    <button type="button" className="button" disabled={busy} onClick={() => void change(line, line.left!)}>
                      {t.take(line.left)}
                      <span className="hidden"> {name}</span>
                    </button>
                  </p>
                )}
              </div>
              <div className="cart-controls">
                {line.available && (
                  <Quantity
                    label={t.quantityOf(name)}
                    value={line.quantity}
                    most={MOST_OF_ONE}
                    disabled={busy}
                    change={(quantity) => void change(line, quantity)}
                  />
                )}
                <button type="button" className="text-button" disabled={busy} onClick={() => void remove(line)}>
                  {t.remove}<span className="hidden"> {name}</span>
                </button>
                {line.available && <strong>{price(line.line_total_minor, cart.currency)}</strong>}
              </div>
            </li>
          );
        })}
      </ul>
      <div className="cart-total">
        {cart.can_order && <DiscountCode />}
        {cart.code && !cart.code_trouble && (
          <p>
            {t.discount(cart.code)} <strong>−{price(cart.discount_minor ?? 0, cart.currency)}</strong>
          </p>
        )}
        <p role="status">
          {t.total} <strong>{price(cart.total_minor, cart.currency)}</strong>
        </p>
        {typeof cart.delivery_from_minor === "number" && (
          <p>
            {cart.delivery_from_minor > 0
              ? t.deliveryFrom(price(cart.delivery_from_minor, cart.currency))
              : cart.delivery_to_minor
                ? t.deliveryUpTo(price(cart.delivery_to_minor, cart.currency))
                : t.deliveryFree}
            {cart.collect && `, ${t.orCollect}`}
          </p>
        )}
        {typeof cart.delivery_from_minor !== "number" && cart.collect && <p>{t.onlyCollect}</p>}
        {cart.can_order ? (
          <Link className="button" href="/checkout">
            {t.checkout}
          </Link>
        ) : (
          <p>{t.fixCart}</p>
        )}
      </div>
    </>
  );
}
