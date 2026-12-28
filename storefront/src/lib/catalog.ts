/** Sorting, filtering, and showing products. No network and no page code, so it is easy to test. */

import type { Collection, Filter, Sort } from "./config";

const MOST_SIMILAR = 4;

export type Variant = {
  id: string;
  choices: Record<string, string>;
  price_minor: number; // what it costs now
  usual_minor?: number | null; // the higher price from before, while it is lowered
  availability: "available" | "unavailable";
};
export type Product = {
  id: string;
  slug: string;
  name: string;
  description: string;
  price_minor: number;
  usual_minor?: number | null;
  currency: string;
  category: string;
  image: { kind: "placeholder" | "image"; ref: string; alt: string };
  pictures?: Product["image"][]; // more of them, after the first one
  attributes: { name: string; value: string }[];
  options: { name: string; values: string[] }[];
  variants: Variant[];
  availability: "available" | "unavailable";
};
export type Query = Record<string, string | string[] | undefined>;

export const SORTS: Record<Sort, string> = {
  featured: "Featured",
  newest: "Newest",
  price_low: "Price: low to high",
  price_high: "Price: high to low",
  name: "Name",
};

/** Prices are whole cents everywhere except in what people read. */
export function price(minor: number, currency: string): string {
  const digits = minor % 100 === 0 ? 0 : 2;
  const style = { style: "currency", currency, minimumFractionDigits: digits } as const;
  return new Intl.NumberFormat("en", { ...style, maximumFractionDigits: digits }).format(minor / 100);
}

export const isAvailable = (product: Product): boolean =>
  product.availability === "available" &&
  (product.variants.length === 0 || product.variants.some((v) => v.availability === "available"));

/** The versions that can be bought, or all of them when none can. */
function offered(product: Product): Variant[] {
  const open = product.variants.filter((v) => v.availability === "available");
  return open.length > 0 ? open : product.variants;
}

const prices = (product: Product): number[] =>
  product.variants.length > 0 ? offered(product).map((v) => v.price_minor) : [product.price_minor];

export const lowestPrice = (product: Product): number => Math.min(...prices(product));

export function priceLabel(product: Product, from = (low: string) => `From ${low}`): string {
  const all = prices(product);
  const low = price(Math.min(...all), product.currency);
  return Math.max(...all) > Math.min(...all) ? from(low) : low;
}

/** The price from before, beside the lowest one of now. */
export function usualOf(product: Product): number | null {
  const low = lowestPrice(product);
  const [cheapest] = (product.variants.length > 0 ? offered(product) : [product]).filter((one) => one.price_minor === low);
  return cheapest?.usual_minor ?? null;
}

export function inCollection(collection: Collection, products: Product[]): Product[] {
  const chosen = new Set(collection.product_ids);
  return products.filter((p) => chosen.has(p.id) || p.category === collection.category);
}

/** The first picture and all others. A drawing that stands for a missing picture is alone. */
export const picturesOf = ({ image, pictures = [] }: Product): Product["image"][] =>
  image.kind === "image" ? [image, ...pictures.filter((one) => one.ref !== image.ref)] : [image];

/** Other products of the same collection, and then of the same category, that can be bought now. */
export function similar(product: Product, products: Product[], collections: Collection[]): Product[] {
  const near = collections.find((one) => inCollection(one, [product]).length > 0);
  const others = [
    ...(near ? inCollection(near, products) : []),
    ...products.filter((one) => one.category === product.category),
  ];
  return [...new Set(others)]
    .filter((one) => one.id !== product.id && isAvailable(one))
    .slice(0, MOST_SIMILAR);
}

export const pick = (ids: string[], products: Product[]): Product[] =>
  ids.flatMap((id) => products.find((product) => product.id === id) ?? []);

const list = (value: string | string[] | undefined): string[] =>
  value === undefined ? [] : Array.isArray(value) ? value : [value];

export const filterKey = (filter: Filter): string =>
  filter.name === null ? filter.kind : `${filter.kind}:${filter.name}`;

/** What a shopper can tick for one filter. */
export function filterValues(filter: Filter, products: Product[]): string[] {
  const found = products.flatMap((product) => {
    if (filter.kind === "category") return [product.category];
    if (filter.kind === "option")
      return product.options.filter((o) => o.name === filter.name).flatMap((o) => o.values);
    return product.attributes.filter((a) => a.name === filter.name).map((a) => a.value);
  });
  return [...new Set(found)];
}

function amount(value: string | string[] | undefined): number | null {
  const text = list(value)[0]?.trim() ?? "";
  return /^\d{1,7}(\.\d{1,2})?$/.test(text) ? Math.round(Number(text) * 100) : null;
}

function matches(product: Product, filters: Filter[], query: Query): boolean {
  const wanted: Record<string, string[]> = {};
  let [low, high] = [0, Infinity];
  for (const filter of filters) {
    if (filter.kind === "price") {
      [low, high] = [amount(query.min) ?? 0, amount(query.max) ?? Infinity];
      continue;
    }
    const ticked = list(query[filterKey(filter)]);
    if (ticked.length === 0) continue;
    if (!filterValues(filter, [product]).some((value) => ticked.includes(value))) return false;
    if (filter.kind === "option" && filter.name) wanted[filter.name] = ticked;
  }
  const fits = (minor: number) => minor >= low && minor <= high;
  if (product.variants.length === 0) return fits(product.price_minor);
  // One version must fit everything: a red M under $20, not a red S and a blue M.
  return offered(product).some(
    (variant) =>
      fits(variant.price_minor) &&
      Object.entries(wanted).every(([name, ticked]) => ticked.includes(variant.choices[name] ?? "")),
  );
}

export function chosenSort(query: Query, standard: Sort): Sort {
  const asked = list(query.sort)[0] ?? "";
  return Object.hasOwn(SORTS, asked) ? (asked as Sort) : standard;
}

/** Products arrive in the owner's order, oldest first. */
export function browse(products: Product[], filters: Filter[], query: Query, sort: Sort): Product[] {
  const found = products.filter((product) => matches(product, filters, query));
  if (sort === "newest") return found.reverse();
  if (sort === "name") return found.sort((a, b) => a.name.localeCompare(b.name));
  if (sort === "price_low") return found.sort((a, b) => lowestPrice(a) - lowestPrice(b));
  if (sort === "price_high") return found.sort((a, b) => lowestPrice(b) - lowestPrice(a));
  return found;
}

/** The version that fits every choice, or undefined while something is not chosen. */
export function findVariant(product: Product, chosen: Record<string, string>): Variant | undefined {
  if (product.options.some((option) => !chosen[option.name])) return undefined;
  return product.variants.find((variant) =>
    product.options.every((option) => variant.choices[option.name] === chosen[option.name]),
  );
}

/** Whether a value can still be bought together with the other choices made so far. */
export function canChoose(
  product: Product,
  chosen: Record<string, string>,
  option: string,
  value: string,
): boolean {
  if (product.variants.length === 0) return true;
  const wanted = Object.entries({ ...chosen, [option]: value });
  return product.variants.some(
    (variant) =>
      variant.availability === "available" &&
      wanted.every(([name, choice]) => variant.choices[name] === choice),
  );
}
