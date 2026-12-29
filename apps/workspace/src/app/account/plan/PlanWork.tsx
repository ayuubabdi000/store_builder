"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Plan } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";
import { priced } from "@/lib/money";

const NETWORKS: Record<string, string> = { eth: "Ethereum (ERC-20)", sol: "Solana", bsc: "BNB Smart Chain (BEP-20)", polygon: "Polygon", tron: "Tron (TRC-20)" };
const HAND = "hand";

/** Only the payment service itself, or the invented page of a copy without real money. */
const isPaymentPage = (url: string) => url.startsWith("https://chainpayments.io/") || url.startsWith(`${window.location.origin}/api/v1/pretend-payments/`);

/** Choosing a plan and how to pay. The money never goes through Store Builder. */
export function PlanWork({ plan, language }: { plan: Plan; language: Language }) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.plan;
  const [chosen, setChosen] = useState<string | null>(null);
  const [way, setWay] = useState<string | null>(null); // "hand", or a network and coin
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const waiting = plan.payments.find((one) => one.state === "waiting");
  const offer = plan.offers.find((one) => one.id === chosen);
  const coins = offer?.currency === "USD" ? plan.coins : [];
  const byHand = plan.how_to_pay !== null && !waiting;
  // With only one way there is nothing to choose.
  const only = coins.length === 0 && byHand ? HAND : null;
  const picked = only ?? way;
  const coin = coins.find((one) => `${one.chain}/${one.token}` === picked);

  async function sendByHand(event: FormEvent<HTMLFormElement>) {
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

  async function goToPage() {
    if (!offer || !coin) return;
    setBusy(true);
    const result = await callApi<Plan>("POST", "/account/plan/checkouts", { plan_id: offer.id, price_minor: offer.price_minor, ...coin });
    const url = result.ok ? result.data.checkout?.url : null;
    if (url && isPaymentPage(url)) {
      window.location.assign(url);
      return; // still busy, until the other page is there
    }
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    router.refresh();
  }

  if (waiting && plan.coins.length === 0) return <p className="notice" role="status">{fill(t.waiting, { name: waiting.name })}</p>;
  if (plan.checkout?.state === "seen" || plan.checkout?.state === "short") return null; // that one first
  if (plan.offers.length === 0) return <p className="hint">{t.noOffers}</p>;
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
              <input type="radio" name="plan" value={one.id} checked={chosen === one.id} onChange={() => { setChosen(one.id); setWay(null); setError(null); }} />
              <span>
                <strong>{one.name}</strong>:{" "}
                {fill(one.months === 1 ? t.forMonth : t.forMonths, { price: priced(one.price_minor, one.currency), months: String(one.months) })}
                <br />
                <span className="hint">{fill(plan.credits_on ? t.withCredits.a : t.a, Object.fromEntries(Object.entries({ ...one.limits, credits: one.credits ?? 0 }).map(([name, value]) => [name, String(value)])))}</span>
              </span>
            </label>
          ))}
        </fieldset>
        {offer && !only && (
          <fieldset>
            <legend>{t.wayTitle}</legend>
            {coins.map(({ chain, token }) => (
              <label key={`${chain}/${token}`} className="pick">
                <input type="radio" name="way" checked={picked === `${chain}/${token}`} onChange={() => { setWay(`${chain}/${token}`); setError(null); }} />
                <span>{fill(t.wayCoin, { coin: token.toUpperCase(), network: NETWORKS[chain] ?? chain })}</span>
              </label>
            ))}
            {byHand && (
              <label className="pick">
                <input type="radio" name="way" checked={picked === HAND} onChange={() => { setWay(HAND); setError(null); }} />
                <span>{t.wayHand}</span>
              </label>
            )}
          </fieldset>
        )}
        {offer && coin && (
          <>
            <p>{fill(t.coinText, { price: priced(offer.price_minor, offer.currency), coin: coin.token.toUpperCase() })}</p>
            <p className="notice"><strong>{fill(t.coinNetwork, { network: NETWORKS[coin.chain] ?? coin.chain })}</strong></p>
            <p className="hint">{fill(t.coinAdded, { coin: coin.token.toUpperCase() })} {t.coinHour}</p>
            {error && <Notice error={error} />}
            <div className="actions">
              <button type="button" disabled={busy} onClick={goToPage}>{busy ? all.form.busy : t.coinGo}</button>
            </div>
          </>
        )}
        {offer && picked === HAND && byHand && (
          <form onSubmit={sendByHand}>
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
    </>
  );
}
