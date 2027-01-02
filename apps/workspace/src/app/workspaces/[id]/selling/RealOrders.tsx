"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Selling } from "@/lib/api";
import { date } from "@/lib/texts";

/** Whether the store takes real orders, and what is missing for it. */
export function RealOrders({ path, selling }: { path: string; selling: Selling }) {
  const router = useRouter();
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [sure, setSure] = useState(false);
  const { real, missing } = selling;
  const state = real?.state;

  async function send(method: string, target: string) {
    setBusy(true);
    setError(null);
    const result = await callApi(method, `${path}/selling${target}`);
    setBusy(false);
    setSure(false);
    if (!result.ok) setError(result.error);
    router.refresh();
  }

  const todo: Record<Selling["missing"][number], React.ReactNode> = {
    email: <Link href="/account">Confirm your email address</Link>,
    phone: <Link href={`${path}/deploy#contact`}>Add a phone number to your contact</Link>,
    method: <a href="#methods">Say how shoppers pay you</a>,
    delivery: <a href="#delivery">Say where you deliver, or where products are collected</a>,
    returns: <a href="#delivery">Write a few words about returns</a>,
  };

  return (
    <section className="card" aria-labelledby="real">
      <h2 id="real">Real orders</h2>
      {error && <Notice error={error} />}
      {state === "given" ? (
        <p className="success">
          {selling.takes === "real" ? (
            <><strong>Your store takes real orders.</strong> Shoppers pay you, and you find their orders under “Orders”.</>
          ) : (
            <>
              <strong>Your store may take real orders.</strong> Shoppers see it once you <Link href={`${path}/preview`}>update your store</Link>{" "}
              and publish it. That costs no credits.
            </>
          )}
        </p>
      ) : state === "asked" ? (
        <p className="success">
          <strong>You asked on {date(real!.asked_at!)}.</strong> Somebody looks at your store, and you find the answer here. Until then,
          every order stays a test.
        </p>
      ) : (
        <>
          {real?.reason && (
            <p className="notice">
              <strong>{state === "stopped" ? "Real orders were stopped." : "Not yet."}</strong> {real.reason}
            </p>
          )}
          <p>Your store takes only test orders now. Ask for real ones when everything here is ready. Somebody looks at each store first.</p>
          {missing.length > 0 && (
            <>
              <p><strong>Still missing:</strong></p>
              <ul className="plain">
                {missing.map((one) => <li key={one}>{todo[one]}</li>)}
              </ul>
            </>
          )}
        </>
      )}
      <div className="actions">
        {state !== "given" && state !== "asked" && (
          <button type="button" disabled={busy || missing.length > 0} onClick={() => send("POST", "/ask")}>
            Ask for real orders
          </button>
        )}
        {(state === "given" || state === "asked") &&
          (sure ? (
            <>
              <button type="button" className="danger" disabled={busy} onClick={() => send("DELETE", "/real")}>
                {state === "given" ? "Yes, stop real orders" : "Yes, take it back"}
              </button>
              <button type="button" className="quiet" onClick={() => setSure(false)}>Cancel</button>
            </>
          ) : (
            <button type="button" className="quiet danger" onClick={() => setSure(true)}>
              {state === "given" ? "Stop real orders…" : "Take my question back…"}
            </button>
          ))}
      </div>
    </section>
  );
}
