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

/** The admin of a store (specs/003-store-admin). */
export const ADMIN: { id: Step["id"] | "overview" | "customers" | "selling" | "discounts" | "receipts"; name: string; page: string; icon: IconName }[] = [
  { id: "overview", name: "Dashboard", page: "overview", icon: "computer" },
  { id: "orders", name: "Orders", page: "orders", icon: "orders" },
  { id: "customers", name: "Customers", page: "customers", icon: "customers" },
  { id: "stock", name: "Stock", page: "stock", icon: "products" },
  { id: "discounts", name: "Discounts", page: "discounts", icon: "discount" },
  { id: "receipts", name: "Receipts", page: "receipts", icon: "brief" },
  { id: "selling", name: "Payment and delivery", page: "selling", icon: "payment" },
];

/** What a number beside a step means. */
export const COUNTED: Partial<Record<Step["id"], (count: number) => string>> = {
  products: (count) => (count === 1 ? "1 answer missing" : `${count} answers missing`),
  pictures: (count) => (count === 1 ? "1 draft" : `${count} drafts`),
  change: (count) => `${count} ready`,
  orders: (count) => `${count} to do`,
  stock: (count) => `${count} out`,
};

/** Where an owner continues with a store. */
export const nextPage = (store: WorkspaceListItem) => {
  if (store.store_status === "live") return "overview"; // it was published, so its owner runs it now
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
