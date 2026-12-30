/** Reads this store's public catalog from Store Builder. The only place that contacts it. */

import "server-only";
import { cache } from "react";
import type { Product } from "./catalog";
import { config } from "./config";

/** Set when the store is started, never chosen by a visitor. Neither value is a secret. */
export function storeAddress(): string {
  const { STORE_API_URL, STORE_PUBLIC_ID } = process.env;
  if (!STORE_API_URL || !STORE_PUBLIC_ID)
    throw new Error("Set STORE_API_URL and STORE_PUBLIC_ID to show a store.");
  return `${STORE_API_URL}/storefront/v1/stores/${encodeURIComponent(STORE_PUBLIC_ID)}`;
}

async function read<T>(path: string): Promise<T | null> {
  // Never kept, so that a changed price is seen on the next visit.
  const options = { cache: "no-store", signal: AbortSignal.timeout(10_000) } as const;
  const response = await fetch(storeAddress() + path, options);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`The catalog answered ${response.status}.`);
  return response.json() as Promise<T>;
}

/** What a shopper should know before buying. Only a store with real orders has it. */
export type Selling = {
  delivery_from_minor: number | null;
  delivery_to_minor?: number | null; // of the dearest area
  areas: number;
  collect: boolean;
  ways_to_pay: string[]; // names of services, or "cash"
  return_days: number;
  currency: string;
};

/** Nothing if it cannot be read: a product's page works without it. */
export const getSelling = cache((): Promise<Selling | null> =>
  config.real ? read<Selling>("/selling").catch(() => null) : Promise.resolve(null),
);

export const getProducts = cache(async (): Promise<Product[]> => {
  const products = await read<Product[]>("/products");
  if (!products) throw new Error("This store is not open.");
  return products;
});

/** What people who bought it here wrote. All of it, the newest first. */
export type Review = { stars: number; text: string; language: "en" | "so"; month: string; reply: string | null };

/** Nothing if they cannot be read: a product's page works without them. */
export const getReviews = cache((slug: string): Promise<Review[]> =>
  config.real ? read<Review[]>(`/reviews/${encodeURIComponent(slug)}`).then((found) => found ?? []).catch(() => []) : Promise.resolve([]),
);

export const getProduct = cache((slug: string) =>
  read<Product>(`/products/${encodeURIComponent(slug)}`),
);
