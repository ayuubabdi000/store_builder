"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { callApi, type Job, type StorePrices } from "@/lib/api";
import { onNews } from "@/lib/steps";

const TOGETHER = 150; // several pieces of news at once need only one look
const OFF: StorePrices = { on: false, prices: {}, left: null };
const Prices = createContext<StorePrices>(OFF);

/** What AI work costs in this store, for every button inside. It follows the work, as the menu does. */
export function PricesProvider({ id, first, children }: { id: string; first: StorePrices | null; children: ReactNode }) {
  const [prices, setPrices] = useState(first ?? OFF);
  useEffect(() => {
    let latest = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const look = async () => {
      const mine = ++latest;
      const found = await callApi<StorePrices>("GET", `/workspaces/${id}/prices`);
      if (mine === latest && found.ok) setPrices(found.data);
    };
    const later = () => {
      clearTimeout(timer);
      timer = setTimeout(look, TOGETHER);
    };
    const stop = onNews(later);
    return () => {
      latest = -1;
      clearTimeout(timer);
      stop();
    };
  }, [id]);
  return <Prices value={prices}>{children}</Prices>;
}

/** The price that a button shows, and that is sent along. Nothing before credits have begun. */
export function usePrice() {
  const { on, prices } = useContext(Prices);
  return (kind: string, count = 1) => {
    const price = on ? prices[kind] : undefined;
    return price ? price * count : undefined;
  };
}

/** Inside of a button: "12 credits, 288 left". Helpers read only the price. */
export function Price({ kind, count }: { kind: string; count?: number }) {
  const { left } = useContext(Prices);
  const price = usePrice()(kind, count);
  if (price === undefined) return null;
  return (
    <span className="price">
      <span className="hidden-label">: </span>
      {price === 1 ? "1 credit" : `${price} credits`}
      {left !== null && `, ${left} left`}
    </span>
  );
}

/** Beside "Cancel": what that costs. */
export function CancelPrice({ job }: { job: Job }) {
  const price = usePrice()(job.kind);
  if (price === undefined) return null;
  return <p className="hint">If this fails because of us, your credits come back. If you cancel after the AI has begun, it costs its price.</p>;
}
