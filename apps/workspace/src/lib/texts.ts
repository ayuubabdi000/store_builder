/** Words that more than one page uses. */

/** What Store Builder does, in three steps. */
export const HOW = [
  ["Describe it", "Say what you sell, who it is for, and the style you like."],
  ["Shape it", "Review a suggested brand and products. Nothing goes ahead until you approve it."],
  ["Publish it", "Preview your store in private, then put it online when you are ready."],
] as const;

export const CHECKS: Record<string, string> = {
  types: "The code has no mistakes",
  build: "The store can be built",
  pages: "Its pages open and say that it is a test store",
};

export const date = (when: string) => new Date(when).toLocaleDateString("en", { dateStyle: "medium" });

export const day = (date: string) =>
  new Date(date).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });
