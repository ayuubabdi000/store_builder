import { expect, test, type Page } from "@playwright/test";

async function submitBrief(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Store name").fill("Candle shop");
  await page.getByRole("button", { name: "Create store" }).click();
  await page.getByLabel("What is your business?").fill("Hand-poured candles made from beeswax.");
  await page.getByLabel("What kind of products?").fill("Candles");
  await page.getByLabel("Who are your customers?").fill("People who like natural homes");
  await page.getByRole("button", { name: "Submit brief" }).click();
  await page.getByRole("link", { name: "business plan" }).click();
}

async function answer(page: Page) {
  await page.getByLabel("Where do your customers live?").fill("Kenya");
  await page.getByLabel("What is the most you want to buy").fill("20");
  await page.getByRole("button", { name: "Send answers" }).click();
  await expect(page.getByRole("heading", { name: "Products to find" })).toBeVisible();
}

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
  await expect(page.getByText("Your plan is confirmed.")).toBeVisible();

  await page.reload();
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
