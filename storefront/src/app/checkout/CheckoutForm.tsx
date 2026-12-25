"use client";

/**
 * The test order. It is here, and not with the components, so that a store's own design can never
 * ask a shopper for a card, an address, or anything else.
 */

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useCart, type Order, type Problem } from "@/lib/cart";
import { price } from "@/lib/catalog";

type Line = { key: string; name: string; label: string; quantity: number; total: number };

function Summary({ lines, total, currency }: { lines: Line[]; total: number; currency: string }) {
  return (
    <>
      <ul className="summary">
        {lines.map((line) => (
          <li key={line.key}>
            <span>
              {line.quantity} × {line.name}
              {line.label && ` (${line.label})`}
            </span>
            <span>{price(line.total, currency)}</span>
          </li>
        ))}
      </ul>
      <p className="summary-total">
        Total <strong>{price(total, currency)}</strong>
      </p>
    </>
  );
}

function Confirmation({ order }: { order: Order }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  return (
    <div className="narrow">
      <h1 ref={heading} tabIndex={-1}>
        Test order {order.number} is recorded
      </h1>
      <p>
        <strong>This was only a test.</strong> Nothing will be charged, and nothing will be shipped.
      </p>
      <Summary
        lines={order.items.map((item, index) => ({
          key: String(index),
          name: item.product_name,
          label: item.variant_label,
          quantity: item.quantity,
          total: item.line_total_minor,
        }))}
        total={order.total_minor}
        currency={order.currency}
      />
      <Link className="button" href="/">
        Back to the store
      </Link>
    </div>
  );
}

const TEXTS: Record<string, string> = {
  name: "Enter your name, with at most 80 letters.",
  email: "Enter an email address, like name@example.com.",
};

export function CheckoutForm() {
  const { cart, state, busy, order } = useCart();
  const [placed, setPlaced] = useState<Order | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const form = useRef<HTMLFormElement>(null);

  if (placed) return <Confirmation order={placed} />;
  if (state === "loading") return <p role="status">Opening your cart…</p>;
  if (cart.items.length === 0 || !cart.can_order)
    return (
      <div className="narrow">
        <h1>Test order</h1>
        {problem && (
          <p className="problem" role="alert">
            {problem.text}
          </p>
        )}
        <p>
          {state === "preview"
            ? "This is a preview. Orders open when the store is published."
            : cart.items.length === 0
              ? "Your cart is empty."
              : "Something in your cart is not available any more."}
        </p>
        <Link className="button" href="/cart">
          Go to your cart
        </Link>
      </div>
    );

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const given = new FormData(event.currentTarget);
    const answer = await order(String(given.get("name")), String(given.get("email")));
    setProblem(answer.problem);
    if (answer.data) return setPlaced(answer.data);
    const [first] = Object.keys(answer.problem.fields);
    const input = first && form.current?.elements.namedItem(first);
    if (input instanceof HTMLElement) input.focus();
  }

  const field = (name: "name" | "email", label: string, type: string) => {
    const wrong = Boolean(problem?.fields[name]);
    return (
      <div className="field">
        <label htmlFor={name}>{label}</label>
        <input
          id={name}
          name={name}
          type={type}
          autoComplete={name}
          maxLength={name === "name" ? 80 : 254}
          required
          aria-invalid={wrong}
          aria-describedby={wrong ? `${name}-problem` : undefined}
        />
        {wrong && (
          <p className="problem" id={`${name}-problem`}>
            {TEXTS[name]}
          </p>
        )}
      </div>
    );
  };

  return (
    <form ref={form} className="checkout" onSubmit={submit} noValidate>
      <h1>Test order</h1>
      <p>
        <strong>This is only a test.</strong> Nothing will be charged or shipped, and you never need a card.
      </p>
      {problem && Object.keys(problem.fields).length === 0 && (
        <p className="problem" role="alert">
          {problem.text}
        </p>
      )}
      <h2>Your cart</h2>
      <Summary
        lines={cart.items.map((line) => ({
          key: `${line.product_id} ${line.variant_id}`,
          name: line.name,
          label: line.label,
          quantity: line.quantity,
          total: line.line_total_minor,
        }))}
        total={cart.total_minor}
        currency={cart.currency}
      />
      <Link href="/cart">Change your cart</Link>
      <h2>About you</h2>
      {field("name", "Name", "text")}
      {field("email", "Email", "email")}
      <p>Only the owner of this store sees your name and email. Both are deleted after 30 days.</p>
      <button type="submit" className="button" disabled={busy}>
        {busy ? "One moment…" : "Place test order"}
      </button>
    </form>
  );
}
