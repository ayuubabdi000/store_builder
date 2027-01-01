/** Reserved power on a phone, and the page that people see while they wait (015, Stories 3 and 4). */

import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { check, problems, sayYes } from "./check";
import { asOperator } from "./operator";
import { settings } from "./playwright.config";
import { submitBrief } from "./steps";

const PHONE = { width: 360, height: 800 };

test.beforeEach(() => void problems.splice(0));

test("an owner reads what power is, pays for it, and chooses a store", async ({ page, browser }) => {
  test.setTimeout(180_000);
  page.setDefaultTimeout(15_000);
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await sayYes(boss);
  await asOperator(boss);

  // Two plans, and nothing decided about reserved power yet.
  await boss.goto("/operator/plans");
  const pay = boss.getByRole("region", { name: "Whom owners pay" });
  await pay.getByLabel("How to pay you").fill("Mobile money 0000, to Boss");
  await pay.getByRole("button", { name: "Save" }).click();
  const name = `Strong ${crypto.randomUUID().slice(0, 6)}`;
  const fresh = boss.getByRole("region", { name: "A new plan" });
  if (!(await fresh.getByRole("button", { name: "Offer this plan" }).isVisible())) await fresh.getByText("Write a new plan").click();
  await fresh.getByLabel("Name").fill(name);
  await fresh.getByLabel("Price").fill("49");
  await fresh.getByLabel("Currency").fill("USD");
  await fresh.getByLabel("For how many months?").fill("1");
  await fresh.getByLabel("Stores with reserved power").fill("1");
  await fresh.getByRole("button", { name: "Offer this plan" }).click();
  await expect(boss.getByText(new RegExp(`${name}.*reserved power for 1`))).toBeVisible();

  // On a phone. What is not there cannot be paid for.
  await submitBrief(page);
  await page.setViewportSize(PHONE);
  await page.goto("/account/plan");
  await expect(page.getByText("Unlimited visitors. Speed depends on your plan.")).toBeVisible();
  const choice = page.getByRole("radio", { name: new RegExp(name) });
  await expect(page.getByText("Reserved power for 1 store. Not available yet")).toBeVisible();
  await choice.check();
  await expect(page.getByText("Please do not pay for it.")).toBeVisible();
  await expect(page.getByLabel("The number of your payment")).toBeHidden();
  await page.getByRole("button", { name: "Tell us that you want it" }).click();
  await expect(page.getByText("We know now that you want it.")).toBeVisible();
  await page.getByText("How much power does a store have?").click();
  await check(page, "power-not-yet");

  // The operator decides how much it is.
  await boss.goto("/operator/servers");
  const power = boss.getByRole("region", { name: "Power of stores" });
  await expect(power.getByText("You have not decided yet")).toBeVisible();
  await expect(power.getByText("Owners who want reserved power")).toBeVisible();
  await power.getByText("Decide how much reserved power is").click();
  await power.getByLabel("How many copies of such a store run").fill("2");
  await power.getByRole("button", { name: "Save" }).click();
  await expect(power.getByText("runs as 2 copies")).toBeVisible();
  await check(boss, "operator-power");

  // Paying by hand, and the yes of the operator.
  await page.setViewportSize(PHONE);
  await page.reload();
  await choice.check();
  await page.getByRole("radio", { name: "By hand, and we confirm it" }).check();
  await page.getByLabel("The number of your payment").fill("TX-77777");
  await page.getByRole("button", { name: "I have paid" }).click();
  await expect(page.getByText(`We are checking your payment for “${name}”.`)).toBeVisible();
  await boss.goto("/operator/plans");
  const payment = boss.getByRole("region", { name: "Payments to check" }).getByRole("listitem").filter({ hasText: name });
  await payment.getByRole("button", { name: "Yes, it has arrived" }).click();
  await expect(payment).toHaveCount(0);

  // The store is not online, so it gets its power when it is published.
  await page.reload();
  const mine = page.getByRole("region", { name: "Power of your stores" });
  await mine.getByRole("button", { name: /^Give it the reserved power/ }).click();
  await expect(mine.getByText("Waits for its reserved power")).toBeVisible();
  await expect(mine.getByText("You can take it back after")).toBeVisible();

  // A server for one store alone can only be asked for.
  const own = page.getByRole("region", { name: "A server for one store alone" });
  await own.getByRole("button", { name: /^Ask for the price/ }).click();
  await expect(own.getByText("You asked for a server of its own.")).toBeVisible();
  await check(page, "power-chosen");
  await page.context().addCookies([{ name: "language", value: "so", url: "http://localhost:3100" }]);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Awoodda dukaamadaada" })).toBeVisible();
  await check(page, "power-chosen-so");

  // Other tests begin without this plan.
  await boss.goto("/operator/plans");
  const plan = boss.getByRole("region", { name: "Your plans" }).locator("details").filter({ hasText: name });
  await plan.locator("summary").click();
  await plan.getByRole("button", { name: "Do not offer it any more" }).click();
  await expect(boss.getByText(new RegExp(`${name}.*not offered any more`))).toBeVisible();
  await boss.close();
  expect(problems).toEqual([]);
});

for (const language of ["en", "so"])
  test(`whoever waits can read why, in "${language}"`, async ({ page }) => {
    const code = `from store_builder.previews.pages import in_line; print(bytes(in_line("${language}", "'none'").body).decode("utf-8"))`;
    const body = execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-X", "utf8", "-c", code], { env: { ...process.env, ...settings }, encoding: "utf8" });
    await page.route("http://waiting.test/", (route) => route.fulfill({ contentType: "text/html; charset=utf-8", body }));
    await page.setViewportSize(PHONE);
    await page.goto("http://waiting.test/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", language);
    expect(await page.locator("script").count()).toBe(0);
    await check(page, `line-${language}`);
    expect(problems).toEqual([]);
  });
