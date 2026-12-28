/** The operator of the test server, and the codes that their app would show (RFC 6238). */

import { createHmac } from "node:crypto";
import { expect, type Page } from "@playwright/test";

/** The public example of the standard, not a real one. */
const EXAMPLE = "GEZDGNBVGY3TQOJQ";

export const OPERATOR = { email: "a.very.long.name.for.an.address.of.the.operator@example.com", secret: EXAMPLE.repeat(2) };

const KEY = Buffer.from("12345678901234567890"); // the same secret, before it was written as letters

export function codeNow(): string {
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const digest = createHmac("sha1", KEY).update(step).digest();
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
  await expect(page.getByLabel("Store name").or(refused)).toBeVisible();
  if (await refused.isVisible()) {
    await page.goto("/sign-in");
    await page.getByLabel("Email").fill(OPERATOR.email);
    await page.getByLabel("Password").fill("a long test password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByLabel("Store name")).toBeVisible();
  }
}

/** The same, and opens the overview with a code. */
export async function asOperator(page: Page) {
  await enterAsOperator(page);
  await page.goto("/operator/requests");
  const code = page.getByLabel("Code from your authenticator app");
  // A code works once, and another test may have used this one.
  await expect(async () => {
    if (await code.isVisible()) {
      await code.fill(codeNow());
      await page.getByRole("button", { name: "Continue" }).click();
    }
    await expect(page.getByRole("heading", { level: 1, name: "Requests" })).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 70_000, intervals: [5_000] });
}
