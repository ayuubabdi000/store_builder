/** What an owner reads about room for their store (010, FR-908). No page code, so it is easy to test. */

import type { Plan } from "./api";

export type RoomNews = "free" | "upfront" | "none" | "building" | "first";

/** Nothing for owners who need none: their plan runs, or their store has its place. */
export function roomNews({ room, waits, state, offers }: Pick<Plan, "room" | "waits" | "state" | "offers">): RoomNews | null {
  if (waits === "paid") return "first";
  if (room === "free") return waits === "told" || state === "none" || state === "stopped" ? "free" : null;
  if (room === "upfront") return "upfront";
  return offers.length > 0 ? "building" : "none"; // with a plan they can prepare their store, and not publish it
}
