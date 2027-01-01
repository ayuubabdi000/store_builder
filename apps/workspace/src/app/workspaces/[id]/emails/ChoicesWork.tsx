"use client";

import Link from "next/link";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type MailChoice, type MailChoices } from "@/lib/api";

const WORDS: Record<MailChoice, [string, string]> = {
  orders: ["New orders", "At once, for each real order. If more than 10 come in an hour, the others come together."],
  stock: ["Products that run out", "At most once a day, after an order."],
  week: ["Your week", "On Mondays: orders, sales, visitors, and what sold most."],
};

/** Each tick is saved at once, only for this person and this store (013, FR-1225). */
export function ChoicesWork({ path, first }: { path: string; first: MailChoices }) {
  const [choices, setChoices] = useState(first);
  const [error, setError] = useState<ApiError | null>(null);
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);

  async function choose(what: MailChoice, on: boolean) {
    setBusy(true);
    setError(null);
    setSaid("");
    const next: Record<MailChoice, boolean> = { orders: choices.orders, stock: choices.stock, week: choices.week };
    next[what] = on;
    setChoices((now) => ({ ...now, ...next })); // at once, and back again if it cannot be saved
    const result = await callApi<MailChoices>("PUT", `${path}/emails`, next);
    setBusy(false);
    if (!result.ok) {
      setChoices(choices);
      return setError(result.error);
    }
    setChoices(result.data);
    setSaid(`Saved: ${WORDS[what][0]}, ${on ? "on" : "off"}.`);
  }

  return (
    <>
      {!choices.mail && <p className="notice">Store Builder cannot send emails yet. Your choice counts from the day on which it can.</p>}
      {error && <Notice error={error} />}
      <section className="card" aria-labelledby="choose">
        <h2 id="choose">What you want</h2>
        {choices.offered.map((what) => (
          <label key={what} className="check">
            <input type="checkbox" checked={choices[what]} disabled={busy} onChange={(event) => choose(what, event.target.checked)} />
            <span><strong>{WORDS[what][0]}</strong><br /><span className="hint">{WORDS[what][1]}</span></span>
          </label>
        ))}
        <p role="status" className={said ? "success" : undefined}>{said}</p>
      </section>
      {choices.newsletters && (
        <section className="card" aria-labelledby="news">
          <h2 id="news">Your newsletter</h2>
          <p>Write to shoppers who asked for it.</p>
          <div className="actions"><Link className="pill light" href={`${path}/newsletters`}>Open the newsletter</Link></div>
        </section>
      )}
      <section className="card" aria-labelledby="always">
        <h2 id="always">What always comes</h2>
        <p>Messages about signing in, safety, payments, your plan, and deleting. You could lose your account or your store without them, so nobody can switch them off.</p>
      </section>
    </>
  );
}
