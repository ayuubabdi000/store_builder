"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type ApiResult, type Order, type OrderState } from "@/lib/api";

type Props = {
  path: string;
  order: Pick<Order, "number" | "state" | "revision">;
  /** Told what happened, because this order may leave the list, and a message in its card with it. */
  changed?: (result: ApiResult<Order>) => void;
};

/** Done, back to new, or canceled for good. */
export function OrderActions({ path, order, changed }: Props) {
  const router = useRouter();
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [asks, setAsks] = useState(false);
  const keep = useRef<HTMLButtonElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const asked = useRef(false);
  const { number, state, revision } = order;

  // The keyboard follows the question, and goes back when it is answered with no.
  useEffect(() => {
    if (asks) keep.current?.focus();
    else if (asked.current) cancel.current?.focus();
    asked.current = asks;
  }, [asks]);

  async function to(next: OrderState) {
    setBusy(true);
    setError(null);
    const result = await callApi<Order>("POST", `${path}/orders/${number}/state`, { state: next, revision });
    setBusy(false);
    setAsks(false);
    if (changed) changed(result);
    else if (!result.ok) setError(result.error);
    router.refresh(); // also after a refusal, because another window may have changed it
  }

  // After the visible words, so that these stay together for people who speak to their computer.
  const name = <span className="hidden-label"> order {number}</span>;
  return (
    <div className="order-does">
      {error && <Notice error={error} />}
      {asks ? (
        <div className="sure" role="group" aria-label={`Cancel order ${number}`}>
          <p>
            <strong>Cancel order {number}?</strong> It stays canceled for good. Pieces that you count go back into your stock.
          </p>
          <div className="does">
            <button type="button" className="danger" disabled={busy} onClick={() => to("canceled")}>Yes, cancel it</button>
            <button type="button" className="quiet" ref={keep} disabled={busy} onClick={() => setAsks(false)}>No, keep it</button>
          </div>
        </div>
      ) : state === "new" ? (
        <div className="does">
          <button type="button" disabled={busy} onClick={() => to("done")}>Mark as done{name}</button>
          <button type="button" className="quiet" ref={cancel} disabled={busy} onClick={() => setAsks(true)}>Cancel…{name}</button>
        </div>
      ) : (
        state === "done" && (
          <div className="does">
            <button type="button" className="quiet" disabled={busy} onClick={() => to("new")}>Put back to new{name}</button>
          </div>
        )
      )}
    </div>
  );
}
