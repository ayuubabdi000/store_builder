"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { Chart } from "@/components/Chart";
import { Notice } from "@/components/Notice";
import { When } from "@/components/When";
import { callApi, type ApiError, type Overview } from "@/lib/api";
import { priced } from "@/lib/money";
import { said } from "@/lib/texts";
import { PlaceTag } from "../orders/OrderCard";
import { VisitorsCard } from "./VisitorsCard";

type Period = 7 | 30;

/** A day such as 2026-12-27, whatever the time zone is. */
const orders = (count: number) => (count === 1 ? "1 order" : `${count} orders`);

/** Short enough to stand above a bar on a phone. Only a currency with a sign, such as $, is named. */
function brief(minor: number, currency: string) {
  const parts = new Intl.NumberFormat("en", {
    style: "currency", currency, currencyDisplay: "narrowSymbol", notation: "compact", minimumFractionDigits: 0, maximumSignificantDigits: 3,
  }).formatToParts(minor / 100);
  return parts.filter((part) => part.type !== "literal" && (part.type !== "currency" || part.value.length === 1)).map((part) => part.value).join("");
}

/** `real`: shoppers can really pay. The children say what is missing for that. */
export function OverviewWork({ path, real, children }: { path: string; real: boolean; children?: ReactNode }) {
  const [days, setDays] = useState<Period>(7);
  const [seen, setSeen] = useState<Overview | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  // Only the browser knows when a day begins for this person.
  useEffect(() => {
    let left = false;
    const ask = (zone: string) => callApi<Overview>("GET", `${path}/overview?days=${days}&zone=${encodeURIComponent(zone)}`);
    void (async () => {
      const here = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      let result = await ask(here);
      if (!result.ok && result.error.code === "invalid_input") result = await ask("UTC");
      if (left) return;
      setError(result.ok ? null : result.error);
      if (result.ok) setSeen(result.data);
    })();
    return () => {
      left = true;
    };
  }, [path, days]);

  return (
    <>
      <div className="title-row">
        <h1>Dashboard</h1>
        {seen && (seen.published || seen.latest.length > 0) && (
          <div className="choices" role="group" aria-label="Days">
            {([7, 30] as const).map((one) => (
              <button key={one} type="button" className="choice" aria-pressed={days === one} onClick={() => setDays(one)}>
                Last {one} days
              </button>
            ))}
          </div>
        )}
      </div>
      {error && <Notice error={error} />}
      {children}
      {seen === null ? (
        !error && <p role="status">One moment…</p>
      ) : seen.latest.length === 0 ? (
        <Beginning path={path} published={seen.published} real={real} />
      ) : (
        <Numbers path={path} seen={seen} />
      )}
      <VisitorsCard path={path} days={days} />
    </>
  );
}

function Beginning({ path, published, real }: { path: string; published: boolean; real: boolean }) {
  return (
    <section className="card" aria-labelledby="first">
      <h2 id="first">{published ? "Your first order" : "Publish your store first"}</h2>
      <p>
        {published && real
          ? "There are no orders yet. Send your store’s address to people who could like it."
          : published
          ? "There are no orders yet. Make the first one yourself: open your store, put a product into the cart, and place a test order. Nobody pays, and nothing is shipped."
          : "Your sales and orders appear here once shoppers can open your store."}
      </p>
      <Link className="pill" href={`${path}/deploy`}>{published ? "Go to my store’s address" : "Publish my store"}</Link>
    </section>
  );
}

