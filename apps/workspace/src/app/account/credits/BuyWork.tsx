"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { PayWays } from "@/components/PayWays";
import { callApi, type Credits } from "@/lib/api";
import { fill, textsFor, type Language } from "@/lib/language";
import { priced } from "@/lib/money";

/** Buying more credits, in the same ways as a plan. */
export function BuyWork({ found, language }: { found: Credits; language: Language }) {
  const router = useRouter();
  const { credits: t, plan } = textsFor(language);
  const [open, setOpen] = useState(false);
  const { offer, checkout } = found;
  const waiting = found.payments.find((one) => one.state === "waiting");
  const note = waiting && <p className="notice" role="status">{fill(plan.waiting, { name: fill(t.pack, { credits: String(waiting.credits) }) })}</p>;
  if (!offer || checkout?.state === "seen" || checkout?.state === "short" || (waiting && found.coins.length === 0)) return note ?? null;
  const values = { credits: String(offer.credits), price: priced(offer.price_minor, offer.currency) };
  const { credits, price_minor, currency } = offer;
  return (
    <>
      {note}
      <section className="card" aria-labelledby="buy">
        <h2 id="buy">{t.buyTitle}</h2>
        <p><strong>{fill(t.buyWhat, values)}</strong> {t.buyRules}</p>
        {open ? (
          <PayWays
            price={offer}
            coins={found.coins}
            howToPay={waiting ? null : found.how_to_pay}
            reason={found.reason}
            language={language}
            coinText={t.coinText}
            byHand={async (reference) => {
              const result = await callApi<Credits>("POST", "/account/credits/payments", { credits, price_minor, currency, reference });
              if (result.ok) setOpen(false);
              return result;
            }}
            openPage={(coin) => callApi<Credits>("POST", "/account/credits/checkouts", { credits, price_minor, ...coin })}
            after={() => router.refresh()}
          />
        ) : (
          <div className="actions">
            <button type="button" onClick={() => setOpen(true)}>{fill(t.buy, values)}</button>
          </div>
        )}
      </section>
    </>
  );
}
