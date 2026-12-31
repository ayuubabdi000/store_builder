/** Bringing in many photos: which product each one belongs to, and sending them. No page is needed for it. */

import type { ApiError } from "./api.ts";

export type Chosen = { id: string; name: string; target: string; problem?: ApiError };

const plain = (text: string) => text.trim().toLowerCase();

/** The product whose number is the name of the file. "C-77 (2).jpg" and "C-77_2.jpg" are further photos of C-77. */
export function productFor(file: string, products: { id: string; number: string | null }[]): string {
  const name = plain(file.replace(/\.[a-z0-9]+$/i, ""));
  const same = (wanted: string) => products.find((one) => one.number && plain(one.number) === wanted)?.id;
  return same(name) ?? same(name.replace(/\s*(?:\(\d{1,2}\)|[-_ ]\d{1,2})$/, "")) ?? "";
}

/**
 * Sends two at a time, and never two of the same product, so that they keep their order.
 * Stops when Store Builder cannot be reached: then the others can be sent again.
 */
export async function sendAll(
  photos: Chosen[],
  send: (photo: Chosen) => Promise<ApiError | null>,
  told: (photo: Chosen, problem: ApiError | null) => void,
): Promise<void> {
  const waiting = [...photos];
  const taken = new Set<string>();
  let lost = false;
  const next = () => {
    const place = waiting.findIndex((one) => !taken.has(one.target));
    return place < 0 ? undefined : waiting.splice(place, 1)[0];
  };
  async function work() {
    for (let photo = next(); photo && !lost; photo = next()) {
      taken.add(photo.target);
      const problem = await send(photo);
      taken.delete(photo.target);
      lost ||= problem?.code === "unreachable";
      told(photo, problem);
    }
  }
  await Promise.all([work(), work()]);
  if (waiting.length > 0 && !lost) await work(); // those whose product was busy when the other one ended
}
