/** How this store is arranged. Checked against config.schema.json before it is put here. */

import raw from "../../store.config.json";

export type Colors = {
  background: string;
  surface: string;
  text: string;
  primary: string;
  accent: string;
};
export type MenuItem = {
  label: string;
  page: "home" | "products" | "collection" | "about";
  collection: string | null;
};
export type Collection = {
  slug: string;
  name: string;
  intro: string;
  category: string | null;
  product_ids: string[];
};
export type Section = {
  type: "hero" | "featured" | "collections" | "banner" | "about";
  heading: string;
  text: string;
  product_ids: string[];
  image: { id: string; alt: string } | null;
};
export type Filter = {
  kind: "category" | "price" | "option" | "attribute";
  name: string | null;
};
export type Sort = "featured" | "newest" | "price_low" | "price_high" | "name";

export type StoreConfig = {
  schema_version: number;
  brand: { name: string; tagline: string; description: string; colors: Colors; font: string };
  navigation: MenuItem[];
  collections: Collection[];
  home: Section[];
  catalog: { default_sort: Sort; filters: Filter[] };
  pages: { about_heading: string; about_text: string; notices: string[] };
  commerce: { currency: string; delivery_area: string; checkout: string };
  footer: string;
  language?: "en" | "so"; // English, if it is missing
  real?: boolean; // whether it takes real orders. Otherwise they are only tests.
  logo?: { id: string; width: number; height: number; plate: boolean }; // in place of the name at the top
  look?: "strong" | "soft" | "calm"; // a ready-made one. Without it, the standard design.
  listed?: boolean; // whether search engines may show the store
};

export const config = raw as StoreConfig;

if (config.schema_version !== 1) throw new Error("This storefront cannot read these settings.");

export function menuAddress(item: MenuItem): string {
  if (item.page === "home") return "/";
  return item.page === "collection" ? `/collections/${item.collection}` : `/${item.page}`;
}
