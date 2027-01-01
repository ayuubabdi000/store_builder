"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { PayWays } from "@/components/PayWays";
import { PlanFacts } from "@/components/PlanFacts";
import { PowerKinds } from "@/components/PowerKinds";
import { callApi, type ApiError, type Plan } from "@/lib/api";
import { factsOf, powerOf } from "@/lib/facts";
import { explain, fill, textsFor, type Language } from "@/lib/language";

/** Reserved power that is not there cannot be bought, but we can hear that somebody wants it. */
function NotYet({ language }: { language: Language }) {
  const all = textsFor(language);
  const t = all.plan.power;
  const [asked, setAsked] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function ask() {
    setBusy(true);
    const result = await callApi("POST", "/account/power/ask");
    setBusy(false);
    setAsked(result.ok);
    setError(result.ok ? null : explain(all, result.error));
  }

  return (
    <div className="notice">
      <p>{t.notYetText}</p>
      {error && <Notice error={error} />}
      <p role="status">{asked && <strong>{t.asked}</strong>}</p>
      {!asked && <button type="button" className="quiet" disabled={busy} onClick={ask}>{t.ask}</button>}
    </div>
  );
}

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
        <p><strong>{t.power.rule}</strong></p>
        {plan.state === "runs" && <p className="hint">{t.early}</p>}
        <fieldset>
          <legend className="hidden-label">{t.choose}</legend>
          <div className="plan-cards">
            {plan.offers.map((one) => (
              <label key={one.id} className="plan-card pick">
                <input type="radio" name="plan" value={one.id} checked={chosen === one.id} onChange={() => setChosen(one.id)} />
                <PlanFacts offer={one} facts={[...factsOf(t.facts, one.limits, plan.credits_on || plan.credits_from ? one.credits : null, look), powerOf(t.power, one)]} words={t} />
              </label>
            ))}
          </div>
        </fieldset>
        <PowerKinds words={t.power} />
        {offer?.reserved_room === "not_yet" && <NotYet language={language} />}
        {offer && offer.reserved_room !== "not_yet" && (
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
