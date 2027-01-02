import { expect, test } from "@playwright/test";
import { branded, openDetails, openStep, planned, submitBrief } from "./steps";

test("a brief becomes a plan that the owner corrects and confirms", async ({ page }) => {
  await submitBrief(page);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await planned(page);
  await expect(page.getByText("Example only.")).toBeVisible();
  await openDetails(page);
  await expect(page.getByText("Changed by you")).toHaveCount(0);

  const count = page.getByLabel("How many products").first();
  await count.fill("12");
  await expect(page.getByRole("button", { name: "Confirm this plan" })).toBeHidden();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Plan 1 to 12 products in total. This plan has 15.")).toBeVisible();
  await count.fill("5");
  await page.getByLabel("Lowest price").first().fill("7.5");
  await page.getByLabel("Customers", { exact: true }).fill("Students");
  await page.getByRole("button", { name: "Save changes" }).click();
  await openDetails(page); // saving closes them
  await expect(page.getByText("Changed by you")).toHaveCount(2);
  await page.getByRole("button", { name: "Close the details" }).click();
  await page.getByRole("button", { name: "Confirm this plan" }).click();

  // Confirming goes on to the brand. The plan can still be opened.
  await branded(page);
  await openStep(page, "Plan");
  await openDetails(page);
  await expect(count).toHaveValue("5");
  await expect(page.getByLabel("Lowest price").first()).toHaveValue("7.50");
  await expect(page.getByText("Your plan is confirmed.")).toBeVisible();
});

test("work can be left, changed in words, and cancelled", async ({ page }) => {
  await submitBrief(page);
  // Only an idea that nobody can understand leads to a question.
  await page.getByLabel("What kind of products?").fill("");
  await page.getByLabel("What is your business?").fill("I want to sell something nice to people.");
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await expect(page.getByRole("heading", { name: "A few questions first" })).toBeVisible();

  await openStep(page, "Brief");
  await expect(page.getByText("Your brief is being used right now.")).toBeVisible();
  await expect(page.getByLabel("What kind of products?")).toBeDisabled();
  await page.getByRole("link", { name: "business plan" }).first().click();

  await page.getByLabel("What do you want to sell?").fill("Candles");
  await page.getByRole("button", { name: "Send answers" }).click();
  await planned(page);
  await page.getByLabel("Or ask for a different plan").fill("Lower prices");
  await page.getByRole("button", { name: "Ask for this change" }).click();
  await expect(page.getByText("You asked for a change")).toBeVisible();

  await page.getByRole("button", { name: "Cancel this work" }).click();
  await expect(page.getByText("Cancelled. Nothing was lost.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm this plan" })).toBeVisible();
  await page.getByRole("button", { name: "Make a new plan" }).click();
  await expect(page.getByRole("heading", { name: "A few questions first" })).toBeVisible();
});

test("the plan fits narrow and wide screens", async ({ page }) => {
  await submitBrief(page);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await planned(page);
  await openDetails(page);
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
    await page.screenshot({ path: `test-results/plan-${width}.png`, fullPage: true });
  }
});
