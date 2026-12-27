"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

/** Money that must go back. It stays here until the owner says how it was sent. */
export function MoneyBack({ path, number, revision, sum }: { path: string; number: number; revision: number; sum: string }) {
  const router = useRouter();
  const [error, setError] = useState<ApiError | null>(null);
  const [wrong, setWrong] = useState(false);
  const [sending, setSending] = useState(false);
  const [refreshing, refresh] = useTransition(); // until the page has the new state
  const busy = sending || refreshing;

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const note = String(new FormData(event.currentTarget).get("note")).trim();
    setWrong(note.length < 3);
    if (note.length < 3) return;
    setSending(true);
    setError(null);
    const result = await callApi("POST", `${path}/orders/${number}/returned`, { revision, note });
    setSending(false);
    if (!result.ok) setError(result.error);
    refresh(() => router.refresh());
  }

  return (
    <section className="card" aria-labelledby="back">
      <h2 id="back">Money to return: {sum}</h2>
      <p>Send it from your own phone or bank. Store Builder cannot do it for you. The shopper reads what you write here.</p>
      {error && <Notice error={error} />}
      <form className="order-does" method="post" noValidate onSubmit={send}>
        <label>
          How did you send it?
          <input name="note" maxLength={200} autoComplete="off" placeholder="By EVC Plus, on Monday" aria-invalid={wrong || undefined} aria-describedby={wrong ? "no-note" : undefined} />
          {wrong && <span id="no-note" role="alert" className="problem">Write a few words, such as “By EVC Plus, on Monday”.</span>}
        </label>
        <div className="actions"><button type="submit" disabled={busy}>I sent it back</button></div>
      </form>
    </section>
  );
}