function Numbers({ path, seen }: { path: string; seen: Overview }) {
  const money = (minor: number) => priced(minor, seen.currency ?? "USD");
  const { days, sales, by_day: list, best_sellers: best, attention } = seen;
  const more = sales.now - sales.before;
  const compared =
    seen.orders.before === 0
      ? `There were no orders in the ${days} days before.`
      : more === 0
        ? `That is as much as in the ${days} days before.`
        : `That is ${money(Math.abs(more))} ${more > 0 ? "more" : "less"} than in the ${days} days before.`;
  const some = (count: number, one: string, many: string) => (count === 1 ? `1 ${one}` : `${count} ${many}`);
  const { waiting } = attention;
  const slow = waiting?.slow_requests ?? 0;
  const help = {
    count: waiting?.requests ?? 0, to: "orders?step=requests", act: "Answer",
    what: some(waiting?.requests ?? 0, "request for help", "requests for help") + (slow ? `, ${slow} for more than 3 days` : ""),
  };
  const needs = [
    ...(slow ? [help] : []), // somebody has waited too long, so it comes first
    { count: waiting?.to_check ?? 0, to: "orders?step=to_check", what: some(waiting?.to_check ?? 0, "payment to check", "payments to check") + (waiting?.late ? `, ${waiting.late} for a long time` : ""), act: "Compare it" },
    { count: waiting?.to_deliver ?? 0, to: "orders?step=to_deliver", what: some(waiting?.to_deliver ?? 0, "order to deliver", "orders to deliver"), act: "Look at it" },
    { count: waiting?.to_return ?? 0, to: "orders?step=to_return", what: `Money to return for ${some(waiting?.to_return ?? 0, "order", "orders")}`, act: "Send it back" },
    ...(slow ? [] : [help]),
    { count: attention.new_orders, to: "orders?state=new", what: some(attention.new_orders, "new order", "new orders"), act: attention.new_orders === 1 ? "Work on it" : "Work on them" },
    { count: attention.sold_out, to: "stock", what: some(attention.sold_out, "product is sold out", "products are sold out"), act: "Look at the stock" },
    { count: attention.almost_sold_out, to: "stock", what: some(attention.almost_sold_out, "product is almost sold out", "products are almost sold out"), act: "Look at the stock" },
  ].filter((one) => one.count > 0);
  return (
    <>
      <section className="week" aria-labelledby="sales">
        <div role="status">
          <h2 id="sales">
            {seen.orders.now === 0 ? `No sales in the last ${days} days.` : `You sold ${money(sales.now)} with ${orders(seen.orders.now)}.`}
          </h2>
          <p>{compared} {seen.tests ? "All of it is a test: nobody paid." : "Only paid orders count."}</p>
        </div>
        {seen.orders.now > 0 && <Chart
          title={`Sales in the last ${days} days`}
          columns={["Day", "Sales", "Orders"]}
          bars={list.map((one, index) => ({
            name: said(one.day, { month: "long", day: "numeric" }),
            short:
              index === list.length - 1 ? "Today"
              : days === 7 ? said(one.day, { weekday: "short" })
              : index % 7 === 1 ? said(one.day, { month: "short", day: "numeric" })
              : "",
            value: one.sales,
            label: brief(one.sales, seen.currency ?? "USD"),
            words: money(one.sales),
            more: orders(one.orders),
          }))}
        />}
      </section>
      <div className="two">
        <section className="card" aria-labelledby="needs">
          <h2 id="needs">What needs you</h2>
          {needs.length === 0 ? (
            <p>Nothing. Everything is done.</p>
          ) : (
            <ul className="needs">
              {needs.map(({ to, what, act }) => (
                <li key={what}><Link href={`${path}/${to}`}><span>{what}</span><span>{act}</span></Link></li>
              ))}
            </ul>
          )}
        </section>
        <section className="card" aria-labelledby="best">
          <h2 id="best">Best sellers</h2>
          {best.length === 0 ? (
            <p>Nothing was sold in the last {days} days.</p>
          ) : (
            <ol className="best">
              {best.map((one) => (
                <li key={one.product_id}>
                  <strong>{one.name}</strong>
                  <span>{one.pieces} sold</span>
                  <span className="track" aria-hidden="true"><i style={{ width: `${(one.pieces / best[0]!.pieces) * 100}%` }} /></span>
                </li>
              ))}
            </ol>
          )}
        </section>
        <section className="card whole" aria-labelledby="latest">
          <h2 id="latest">Latest orders</h2>
          <table className="bill">
            <thead>
              <tr><th scope="col">Order</th><th scope="col">State</th><th scope="col">Total</th></tr>
            </thead>
            <tbody>
              {seen.latest.map((one) => (
                <tr key={one.number}>
                  <th scope="row">
                    <Link href={`${path}/orders/${one.number}`} prefetch={false}>Order {one.number}</Link>
                    <span className="hint"><When at={one.created_at} /></span>
                  </th>
                  <td><PlaceTag state={one.state} step={one.step} /></td>
                  <td>{money(one.total_minor)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </>
  );
}
