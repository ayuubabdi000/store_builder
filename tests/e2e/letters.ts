/** Reads the messages that Store Builder would send. The tests' own mail service writes them into a folder. */

import { existsSync, readdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect } from "@playwright/test";

export const MAILBOX = join(tmpdir(), "store-builder-test-mail");
type Letter = { to: string; subject: string; text: string };

/** The oldest first. */
export function letters(to: string): Letter[] {
  if (!existsSync(MAILBOX)) return [];
  const files = readdirSync(MAILBOX).filter((name) => name.endsWith(".json")).sort();
  return files.map((name) => JSON.parse(readFileSync(join(MAILBOX, name), "utf8")) as Letter).filter((one) => one.to === to);
}

/** The link in the newest message, once at least `count` with a link have arrived. */
export async function newestLink(to: string, count = 1): Promise<string> {
  const links = () => letters(to).flatMap((one) => one.text.match(/\S+\/link#\S+/) ?? []);
  await expect.poll(() => links().length, { timeout: 15_000 }).toBeGreaterThanOrEqual(count);
  return links().at(-1)!;
}
