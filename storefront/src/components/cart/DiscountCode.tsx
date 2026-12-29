"use client";

import { useState, type FormEvent } from "react";
import { useCart } from "@/lib/cart";
import { price } from "@/lib/catalog";
import { t } from "@/lib/text";

/** Takes a code such as "EID10". Store Builder decides whether it counts. */
export function DiscountCode() {
  const { cart, busy, problem, takeCode, dropCode } = useCart();
  const [word, setWord] = useState("");
  const wrong = problem?.fields.code ? problem.text : null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (word.trim() && !busy && (await takeCode(word))) setWord("");
  }

  if (cart.code)
    return (
      <div className="code">
        <p>
          {t.code}: <strong>{cart.code}</strong>{" "}
          <button type="button" className="text-button" disabled={busy} onClick={() => void dropCode()}>
            {t.remove}
            <span className="hidden"> {cart.code}</span>
          </button>
        </p>
        {cart.code_trouble && (
          <p className="problem" role="status">
            {cart.code_trouble === "code_too_little"
              ? t.codeMissing(price(cart.code_missing_minor ?? 0, cart.currency))
              : t.codeOver}
          </p>
        )}
      </div>
    );
  return (
    <form className="code" onSubmit={submit}>
      <label htmlFor="code">{t.code}</label>
      <div>
        <input
          id="code"
          value={word}
          onChange={(event) => setWord(event.target.value)}
          maxLength={40}
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          aria-invalid={Boolean(wrong)}
          aria-describedby={wrong ? "code-problem" : undefined}
        />
        <button type="submit" className="button" disabled={busy}>
          {t.useCode}
        </button>
      </div>
      {wrong && (
        <p className="problem" id="code-problem" role="alert">
          {wrong}
        </p>
      )}
    </form>
  );
}
