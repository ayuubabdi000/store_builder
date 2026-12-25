import { expect, test } from "@playwright/test";
import { answer, submitBrief } from "./steps";

test("a brief becomes a plan that the owner corrects and confirms", async ({ page }) => {
  await submitBrief(page);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await expect(page.getByRole("heading", { name: "A few questions first" })).toBeVisible();
  await expect(page.getByText("Example only.")).toBeVisible();
  await answer(page);
  await expect(page.getByLabel("Most to buy of one product")).toHaveValue("20");

  const count = page.getByLabel("How many products").first();
  await count.fill("12");
  await expect(page.getByRole("button", { name: "Confirm this plan" })).toBeHidden();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Plan 6 to 12 products in total. This plan has 15.")).toBeVisible();
  await count.fill("5");
  await page.getByLabel("Lowest price").first().fill("7.5");
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByRole("button", { name: "Confirm this plan" }).click();

  // Confirming goes on to the brand. The plan can still be opened.
  await expect(page.getByRole("heading", { name: "Name and words" })).toBeVisible();
  await page.getByRole("link", { name: "Your business plan" }).click();
  await expect(count).toHaveValue("5");
  await expect(page.getByLabel("Lowest price").first()).toHaveValue("7.50");
  await expect(page.getByText("Your plan is confirmed.")).toBeVisible();
});

test("work can be left, changed in words, and cancelled", async ({ page }) => {
  await submitBrief(page);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await expect(page.getByRole("heading", { name: "A few questions first" })).toBeVisible();

  await page.getByRole("link", { name: "Your brief" }).click();
  await expect(page.getByText("Your brief is being used right now.")).toBeVisible();
  await expect(page.getByLabel("What kind of products?")).toBeDisabled();
  await page.getByRole("link", { name: "business plan" }).first().click();

  await answer(page);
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
  // The card has the same room above and below its button.
  const room = await page.getByRole("button", { name: "Create my business plan" }).evaluate((button) => {
    const card = button.closest(".card")!.getBoundingClientRect();
    const own = button.getBoundingClientRect();
    return [own.top - card.top, card.bottom - own.bottom].map(Math.round);
  });
  expect(room[0]).toBe(room[1]);
  await page.getByRole("button", { name: "Create my business plan" }).click();
  await answer(page);
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
    await page.screenshot({ path: `test-results/plan-${width}.png`, fullPage: true });
  }
});
