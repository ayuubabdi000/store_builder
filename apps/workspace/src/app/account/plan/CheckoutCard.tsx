"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Plan } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";

type Props = { checkout: NonNullable<Plan["checkout"]>; language: Language; buys?: "plan" | "credits"; name?: string };

const AGAIN = 10_000; // milliseconds between looks, while something can still arrive

/** How far a payment is. It never says "paid" by itself: that is only shown once the plan runs. */
export function CheckoutCard({ checkout, language, buys = "plan", name = checkout.name }: Props) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.plan;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [time, setTime] = useState("");
  const goes = checkout.state === "open" || checkout.state === "seen" || checkout.state === "short";

  // The clock of the person, which the server does not know.
  useEffect(() => {
    setTime(new Date(checkout.expires_at).toLocaleTimeString(language, { hour: "2-digit", minute: "2-digit" }));
  }, [checkout.expires_at, language]);

  useEffect(() => {
    if (!goes) return;
    const timer = setInterval(() => document.visibilityState === "visible" && router.refresh(), AGAIN);
    return () => clearInterval(timer);
  }, [goes, router]);

  async function look() {
    setBusy(true);
    const result = await callApi("POST", `/account/${buys}/checkouts/look`);
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    router.refresh();
  }

  const values = {
    name,
    time,
    coin: checkout.token.toUpperCase(),
    due: checkout.due,
    received: checkout.received ?? "0",
    why: checkout.why ?? "",
  };
  return (
    <section className="card" aria-label={t.before}>
      <p role="status">{fill(t.checkout[checkout.state], values)}</p>
      {error && <Notice error={error} />}
      {goes && (
        <div className="actions">
          {checkout.url && <a className="pill" href={checkout.url} rel="noreferrer">{t.checkoutGo}</a>}
          <button type="button" className="quiet" disabled={busy} onClick={look}>{t.checkoutLook}</button>
        </div>
      )}
    </section>
  );
}
