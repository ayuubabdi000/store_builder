"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useTransition, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Order, type RealPart, type Step } from "@/lib/api";
import { minor, money, priced } from "@/lib/money";

const UNPAID: Step[] = ["to_pay", "to_check", "canceled"];

/** Leads a real order on. Whatever is about money, or cannot be undone, is asked once more. */
export function StepActions({ path, order, real }: { path: string; order: Order; real: RealPart }) {
  const router = useRouter();
  const [asks, setAsks] = useState<Step | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [wrong, setWrong] = useState("");
  const [sending, setSending] = useState(false);
  // Until the page has the new state, a second press would be refused as too late.
  const [refreshing, refresh] = useTransition();
  const busy = sending || refreshing;
  const [said, setSaid] = useState("");
  const question = useRef<HTMLParagraphElement>(null);
  const message = useRef<HTMLParagraphElement>(null);
  const { step, choices } = real;
  const total = priced(order.total_minor, order.currency);
  const cash = real.payment.kind === "cash" && !real.paid;
  const receives = (to: Step) => (to === "to_deliver" && UNPAID.includes(step)) || (to === "delivered" && cash);

  // The keyboard goes to the question, and after an answer to what happened.
  useEffect(() => {
    if (asks) question.current?.focus();
  }, [asks]);
  useEffect(() => {
    if (said) message.current?.focus();
  }, [said, step]);

  const names: Record<Step, string> = {
    to_pay: "I cannot find it…",
    to_check: "",
    to_deliver: UNPAID.includes(step) ? "I received the money…" : "Put one step back",
    on_the_way: step === "delivered" ? "Put one step back" : "It is on the way",
    ready: step === "delivered" ? "Put one step back" : "It is ready to collect",
    delivered: cash ? "Delivered…" : "Delivered",
    canceled: "Cancel this order…",
  };

  async function to(next: Step, more: { paid?: boolean; arrived_minor?: number; note?: string } = {}) {
    setSending(true);
    setError(null);
    const body = { to: next, revision: order.revision, ...more };
    const result = await callApi<Order>("POST", `${path}/orders/${order.number}/step`, body);
    setSending(false);
    setAsks(null);
    setWrong("");
    if (result.ok) setSaid("Saved. The shopper’s page says so too.");
    else setError(result.error);
    refresh(() => router.refresh()); // also after a refusal, because another window or the shopper may have changed it
  }

  function answer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = new FormData(event.currentTarget);
    const note = String(typed.get("note") ?? "").trim();
    if (!receives(asks!)) return void to(asks!, { note });
    const arrived = minor(String(typed.get("arrived")));
    if (!(arrived > 0)) return setWrong("Write a sum such as 19.50.");
    void to(asks!, { arrived_minor: arrived, ...(asks === "delivered" && { paid: true }) });
  }

  function ask(next: Step) {
    setSaid("");
    setError(null);
    if (receives(next) || next === "canceled" || next === "to_pay") setAsks(next);
    else void to(next);
  }

  return (
    <div className="order-does">
      {error && <Notice error={error} />}
      <p ref={message} role="status" tabIndex={-1} className="said">{said && <strong>{said}</strong>}</p>
      {asks ? (
        <form className={receives(asks) ? "sure calm" : "sure"} method="post" noValidate onSubmit={answer} aria-label={names[asks].replace("…", "")}>
          <p ref={question} tabIndex={-1}>
            <strong>
              {asks === "canceled" ? "Cancel this order?" : asks === "to_pay" ? "You cannot find the payment?" : `Did ${total} arrive?`}
            </strong>{" "}
            {asks === "canceled"
              ? `It stays canceled for good. Pieces that you count go back into your stock.${real.paid ? " The money must go back to the shopper." : ""}`
              : asks === "to_pay"
                ? "The shopper is asked to look at the number again. The order stays open."
                : "Say yes only if you saw it yourself. This cannot be taken back."}
          </p>
          {receives(asks) ? (
            <label>
              How much arrived ({order.currency})
              <input name="arrived" inputMode="decimal" defaultValue={money(order.total_minor)} maxLength={10} autoComplete="off" aria-invalid={wrong ? true : undefined} aria-describedby={wrong ? "wrong" : undefined} />
              {wrong && <span id="wrong" role="alert" className="problem">{wrong}</span>}
            </label>
          ) : (
            <label>
              Message to the shopper (only if you want)
              <input name="note" maxLength={200} autoComplete="off" />
            </label>
          )}
          <div className="does">
            <button type="submit" className={asks === "canceled" ? "danger" : undefined} disabled={busy}>
              {asks === "canceled" ? "Yes, cancel it" : asks === "to_pay" ? "Ask the shopper" : "Yes, it arrived"}
            </button>
            {asks === "delivered" && (
              <button type="button" className="quiet" disabled={busy} onClick={() => to("delivered", { paid: false })}>
                Delivered, but not paid
              </button>
            )}
            <button type="button" className="quiet" disabled={busy} onClick={() => (setAsks(null), setWrong(""))}>Go back</button>
          </div>
        </form>
      ) : (
        <div className="does">
          {choices.map((one, index) => (
            <button key={one} type="button" className={one === "canceled" ? "quiet danger" : index === 0 && step !== "delivered" ? undefined : "quiet"} disabled={busy} onClick={() => ask(one)}>
              {names[one]}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
