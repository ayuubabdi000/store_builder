"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Plan } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";
import { priced } from "@/lib/money";

/** Choosing a plan. The owner pays outside of Store Builder, and only says here that it is done. */
export function PlanWork({ plan, language }: { plan: Plan; language: Language }) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.plan;
  const [chosen, setChosen] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const waiting = plan.payments.find((one) => one.state === "waiting");
  const offer = plan.offers.find((one) => one.id === chosen);

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!offer) return;
    const reference = String(new FormData(event.currentTarget).get("reference")).trim();
    setBusy(true);
    const result = await callApi<Plan>("POST", "/account/plan/payments", {
      plan_id: offer.id,
      price_minor: offer.price_minor,
      currency: offer.currency,
      reference,
    });
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    if (!result.ok) return;
    setChosen(null);
    router.refresh();
  }

  if (waiting) return <p className="notice" role="status">{fill(t.waiting, { name: waiting.name })}</p>;
  if (plan.offers.length === 0) return <p className="hint">{t.noOffers}</p>;
  return (
    <section className="card" aria-labelledby="choose">
      <h2 id="choose">{t.choose}</h2>
      {plan.state === "runs" && <p className="hint">{t.early}</p>}
      <fieldset>
        <legend className="hidden-label">{t.choose}</legend>
        {plan.offers.map((one) => (
          <label key={one.id} className="pick">
            <input type="radio" name="plan" value={one.id} checked={chosen === one.id} onChange={() => setChosen(one.id)} />
            <span>
              <strong>{one.name}</strong>:{" "}
              {fill(one.months === 1 ? t.forMonth : t.forMonths, { price: priced(one.price_minor, one.currency), months: String(one.months) })}
              <br />
              <span className="hint">{fill(t.a, Object.fromEntries(Object.entries(one.limits).map(([name, value]) => [name, String(value)])))}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {offer && (
        <form onSubmit={send}>
          <h3>{t.howTitle}</h3>
          <p>{t.how}</p>
          <p className="address lines"><strong>{plan.how_to_pay}</strong></p>
          <p>{t.reason} <strong>{plan.reason}</strong></p>
          <label htmlFor="reference">{t.reference}</label>
          <input id="reference" name="reference" required minLength={4} maxLength={60} autoComplete="off" aria-describedby="reference-hint" />
          <p id="reference-hint" className="hint">{t.referenceHint}</p>
          {error && <Notice error={error} />}
          <div className="actions">
            <button type="submit" disabled={busy}>{busy ? all.form.busy : t.send}</button>
          </div>
        </form>
      )}
    </section>
  );
}
