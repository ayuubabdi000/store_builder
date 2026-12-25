/** Words that more than one page uses. */

export const CHECKS: Record<string, string> = {
  types: "The code has no mistakes",
  build: "The store can be built",
  pages: "Its pages open and say that it is a test store",
};

export const day = (date: string) =>
  new Date(date).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });
