"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Icon } from "@/components/Icon";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type ApiResult, type Order, type Orders, type OrderState } from "@/lib/api";
import { OrderCard } from "./OrderCard";

const PAGE = 25;
const SAID: Record<OrderState, string> = { new: "is new again.", done: "is done.", canceled: "is canceled." };

type Props = {
  path: string;
  list: Orders;
  /** Each with its ID, its name, and how many it has. */
  choices: [string, string, number][];
  chosen: string;
  by: "state" | "step"; // which word names the choice in the address
  page: number;
};

export function OrdersWork({ path, list, choices, chosen, by, page }: Props) {
  // A name that was looked for is never in the address of the page.
  const [found, setFound] = useState<{ text: string; page: number; list: Orders } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [said, setSaid] = useState("");
  const message = useRef<HTMLParagraphElement>(null);
  const field = useRef<HTMLInputElement>(null);

  // The card with the pressed button may be gone, so the keyboard goes to what happened.
  useEffect(() => {
    if (said) message.current?.focus();
  }, [said]);

  async function find(text: string, at = 1) {
    setError(null);
    if (!text) return setFound(null);
    const result = await callApi<Orders>("POST", `${path}/orders/search`, { text, page: at });
    if (result.ok) setFound({ text, page: at, list: result.data });
    else setError(result.error);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaid("");
    void find(String(new FormData(event.currentTarget).get("text")).trim());
  }

  async function changed(result: ApiResult<Order>) {
    setSaid(result.ok ? `Order ${result.data.number} ${SAID[result.data.state]}` : "");
    if (found) await find(found.text, found.page);
    setError(result.ok ? null : result.error);
  }

  function all() {
    setFound(null);
    if (field.current) field.current.value = "";
    field.current?.focus();
  }

  const shown = found?.list ?? list;
  const at = found?.page ?? page;
  const last = Math.max(1, Math.ceil(shown.total / PAGE));
  const go = (to: number, words: string) =>
    found ? (
      <button type="button" className="quiet" onClick={() => find(found.text, to)}>{words}</button>
    ) : (
      <Link className="pill light" href={`${path}/orders?${by}=${chosen}&page=${to}`}>{words}</Link>
    );

  return (
    <>
      <div className="tools">
        <nav className="choices" aria-label="Show">
          {choices.map(([id, name, count]) => (
            <Link
              key={id}
              href={`${path}/orders?${by}=${id}`}
              className="pill choice"
              prefetch={false}
              aria-current={!found && chosen === id ? "true" : undefined}
              onClick={() => (setFound(null), setSaid(""))}
            >
              {name} <b>{count}</b>
            </Link>
          ))}
        </nav>
        <form role="search" method="post" onSubmit={submit}>
          <input ref={field} name="text" type="search" maxLength={100} aria-label="Find an order" placeholder={by === "step" ? "Number, name, or phone" : "Number, name, or email"} autoComplete="off" />
          <button type="submit" className="quiet" aria-label="Find"><Icon name="search" /></button>
        </form>
      </div>
      {error && <Notice error={error} />}
      <p ref={message} role="status" tabIndex={-1} className="said">{said && <strong>{said}</strong>}</p>
      {found && (
        <p className="hint" role="status">
          {found.list.total === 1 ? "1 order" : `${found.list.total} orders`} found for “{found.text}”.{" "}
          <button type="button" className="quiet" onClick={all}>Show all again</button>
        </p>
      )}
      {shown.orders.length === 0 ? (
        <p className="empty">{found ? "Try a part of the name, or the number." : "There is nothing here at the moment."}</p>
      ) : (
        <ul className="order-cards">
          {shown.orders.map((order) => <OrderCard key={order.number} path={path} order={order} changed={changed} />)}
        </ul>
      )}
      {last > 1 && (
        <nav className="pages" aria-label="Pages">
          {at > 1 ? go(at - 1, "Newer orders") : <span />}
          <span>Page {at} of {last}</span>
          {at < last ? go(at + 1, "Older orders") : <span />}
        </nav>
      )}
    </>
  );
}
