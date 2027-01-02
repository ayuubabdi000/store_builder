/** The operator of the test server, and the codes that their app would show (RFC 6238). */

import { createHmac } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";

/** The public example of the standard, not a real one. */
const EXAMPLE = "GEZDGNBVGY3TQOJQ";

export const OPERATOR = { email: "a.very.long.name.for.an.address.of.the.operator@example.com", secret: EXAMPLE.repeat(2) };

const KEY = Buffer.from("12345678901234567890"); // the same secret, before it was written as letters

const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

/** What an app makes of the letters that somebody types. */
export function keyOf(typed: string): Buffer {
  const bits = [...typed].map((one) => LETTERS.indexOf(one).toString(2).padStart(5, "0")).join("");
  return Buffer.from((bits.match(/.{8}/g) ?? []).map((one) => parseInt(one, 2)));
}

export function codeNow(key = KEY): string {
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const digest = createHmac("sha1", key).update(step).digest();
  const start = digest.at(-1)! & 15;
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

/** Signs in as the operator. Another test may have made this account already. */
export async function enterAsOperator(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(OPERATOR.email);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  const refused = page.getByText("You need an invitation to make an account.").first();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ }).or(refused)).toBeVisible();
  if (await refused.isVisible()) {
    await page.goto("/sign-in");
    await page.getByLabel("Email").fill(OPERATOR.email);
    await page.getByLabel("Password").fill("a long test password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  }
}

/**
 * The same, and opens the overview with a code. Only the first test of a run types one, because only 5 codes may be tried in
 * 15 minutes. The others go on with its cookies.
 */
export async function asOperator(page: Page) {
  const { outputDir } = test.info().project; // emptied when a new run begins
  const kept = join(outputDir, "operator.json");
  const requests = page.getByRole("heading", { level: 1, name: "Real orders" });
  if (existsSync(kept)) {
    await page.context().addCookies(JSON.parse(readFileSync(kept, "utf8")));
    await page.goto("/operator/requests");
    if (await requests.isVisible()) return;
    await page.context().clearCookies();
  }
  await enterAsOperator(page);
  await page.goto("/operator/requests");
  const code = page.getByLabel("Code from your authenticator app");
  let tried = "";
  // A code works once, and another test may have used this one. Then the next one is waited for.
  await expect(async () => {
    if (tried !== codeNow() && (await code.isVisible())) {
      tried = codeNow();
      await code.fill(tried);
      await page.getByRole("button", { name: "Continue" }).click();
    }
    await expect(requests).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 70_000, intervals: [5_000] });
  mkdirSync(outputDir, { recursive: true });
  writeFileSync(kept, JSON.stringify(await page.context().cookies()));
}
