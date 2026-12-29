"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { PayWays } from "@/components/PayWays";
import { callApi, type Plan } from "@/lib/api";
import { fill, textsFor, type Language } from "@/lib/language";
import { priced } from "@/lib/money";

/** Choosing a plan and how to pay. The money never goes through Store Builder. */
export function PlanWork({ plan, language }: { plan: Plan; language: Language }) {
  const router = useRouter();
  const t = textsFor(language).plan;
  const [chosen, setChosen] = useState<string | null>(null);
  const waiting = plan.payments.find((one) => one.state === "waiting");
  const offer = plan.offers.find((one) => one.id === chosen);

  if (waiting && plan.coins.length === 0) return <p className="notice" role="status">{fill(t.waiting, { name: waiting.name })}</p>;
  if (plan.checkout?.state === "seen" || plan.checkout?.state === "short") return null; // that one first
  // Without room, the note above has said why.
  if (plan.offers.length === 0) return plan.room === "none" ? null : <p className="hint">{t.noOffers}</p>;
  return (
    <>
      {waiting && <p className="notice" role="status">{fill(t.waiting, { name: waiting.name })}</p>}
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
                <span className="hint">{fill(plan.credits_on || (plan.credits_from && one.credits) ? t.withCredits.a : t.a, Object.fromEntries(Object.entries({ ...one.limits, credits: one.credits ?? 0 }).map(([name, value]) => [name, String(value)])))}</span>
              </span>
            </label>
          ))}
        </fieldset>
        {offer && (
          <PayWays
            key={offer.id}
            price={offer}
            coins={offer.currency === "USD" ? plan.coins : []}
            howToPay={waiting ? null : plan.how_to_pay}
            reason={plan.reason}
            language={language}
            coinText={t.coinText}
            byHand={async (reference) => {
              const result = await callApi<Plan>("POST", "/account/plan/payments", { plan_id: offer.id, price_minor: offer.price_minor, currency: offer.currency, reference });
              if (result.ok) setChosen(null);
              return result;
            }}
            openPage={(coin) => callApi<Plan>("POST", "/account/plan/checkouts", { plan_id: offer.id, price_minor: offer.price_minor, ...coin })}
            after={() => router.refresh()}
          />
        )}
      </section>
    </>
  );
}
