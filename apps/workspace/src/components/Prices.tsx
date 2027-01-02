"use client";

import Link from "next/link";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { callApi, type Job, type StorePrices } from "@/lib/api";
import { onNews } from "@/lib/steps";

const TOGETHER = 150; // several pieces of news at once need only one look
const OFF: StorePrices = { on: false, prices: {}, left: null, runs: true };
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

/** The price that a button shows, and that is sent along. `pictures` are made along with other work. Nothing before credits have begun. */
export function usePrice() {
  const { on, prices } = useContext(Prices);
  return (kind: string, count = 1, pictures = 0) => {
    const price = on ? prices[kind] : undefined;
    return price ? price * count + pictures * (prices.create_missing_images ?? 0) : undefined;
  };
}

/** Whether credits have begun. Then products by hand need no business plan. */
export const useCreditsOn = () => useContext(Prices).on;

/** Inside of a button: "12 credits, 288 left". Helpers read only the price. Free work that needs a plan says only that. */
export function Price({ kind, count, pictures }: { kind: string; count?: number; pictures?: number }) {
  const { on, runs, left } = useContext(Prices);
  const price = usePrice()(kind, count, pictures);
  if (!on || (price === undefined && runs)) return null;
  return (
    <span className="price">
      {[
        price !== undefined && (price === 1 ? "1 credit" : `${price} credits`),
        !runs ? "needs a plan" : left !== null && `${left} left`,
      ].filter(Boolean).join(", ")}
    </span>
  );
}

const WAYS: Record<string, [address: string, words: string]> = {
  no_plan: ["/account/plan", "See the plans"],
  photos_need_plan: ["/account/plan", "See the plans"],
  no_credits: ["/account/credits", "See your credits"],
};

/** In a notice: the way to a plan or to credits. Helpers have no such page, because it is the owner's. */
export function WayOut({ code }: { code: string }) {
  const { left } = useContext(Prices);
  const way = left === null ? undefined : WAYS[code];
  return way ? <Link href={way[0]} prefetch={false}>{way[1]}</Link> : null;
}

/** Beside "Cancel": what that costs. */
export function CancelPrice({ job }: { job: Job }) {
  const price = usePrice()(job.kind);
  if (price === undefined) return null;
  return <p className="hint">If this fails because of us, your credits come back. If you cancel after the AI has begun, it costs its price{job.kind === "build_store" && ", without the pictures that were not made"}.</p>;
}
