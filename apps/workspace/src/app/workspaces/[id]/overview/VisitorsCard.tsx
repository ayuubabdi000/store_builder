"use client";

import { useEffect, useState } from "react";
import { Chart } from "@/components/Chart";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Visitors } from "@/lib/api";

const PERIODS = [7, 30, 90] as const;
const said = (day: string, how: Intl.DateTimeFormatOptions) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en", { ...how, timeZone: "UTC" });
const people = (count: number) => (count === 1 ? "1 person" : `${count} people`);

/** Says in one sentence where people stop. Below 20 visitors, chance is stronger than any reason. */
function advice({ visitors, looked, carts, orders }: Visitors): string {
  if (visitors === 0) return "Nobody came yet. Send the address of your store to people who could like it.";
  if (visitors < 20) return "Few people came. More visitors help most now: send your address to more people.";
  if (looked * 4 < visitors) return "Many people came, but few opened a product. Better photos and names on your first page could help.";
  if (carts * 20 < looked) return "People look at products, but rarely put one into the cart. Look at prices, photos, and texts.";
  if (orders * 3 < carts) return "People fill the cart, but many do not order. Look at the price of the delivery, and at the ways to pay.";
  return "Of the people who come, many order. More visitors would help most now.";
}

/** How many people looked, and how far they went. */
export function VisitorsCard({ path }: { path: string }) {
  const [days, setDays] = useState<(typeof PERIODS)[number]>(7);
  const [seen, setSeen] = useState<Visitors | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let left = false;
    void callApi<Visitors>("GET", `${path}/visitors?days=${days}`).then((result) => {
      if (left) return;
      setError(result.ok ? null : result.error);
      if (result.ok) setSeen(result.data);
    });
    return () => {
      left = true;
    };
  }, [path, days]);

  const steps = seen && ([
    ["Came to your store", seen.visitors],
    ["Opened a product", seen.looked],
    ["Put something into the cart", seen.carts],
    ["Ordered", seen.orders],
  ] as const);

  return (
    <section className="card visitors" aria-labelledby="visitors">
      <div className="title-row">
        <h2 id="visitors">Visitors</h2>
        <div className="choices" role="group" aria-label="Days of visitors">
          {PERIODS.map((one) => (
            <button key={one} type="button" className="choice" aria-pressed={days === one} onClick={() => setDays(one)}>{one} days</button>
          ))}
        </div>
      </div>
      {error && <Notice error={error} />}
      {!seen || !steps ? (
        !error && <p role="status">One moment…</p>
      ) : (
        <>
          <p role="status"><strong>{people(seen.visitors)} in the last {seen.days} days.</strong> {advice(seen)}</p>
          {seen.visitors > 0 && (
            <>
              <Chart
                title={`Visitors in the last ${seen.days} days`}
                columns={["Day", "Visitors", "Opened a product"]}
                bars={seen.by_day.map((one, index) => ({
                  name: said(one.day, { month: "long", day: "numeric" }),
                  short:
                    index === seen.by_day.length - 1 ? "Today"
                    : seen.days === 7 ? said(one.day, { weekday: "short" })
                    : index % (seen.days === 30 ? 7 : 30) === 1 ? said(one.day, { month: "short", day: "numeric" })
                    : "",
                  value: one.visitors,
                  label: String(one.visitors),
                  words: String(one.visitors),
                  more: String(one.looked),
                }))}
              />
              <ol className="best">
                {steps.map(([name, count]) => (
                  <li key={name}>
                    <strong>{name}</strong>
                    <span>{people(count)}</span>
                    <span className="track" aria-hidden="true"><i style={{ width: `${(count / seen.visitors) * 100}%` }} /></span>
                  </li>
                ))}
              </ol>
            </>
          )}
          {seen.opened.length > 0 && (
            <>
              <h3>Opened most</h3>
              <ul className="plain-list">
                {seen.opened.map((one) => <li key={one.name}><strong>{one.name}</strong><span>{people(one.visitors)}</span></li>)}
              </ul>
            </>
          )}
          <p className="hint">
            Everybody counts once a day. Nobody is followed, so these numbers are not exact: whoever uses two devices counts twice. A day begins at
            midnight in world time (UTC).
          </p>
        </>
      )}
    </section>
  );
}
