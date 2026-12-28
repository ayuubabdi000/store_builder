"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useTransition, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { When } from "@/components/When";
import { callApi, type ApiError, type HelpRequest, type Order } from "@/lib/api";
import { minor, money, priced } from "@/lib/money";

type Props = {
  path: string;
  order: Pick<Order, "number" | "revision">;
  request: HelpRequest;
  currency: string;
  owed: boolean; // money of this order still has to go back
};
type Asks = "money" | "replace" | "refuse";

/** The owner's yes or no to a request for help, and later its end. */
export function HelpAnswer({ path, order, request, currency, owed }: Props) {
  const router = useRouter();
  const [asks, setAsks] = useState<Asks | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [wrong, setWrong] = useState<{ sum?: string; reply?: string }>({});
  const [sending, setSending] = useState(false);
  const [refreshing, refresh] = useTransition(); // until the page has the new state
  const busy = sending || refreshing;
  const question = useRef<HTMLParagraphElement>(null);
  const { state, way, most_minor: most } = request;
  const sum = request.money_minor === null ? "" : priced(request.money_minor, currency);

  useEffect(() => {
    if (asks) question.current?.focus();
  }, [asks]);

  async function send(body: Record<string, unknown>) {
    setSending(true);
    setError(null);
    const result = await callApi("POST", `${path}/orders/${order.number}/requests/${request.id}`, { revision: order.revision, ...body });
    setSending(false);
    if (result.ok) setAsks(null);
    else setError(result.error);
    refresh(() => router.refresh());
  }

  function answer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = new FormData(event.currentTarget);
    const reply = String(typed.get("reply")).trim();
    if (asks === "refuse") {
      if (reply.length < 3) return setWrong({ reply: "Write why. The shopper reads it." });
      return void send({ do: "refuse", reply });
    }
    if (asks === "replace") return void send({ do: "accept", way: "replace", reply });
    const back = minor(String(typed.get("sum")));
    if (!(back > 0) || back > most) return setWrong({ sum: `Write a sum up to ${priced(most, currency)}.` });
    void send({ do: "accept", way: "money", money_minor: back, reply });
  }

  const begin = (what: Asks) => (setWrong({}), setError(null), setAsks(what));
  if (state === "refused" || state === "finished")
    return (
      <>
        <p>
          <strong>{state === "refused" ? "You said no." : way === "money" ? `Finished. ${sum} went back.` : "Finished. You gave a new product."}</strong>{" "}
          {request.back_to_stock && "The pieces are in your stock again. "}
          <span className="hint"><When at={request.finished_at ?? request.answered_at!} /></span>
        </p>
        {request.reply && <p className="address lines">You wrote: “{request.reply}”</p>}
      </>
    );
  if (state === "accepted")
    return (
      <div className="order-does">
        {error && <Notice error={error} />}
        <p>
          <strong>{way === "money" ? `You said yes: ${sum} goes back.` : "You said yes: the shopper gets a new product."}</strong>{" "}
          {way === "money" && owed
            ? "Send the money, and note it under “Money to return”."
            : "Finish it once everything is done. Did you get the old pieces back, and can you sell them again?"}
        </p>
        {!(way === "money" && owed) && (
          <div className="does">
            <button type="button" disabled={busy} onClick={() => send({ do: "finish", back_to_stock: false })}>Finish it</button>
            <button type="button" className="quiet" disabled={busy} onClick={() => send({ do: "finish", back_to_stock: true })}>
              Finish it, and put the pieces back into my stock
            </button>
          </div>
        )}
      </div>
    );
  return (
    <div className="order-does">
      {error && <Notice error={error} />}
      {asks ? (
        <form className="sure calm" method="post" noValidate onSubmit={answer} aria-label="Answer">
          <p ref={question} tabIndex={-1}>
            <strong>{asks === "money" ? "Send money back?" : asks === "replace" ? "Give a new product?" : "Say no?"}</strong>{" "}
            {asks === "money"
              ? "You send it yourself, from your own phone or bank."
              : asks === "replace"
                ? "If you count your pieces, the new one is taken from your stock now."
                : "The shopper can still write to you, or report the order."}
          </p>
          {asks === "money" && (
            <label>
              How much goes back ({currency})
              <input name="sum" inputMode="decimal" defaultValue={money(most)} maxLength={10} autoComplete="off" aria-invalid={wrong.sum ? true : undefined} aria-describedby={wrong.sum ? "bad-sum" : undefined} />
              {wrong.sum && <span id="bad-sum" role="alert" className="problem">{wrong.sum}</span>}
            </label>
          )}
          <label>
            {asks === "refuse" ? "Why? The shopper reads it" : "What should the shopper do now? (only if you want)"}
            <textarea name="reply" maxLength={500} rows={3} aria-invalid={wrong.reply ? true : undefined} aria-describedby={wrong.reply ? "bad-reply" : undefined} />
            {wrong.reply && <span id="bad-reply" role="alert" className="problem">{wrong.reply}</span>}
          </label>
          <div className="does">
            <button type="submit" disabled={busy}>{asks === "refuse" ? "Say no" : "Say yes"}</button>
            <button type="button" className="quiet" disabled={busy} onClick={() => setAsks(null)}>Go back</button>
          </div>
        </form>
      ) : (
        <div className="does">
          {most > 0 && <button type="button" disabled={busy} onClick={() => begin("money")}>Yes, money back…</button>}
          <button type="button" className={most > 0 ? "quiet" : undefined} disabled={busy} onClick={() => begin("replace")}>Yes, a new product…</button>
          <button type="button" className="quiet" disabled={busy} onClick={() => begin("refuse")}>No…</button>
        </div>
      )}
    </div>
  );
}
