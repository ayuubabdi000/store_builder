/** Reads this store's public catalog from Store Builder. The only place that contacts it. */

import "server-only";
import { cache } from "react";
import type { Product } from "./catalog";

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

export const getProducts = cache(async (): Promise<Product[]> => {
  const products = await read<Product[]>("/products");
  if (!products) throw new Error("This store is not open.");
  return products;
});

export const getProduct = cache((slug: string) =>
  read<Product>(`/products/${encodeURIComponent(slug)}`),
);
