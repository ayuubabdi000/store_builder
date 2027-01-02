/** Words that more than one page uses. */

/** How a shop gets online, in three steps, each with its icon. */
export const HOW = [
  ["pictures", "Add your photos", "Photos from your phone are enough. Each one becomes a product."],
  ["payment", "Set your prices", "Say how customers pay you, for example with mobile money or in cash, and where you deliver."],
  ["publish", "Share your link", "Send it on WhatsApp, put it on your Instagram or Facebook page, or hang it up in your shop."],
] as const;

export const CHECKS: Record<string, string> = {
  types: "The code has no mistakes",
  build: "The store can be built",
  pages: "Its pages open and say rightly whether orders are real",
};

/** What stopped, for somebody who is working. The names come from the server. */
export const TROUBLE: Record<string, string> = {
  worker: "New work waits at the moment, because a part of Upstoro has stopped. Everything is saved.",
  text: "The AI service is not answering well at the moment. Your work is saved, and you can edit by hand.",
  pictures: "Pictures cannot be made at the moment. Everything else works.",
  search: "The product search is not answering at the moment. You can still write products yourself.",
  mail: "Our messages may take longer to arrive at the moment.",
};

/** What runs out at the end of a month. */
export const NEAR: Record<string, string> = {
  ai: "AI work this month",
  searches: "Product searches this month",
  pictures: "Pictures this month",
};

export const date = (when: string) => new Date(when).toLocaleDateString("en", { dateStyle: "medium" });

/** A day without a time, like "2026-12-30", which is the same day everywhere. */
export const said = (day: string, how: Intl.DateTimeFormatOptions) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en", { ...how, timeZone: "UTC" });

export const day = (date: string) =>
  new Date(date).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });
