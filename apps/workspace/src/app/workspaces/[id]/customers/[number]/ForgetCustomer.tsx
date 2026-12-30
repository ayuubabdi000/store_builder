"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

/** Deletes a shopper's name and email address everywhere in this store, for somebody who asks for it. */
export function ForgetCustomer({ path, number, orders }: { path: string; number: number; orders: number }) {
  const router = useRouter();
  const [asks, setAsks] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const no = useRef<HTMLButtonElement>(null);
  const begin = useRef<HTMLButtonElement>(null);
  const asked = useRef(false);

  useEffect(() => {
    if (asks) no.current?.focus();
    else if (asked.current) begin.current?.focus();
    asked.current = asks;
  }, [asks]);

  async function forget() {
    setBusy(true);
    setError(null);
    const result = await callApi<{ orders: number }>("POST", `${path}/customers/${number}/forget`);
    if (result.ok) {
      router.replace(`${path}/customers`);
      return router.refresh();
    }
    setBusy(false);
    setAsks(false);
    setError(result.error);
  }

  return (
    <section className="card forget" aria-labelledby="forget">
      <h2 id="forget">Forget this shopper</h2>
      <p>
        All details about this person disappear from {orders === 1 ? "this order" : orders === 2 ? "both orders" : `all ${orders} orders`}. The orders and their sums stay. The
        nightly copies of the database can keep the details for up to two more weeks.
      </p>
      {error && <Notice error={error} />}
      {asks ? (
        <div className="sure" role="group" aria-label="Forget this shopper">
          <p><strong>Forget this shopper?</strong> This cannot be undone.</p>
          <div className="does">
            <button type="button" className="danger" disabled={busy} onClick={forget}>Yes, forget</button>
            <button type="button" className="quiet" ref={no} disabled={busy} onClick={() => setAsks(false)}>No, keep them</button>
          </div>
        </div>
      ) : (
        <button type="button" className="quiet danger" ref={begin} onClick={() => setAsks(true)}>Forget this shopper…</button>
      )}
    </section>
  );
}
