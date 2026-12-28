"use client";

import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type ProductReview, type ProductReviews } from "@/lib/api";

const REASONS = {
  insult: "It insults somebody",
  names_somebody: "It names somebody, or says how to reach them",
  no_review: "It is no review of this product",
} as const;
const STATES = {
  waiting: "You reported it. It stays visible until the people who run Store Builder have decided.",
  kept: "You reported it, and it stays.",
  removed: "It was removed.",
};

/** Answers and reports. There is no other button here, and there must not be one. */
export function ReviewsWork({ path, first }: { path: string; first: ProductReviews }) {
  const [seen, setSeen] = useState(first);
  const [open, setOpen] = useState<{ id: string; what: "reply" | "report" } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(event: FormEvent<HTMLFormElement>, one: ProductReview) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const what = open!.what;
    const body = what === "reply" ? { text: String(data.get("text")) } : { reason: String(data.get("reason")) };
    setBusy(true);
    const result = await callApi<ProductReviews>(what === "reply" ? "PUT" : "POST", `${path}/product-reviews/${one.id}/${what}`, body);
    setBusy(false);
    setError(result.ok ? null : result.error);
    if (!result.ok) return;
    setSeen(result.data);
    setOpen(null);
  }

  if (seen.reviews.length === 0) return <p className="empty">Nobody has written a review yet. The page of each delivered order asks for one.</p>;
  return (
    <>
      {seen.average !== null && (
        <p><strong>{seen.average.toFixed(1)} of 5 stars</strong>, {seen.count === 1 ? "1 review" : `${seen.count} reviews`}</p>
      )}
      {error && <Notice error={error} />}
      <ul className="plain-list">
        {seen.reviews.map((one) => {
          const mine = open?.id === one.id ? open.what : null;
          return (
            <li key={one.id}>
              <strong>{one.product || "A product from before"}</strong>
              <span>
                <span role="img" aria-label={`${one.stars} of 5 stars`}>{"★".repeat(one.stars)}{"☆".repeat(5 - one.stars)}</span>{" "}
                <span className="hint">{one.month}</span>
              </span>
              {one.text && <span className="address lines" lang={one.language}>“{one.text}”</span>}
              {one.reply && <span className="address lines"><strong>Your answer:</strong> {one.reply}</span>}
              {one.report && <span className="hint" role="status">{STATES[one.report.state]}{one.report.why && ` The reason: ${one.report.why}`}</span>}
              {mine === "reply" && (
                <form className="confirm" onSubmit={(event) => send(event, one)}>
                  <label htmlFor={`reply-${one.id}`}>Your answer</label>
                  <textarea id={`reply-${one.id}`} name="text" rows={3} maxLength={1000} required defaultValue={one.reply ?? ""} aria-describedby={`reply-${one.id}-hint`} autoFocus />
                  <p id={`reply-${one.id}-hint`} className="hint">Everybody reads it. Stay friendly, thank them, and say what you do about it. Never write who they are.</p>
                  <div className="actions">
                    <button type="submit" disabled={busy}>Show my answer</button>
                    <button type="button" className="quiet" onClick={() => setOpen(null)}>Cancel</button>
                  </div>
                </form>
              )}
              {mine === "report" && (
                <form className="confirm" onSubmit={(event) => send(event, one)}>
                  <label htmlFor={`report-${one.id}`}>What is wrong with it?</label>
                  <select id={`report-${one.id}`} name="reason" autoFocus>
                    {Object.entries(REASONS).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
                  </select>
                  <p className="hint">That you do not agree is no reason. Then an answer helps more.</p>
                  <div className="actions">
                    <button type="submit" disabled={busy}>Report it</button>
                    <button type="button" className="quiet" onClick={() => setOpen(null)}>Cancel</button>
                  </div>
                </form>
              )}
              {one.shown && !mine && (
                <span className="actions">
                  <button type="button" className="quiet" onClick={() => setOpen({ id: one.id, what: "reply" })}>
                    {one.reply ? "Change your answer" : "Answer"}<span className="hidden-label"> to the review of {one.product}</span>
                  </button>
                  {!one.report && (
                    <button type="button" className="quiet" onClick={() => setOpen({ id: one.id, what: "report" })}>
                      Report<span className="hidden-label"> the review of {one.product}</span>
                    </button>
                  )}
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}
