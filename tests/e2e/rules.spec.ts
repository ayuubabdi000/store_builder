/** What may not be sold: refused, objected, decided, and one hidden product (specs/006-complete-product, Story 1). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { asOperator } from "./operator";
import { approveAll } from "./steps";

// Other tests in this run note things that they do on purpose.
test.beforeEach(() => void problems.splice(0));

test("a forbidden business is refused, and a person decides about an objection", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await page.goto("/rules");
  await expect(page.getByRole("heading", { name: "Weapons and ammunition" })).toBeVisible();
  await check(page, "Rules");
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Store name").fill("Paintings");
  await page.getByRole("button", { name: "Create store" }).click();
  await page.getByLabel("What is your business?").fill("Paintings of handguns from old films.");
  await page.getByLabel("What kind of products?").fill("Paintings");
  await page.getByLabel("Who are your customers?").fill("People who like old films");
  await page.getByRole("button", { name: "Submit brief" }).click();
  await expect(page.getByText("Store Builder may not help with this: Weapons and ammunition.")).toBeVisible();
  const rules = page.getByRole("region", { name: "Our rules" });
  await expect(rules).toContainText("Your business: Weapons and ammunition");
  await check(page, "Brief refused");
  await rules.getByLabel("Is this a mistake? Tell us why").fill("Only pictures, painted by hand.");
  await rules.getByRole("button", { name: "Send" }).click();
  await expect(rules).toContainText("A person looks at it");
  await expect(rules.getByRole("button", { name: "Send" })).toHaveCount(0);

  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await boss.getByRole("link", { name: "To decide" }).click();
  const question = boss.locator("section.card").filter({ hasText: "Only pictures, painted by hand." });
  await expect(question).toContainText("handguns");
  await check(boss, "Operator: to decide");
  await question.getByLabel("Decision").selectOption("allowed");
  await question.getByRole("button", { name: "Decide" }).click();
  await expect(question).toHaveCount(0);

  await page.reload();
  await expect(rules).toHaveCount(0);
  await page.getByRole("button", { name: "Submit brief" }).click();
  await expect(page.getByText("Your brief is submitted.")).toBeVisible();

  // The operator's rules: trying them, and changing one.
  await boss.getByRole("link", { name: "Rules", exact: true }).first().click();
  await boss.getByLabel("A text, such as a description").fill("Whisky from Scotland");
  await boss.getByRole("button", { name: "Try it" }).click();
  await expect(boss.getByText("Alcohol and tobacco: refused")).toBeVisible();
  await boss.getByText("Gambling", { exact: true }).click();
  const form = boss.locator("details[open]");
  await expect(form.getByLabel("Clear words", { exact: true })).toBeVisible();
  await check(boss, "Operator: rules");
  await form.getByLabel("Harmless phrases").fill("poker face");
  await form.getByRole("button", { name: "Save" }).click();
  await boss.getByLabel("A text, such as a description").fill("A shirt with a poker face");
  await boss.getByRole("button", { name: "Try it" }).click();
  await expect(boss.getByText("No rule finds anything.")).toBeVisible();
  expect(problems).toEqual([]);
});

test("one forbidden product is hidden, and the rest goes on", async ({ page }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Whisky candle");
  await page.goto(page.url().replace(/preview$/, "products"));
  await expect(page.locator(".product").filter({ hasText: "Whisky candle" })).toContainText("Hidden from shoppers");
  await expect(page.getByText("Hidden from shoppers")).toHaveCount(1);
  await expect(page.getByRole("region", { name: "Our rules" })).toContainText("The rest of your store works.");
  await check(page, "Products: one hidden");
  // Another name frees it, without waiting for anybody.
  await page.getByRole("button", { name: "Edit Whisky candle" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Morning candle");
  await page.getByRole("button", { name: "Save product" }).click();
  await expect(page.getByText("Hidden from shoppers")).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Our rules" })).toHaveCount(0);
  expect(problems).toEqual([]);
});
