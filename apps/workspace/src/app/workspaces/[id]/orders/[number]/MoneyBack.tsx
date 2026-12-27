"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { minor } from "@/lib/money";

type Props = {
  path: string;
  number: number;
  revision: number;
  /** What must go back. Nothing for money that came after the order had ended. */
  sum?: string;
  /** The currency of money that came late. Then the owner says how much it was. */
  late?: string;
};

/** Money that must go back. It stays here until the owner says how it was sent. */
export function MoneyBack({ path, number, revision, sum, late }: Props) {
  const router = useRouter();
  const [error, setError] = useState<ApiError | null>(null);
  const [wrong, setWrong] = useState(false);
  const [badSum, setBadSum] = useState(false);
  const [sending, setSending] = useState(false);
  const [refreshing, refresh] = useTransition(); // until the page has the new state
  const busy = sending || refreshing;

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = new FormData(event.currentTarget);
    const note = String(typed.get("note")).trim();
    const arrived = late ? minor(String(typed.get("arrived"))) : null;
    const noSum = arrived !== null && !(arrived > 0);
    setWrong(note.length < 3);
    setBadSum(noSum);
    if (note.length < 3 || noSum) return;
    setSending(true);
    setError(null);
    const result = await callApi("POST", `${path}/orders/${number}/returned`, { revision, note, ...(arrived && { arrived_minor: arrived }) });
    setSending(false);
    if (!result.ok) setError(result.error);
    refresh(() => router.refresh());
  }

  return (
    <section className="card" aria-labelledby="back">
      <h2 id="back">{late ? "Did the money come late?" : `Money to return: ${sum}`}</h2>
      <p>{late && "If you do not take the order up again, send the money back and note it here. "}Send it from your own phone or bank. Store Builder cannot do it for you. The shopper reads what you write here.</p>
      {error && <Notice error={error} />}
      <form className="order-does" method="post" noValidate onSubmit={send}>
        {late && (
          <label>
            How much arrived ({late})
            <input name="arrived" inputMode="decimal" maxLength={10} autoComplete="off" aria-invalid={badSum || undefined} aria-describedby={badSum ? "no-sum" : undefined} />
            {badSum && <span id="no-sum" role="alert" className="problem">Write a sum such as 19.50.</span>}
          </label>
        )}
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
