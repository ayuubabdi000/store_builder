"use client";

import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import type { ApiError, ApiResult } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";
import { priced } from "@/lib/money";

const NETWORKS: Record<string, string> = { eth: "Ethereum (ERC-20)", sol: "Solana", bsc: "BNB Smart Chain (BEP-20)", polygon: "Polygon", tron: "Tron (TRC-20)" };
const HAND = "hand";
type Coin = { chain: string; token: string };
type Answer = ApiResult<{ checkout: { url: string | null } | null }>;

/** Only the payment service itself, or the invented page of a copy without real money. */
const isPaymentPage = (url: string) => url.startsWith("https://chainpayments.io/") || url.startsWith(`${window.location.origin}/api/v1/pretend-payments/`);

type Props = {
  price: { price_minor: number; currency: string };
  coins: Coin[];
  /** Whom to pay by hand, or null if that is not possible now. */
  howToPay: string | null;
  reason: string;
  language: Language;
  /** What happens after paying with a coin. It has a place for {price} and {coin}. */
  coinText: string;
  byHand: (reference: string) => Promise<ApiResult<unknown>>;
  openPage: (coin: Coin) => Promise<Answer>;
  /** After each answer that does not lead to another page. */
  after: () => void;
};

/** How to pay for a plan, or for more credits. The money never goes through Store Builder. */
export function PayWays({ price, coins, howToPay, reason, language, coinText, byHand, openPage, after }: Props) {
  const all = textsFor(language);
  const t = all.plan;
  const [way, setWay] = useState<string | null>(null); // "hand", or a network and coin
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  // With only one way there is nothing to choose.
  const only = coins.length === 0 && howToPay !== null ? HAND : null;
  const picked = only ?? way;
  const coin = coins.find((one) => `${one.chain}/${one.token}` === picked);

  async function sendByHand(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reference = String(new FormData(event.currentTarget).get("reference")).trim();
    setBusy(true);
    const result = await byHand(reference);
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    if (result.ok) after();
  }

  async function goToPage() {
    if (!coin) return;
    setBusy(true);
    const result = await openPage(coin);
    const url = result.ok ? result.data.checkout?.url : null;
    if (url && isPaymentPage(url)) {
      window.location.assign(url);
      return; // still busy, until the other page is there
    }
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    after();
  }

  return (
    <>
      {!only && (
        <fieldset>
          <legend>{t.wayTitle}</legend>
          {coins.map(({ chain, token }) => (
            <label key={`${chain}/${token}`} className="pick">
              <input type="radio" name="way" checked={picked === `${chain}/${token}`} onChange={() => { setWay(`${chain}/${token}`); setError(null); }} />
              <span>{fill(t.wayCoin, { coin: token.toUpperCase(), network: NETWORKS[chain] ?? chain })}</span>
            </label>
          ))}
          {howToPay !== null && (
            <label className="pick">
              <input type="radio" name="way" checked={picked === HAND} onChange={() => { setWay(HAND); setError(null); }} />
              <span>{t.wayHand}</span>
            </label>
          )}
        </fieldset>
      )}
      {coin && (
        <>
          <p>{fill(coinText, { price: priced(price.price_minor, price.currency), coin: coin.token.toUpperCase() })}</p>
          <p className="notice"><strong>{fill(t.coinNetwork, { network: NETWORKS[coin.chain] ?? coin.chain })}</strong></p>
          <p className="hint">{fill(t.coinAdded, { coin: coin.token.toUpperCase() })} {t.coinHour}</p>
          {error && <Notice error={error} />}
          <div className="actions">
            <button type="button" disabled={busy} onClick={goToPage}>{busy ? all.form.busy : t.coinGo}</button>
          </div>
        </>
      )}
      {picked === HAND && howToPay !== null && (
        <form onSubmit={sendByHand}>
          <h3>{t.howTitle}</h3>
          <p>{t.how}</p>
          <p className="address lines"><strong>{howToPay}</strong></p>
          <p>{t.reason} <strong>{reason}</strong></p>
          <label htmlFor="reference">{t.reference}</label>
          <input id="reference" name="reference" required minLength={4} maxLength={60} autoComplete="off" aria-describedby="reference-hint" />
          <p id="reference-hint" className="hint">{t.referenceHint}</p>
          {error && <Notice error={error} />}
          <div className="actions">
            <button type="submit" disabled={busy}>{busy ? all.form.busy : t.send}</button>
          </div>
        </form>
      )}
    </>
  );
}
