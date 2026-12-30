/** What AI work costs, on the operator's page (008, FR-713). The sums themselves are in test_job_costs.py. */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { asOperator } from "./operator";
import { confirmPlan } from "./steps";

test.beforeEach(() => void problems.splice(0));

test("the operator types prices, and reads what work cost", async ({ page, browser }) => {
  test.setTimeout(180_000);
  await confirmPlan(page);
  await page.getByRole("button", { name: "Approve this brand" }).click();
  await page.getByRole("link", { name: "review your products" }).click();
  await expect(page.getByRole("heading", { name: /^[6-9] products$/ })).toBeVisible();

  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await boss.goto("/operator/earnings");
  await expect(boss.getByRole("heading", { name: "Earnings", level: 1 })).toBeVisible();
  const prices = boss.getByRole("region", { name: "What your providers charge" });
  await prices.locator("details").first().evaluate((one: HTMLDetailsElement) => void (one.open = true));
  await prices.getByLabel("A million tokens that the AI reads").fill("a lot");
  await prices.getByLabel("A million tokens that the AI writes").fill("0.60");
  await prices.getByLabel("One product search").fill("0.001");
  await prices.getByLabel("One picture").fill("0.0011");
  await prices.getByRole("button", { name: "Save these prices" }).click();
  await expect(prices.getByText("Type dollars, like 0.15")).toBeVisible();
  await prices.getByLabel("A million tokens that the AI reads").fill("0.15");
  await prices.getByRole("button", { name: "Save these prices" }).click();
  await expect(prices.getByText("These count since")).toBeVisible();
  await expect(boss.getByText("Your providers’ prices are missing.")).toBeHidden();

  const kinds = boss.getByRole("region", { name: "Each kind of work" });
  const store = kinds.getByText(/^New store: plan, brand, products: \d+ times?, \$0\.\d+ on average$/);
  await expect(store).toBeVisible();
  await store.click();
  await expect(kinds.getByRole("row", { name: "Price 15 credits" })).toBeVisible();
  // Which agent uses the most text. The pretended AI counts its text too.
  const agents = boss.getByRole("region", { name: "Each AI agent" });
  await agents.getByText(/^Products: [\d,]+ tokens$/).click();
  await expect(agents.getByRole("row", { name: /^Asked again/ }).first()).toBeVisible();
  await check(boss, "operator-earnings");
  await boss.reload();
  await expect(prices.getByLabel("One picture")).toHaveValue("0.0011");

  await boss.getByRole("link", { name: "The month before" }).click();
  await expect(boss.getByText("No AI work in this month.")).toBeVisible();
  await check(boss, "operator-earnings-empty");

  // For owners, this page does not exist.
  expect((await page.goto("/operator/earnings"))?.status()).toBe(404);
  expect(problems.filter((one) => !one.includes("404"))).toEqual([]);
});
