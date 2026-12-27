/** Finds products by words. No network and no page code, so it is easy to test. */

import type { Product } from "./catalog";

export const MOST_LETTERS = 80;

/** Small letters without accents, so that "Café" and "cafe" are the same. */
const plain = (text: string): string =>
  text
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase();
const wordsOf = (text: string): string[] => plain(text).match(/[\p{L}\p{N}]+/gu) ?? [];

/** Where a word was found, and how much that counts. */
const PLACES: [number, (product: Product) => string[]][] = [
  [8, (product) => [product.name]],
  [4, (product) => [product.category]],
  [2, (product) => [
    ...product.attributes.flatMap(({ name, value }) => [name, value]),
    ...product.options.flatMap(({ name, values }) => [name, ...values]),
  ]],
  [1, (product) => [product.description]],
];

/** Products that have every word, or a word that begins with it. The best fitting come first. */
export function search(products: Product[], asked: string): Product[] {
  const wanted = [...new Set(wordsOf(asked.slice(0, MOST_LETTERS)))];
  if (wanted.length === 0) return [];
  const scored = products.map((product) => {
    const places = PLACES.map(([worth, read]) => [worth, read(product).flatMap(wordsOf)] as const);
    const points = wanted.map((word) =>
      Math.max(
        0,
        ...places.map(([worth, words]) =>
          words.includes(word) ? worth + 0.5 : words.some((one) => one.startsWith(word)) ? worth : 0,
        ),
      ),
    );
    return { product, score: points.includes(0) ? 0 : points.reduce((sum, one) => sum + one, 0) };
  });
  // Equal ones stay in the owner's order.
  return scored
    .filter(({ score }) => score > 0)
    .sort((a, b) => b.score - a.score)
    .map(({ product }) => product);
}

export const searchAddress = (words: string): string => `/search/${encodeURIComponent(words)}`;

/** What a shopper typed, from an address. Anything strange becomes an empty search. */
export function readWords(part: string): string {
  try {
    return decodeURIComponent(part).replace(/\s+/g, " ").trim().slice(0, MOST_LETTERS);
  } catch {
    return "";
  }
}
