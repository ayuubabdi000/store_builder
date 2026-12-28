"use client";

import Link from "next/link";
import { useEffect, useId, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type RuleQuestion } from "@/lib/api";
import { onNews } from "@/lib/steps";

/** What in this store is against the rules, or has to be looked at, and how to object. */
export function RuleNotes({ path, first }: { path: string; first: RuleQuestion[] | null }) {
  const [questions, setQuestions] = useState(first ?? []);

  useEffect(
    () =>
      onNews(() => {
        void callApi<RuleQuestion[]>("GET", `${path}/reviews`).then((found) => found.ok && setQuestions(found.data));
      }),
    [path],
  );

  if (questions.length === 0) return null;
  return (
    <section className="card ask" aria-labelledby="rules-title">
      <h2 id="rules-title">Our rules</h2>
      <ul className="plain-list">
        {questions.map((one) => (
          <li key={one.id}>
            <strong>{one.about === "product" ? `“${one.product}”` : "Your business"}: {one.rule.en}</strong>
            <span>{one.text.en}</span>
            <span role="status">{meaning(one)}</span>
            {one.answer && <span>Our answer: {one.answer}</span>}
            {one.can_object && <ObjectionForm path={`${path}/reviews/${one.id}/objection`} about={one.product ?? "your business"} />}
          </li>
        ))}
      </ul>
      <p><Link href="/rules" prefetch={false}>Read all our rules</Link></p>
    </section>
  );
}

function meaning({ state, about, objected }: RuleQuestion): string {
  if (state === "refused") {
    return about === "product"
      ? "Shoppers do not see this product. The rest of your store works."
      : "We may not help with this business.";
  }
  const why = objected ? "You told us that this is a mistake. " : "This could be against our rules. ";
  return `${why}A person looks at it, and you find the answer here. ${
    about === "product" ? "Until then, it may be hidden from shoppers." : "Until then, you can go on working, but not publish."
  }`;
}

function ObjectionForm({ path, about }: { path: string; about: string }) {
  const id = useId();
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("text")).trim();
    setBusy(true);
    const result = await callApi("POST", path, { text });
    setBusy(false);
    setError(result.ok ? null : result.error);
  }

  return (
    <form className="confirm" onSubmit={send}>
      {error && <Notice error={error} />}
      <label htmlFor={id}>Is this a mistake? Tell us why</label>
      <p id={`${id}-hint`} className="hint">You can write once. A person reads it.</p>
      <textarea id={id} name="text" rows={3} minLength={3} maxLength={500} required aria-describedby={`${id}-hint`} />
      <div className="actions">
        <button type="submit" className="quiet" disabled={busy}>
          {busy ? "Sending…" : "Send"}<span className="hidden-label"> about {about}</span>
        </button>
      </div>
    </form>
  );
}
