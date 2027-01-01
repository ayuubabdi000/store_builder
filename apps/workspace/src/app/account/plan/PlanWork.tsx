"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { PayWays } from "@/components/PayWays";
import { PlanFacts } from "@/components/PlanFacts";
import { callApi, type Plan } from "@/lib/api";
import { factsOf } from "@/lib/facts";
import { fill, textsFor, type Language } from "@/lib/language";

/** Choosing a plan and how to pay. The money never goes through Store Builder. `look`: what one change of the look costs. */
export function PlanWork({ plan, look, language }: { plan: Plan; look?: number; language: Language }) {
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
          <div className="plan-cards">
            {plan.offers.map((one) => (
              <label key={one.id} className="plan-card pick">
                <input type="radio" name="plan" value={one.id} checked={chosen === one.id} onChange={() => setChosen(one.id)} />
                <PlanFacts offer={one} facts={factsOf(t.facts, one.limits, plan.credits_on || plan.credits_from ? one.credits : null, look)} words={t} />
              </label>
            ))}
          </div>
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
