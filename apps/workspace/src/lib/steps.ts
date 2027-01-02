/** The eight steps for making a store, the pages for running it, and news for the menu that shows them. */

import type { IconName } from "@/components/Icon";
import type { StoreSteps, WorkspaceListItem } from "@/lib/api";

type Step = StoreSteps["steps"][number];

export const STEPS: { id: Step["id"]; name: string; page: string; also?: string; icon: IconName }[] = [
  { id: "brief", name: "Brief", page: "brief", icon: "brief" },
  { id: "plan", name: "Plan", page: "generate", icon: "plan" },
  { id: "brand", name: "Brand", page: "brand", icon: "brand" },
  { id: "products", name: "Products", page: "products", icon: "products" },
  { id: "pictures", name: "Pictures", page: "images", icon: "pictures" },
  { id: "store", name: "Your store", page: "preview", icon: "store" },
  { id: "change", name: "Change the look", page: "edit", also: "changes", icon: "change" },
  { id: "publish", name: "Publish", page: "deploy", icon: "publish" },
];

/** The four steps of an owner who sells already, and the rest of the menu for them (012). */
export const OWN: typeof STEPS = [
  { id: "brand", name: "Your business", page: "own/business", also: "brand", icon: "brand" },
  { id: "products", name: "Your products", page: "own/products", also: "products", icon: "products" },
  { id: "selling", name: "How you sell", page: "own/selling", icon: "payment" },
  { id: "store", name: "Look and publish", page: "own/look", also: "preview", icon: "store" },
];
/** Not needed, but there for whoever wants it. */
export const OWN_MORE: typeof STEPS = [
  { id: "pictures", name: "Pictures", page: "images", icon: "pictures" },
  { id: "change", name: "Change the look with AI", page: "edit", also: "changes", icon: "change" },
  { id: "publish", name: "Address and more", page: "deploy", icon: "publish" },
  { id: "plan", name: "Business plan by AI", page: "brief", also: "generate", icon: "plan" },
];
const LATER = ["products", "selling"]; // once the store was published, these are in the menu for running it

/** The admin of a store (specs/003-store-admin). */
export const ADMIN: { id: Step["id"] | "overview" | "customers" | "selling" | "discounts" | "receipts" | "reviews" | "helpers" | "emails"; name: string; page: string; icon: IconName }[] = [
  { id: "overview", name: "Dashboard", page: "overview", icon: "computer" },
  { id: "orders", name: "Orders", page: "orders", icon: "orders" },
  { id: "customers", name: "Customers", page: "customers", icon: "customers" },
  { id: "stock", name: "Stock", page: "stock", icon: "stock" },
  { id: "discounts", name: "Discounts", page: "discounts", icon: "discount" },
  { id: "receipts", name: "Receipts", page: "receipts", icon: "brief" },
  { id: "reviews", name: "Reviews", page: "reviews", icon: "star" },
  { id: "helpers", name: "Helpers", page: "helpers", icon: "helpers" },
  { id: "emails", name: "Your emails", page: "emails", icon: "mail" },
  { id: "selling", name: "Payment and delivery", page: "selling", icon: "payment" },
];

/** From this page on, the menu for running a store has its pages below "More". */
export const FIRST_RARE = "discounts";

/** Once a store was published, these belong to running it, and not to making it. */
const DAILY = ["products", "images"];

/** Whether the store was published, so that it can have orders. */
export const isRunning = (steps: StoreSteps["steps"] | null | undefined) => {
  const orders = steps?.find((one) => one.id === "orders");
  return orders !== undefined && orders.state !== "locked";
};

/** The menu for running a store, with its products as soon as it was published. */
export const adminPages = (runs: boolean) =>
  runs ? [...ADMIN.slice(0, 2), ...STEPS.filter((one) => DAILY.includes(one.page)), ...ADMIN.slice(2)] : ADMIN;

/** What a number beside a step means. */
export const COUNTED: Partial<Record<Step["id"], (count: number) => string>> = {
  products: (count) => (count === 1 ? "1 answer missing" : `${count} answers missing`),
  pictures: (count) => (count === 1 ? "1 draft" : `${count} drafts`),
  change: (count) => `${count} ready`,
  orders: (count) => `${count} to do`,
  stock: (count) => `${count} out`,
};

const HELP = { orders: ["overview", "orders", "customers", "receipts", "reviews", "emails"], products: ["products", "images", "stock", "emails"] };

/** The pages that somebody may open. Helpers have one short menu, and owners two. */
export function pagesFor(helps: WorkspaceListItem["helps"], admin: boolean, runs: boolean, own = false) {
  if (!helps && admin) return adminPages(runs);
  if (!helps && own) return runs ? [...OWN.filter((one) => !LATER.includes(one.id)), ...OWN_MORE.filter((one) => one.page !== "images")] : [...OWN, ...OWN_MORE];
  if (!helps) return runs ? STEPS.filter((one) => !DAILY.includes(one.page)) : STEPS;
  const open = [...(helps.orders ? HELP.orders : []), ...(helps.products ? HELP.products : [])];
  return [...ADMIN, ...STEPS].filter((one) => open.includes(one.page));
}

/** Where an owner continues with a store. */
export const nextPage = (store: WorkspaceListItem) => {
  if (store.helps) return store.helps.orders ? "orders" : "products";
  if (store.store_status === "live") return "overview"; // it was published, so its owner runs it now
  if (store.way === "own") return store.store_status === "draft" ? "own" : "own/look";
  if (store.store_status !== "draft") return "preview";
  return store.brief_submitted ? "generate" : "brief";
};

const NEWS = "store-news";

/** Tells the menu that a step may have changed. */
export function tellMenu() {
  window.dispatchEvent(new Event(NEWS));
}

export function onNews(listener: () => void) {
  window.addEventListener(NEWS, listener);
  return () => window.removeEventListener(NEWS, listener);
}
