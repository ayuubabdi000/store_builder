import { expect, test, type Page } from "@playwright/test";

const answers = {
  "What is your business?": "Hand-poured candles made from local beeswax.",
  "What kind of products?": "Candles",
  "Who are your customers?": "People who like natural homes",
};

async function openNewBrief(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Store name").fill("Candle shop");
  await page.getByRole("button", { name: "Create store" }).click();
  await expect(page.getByRole("heading", { name: "Candle shop" })).toBeVisible();
}

async function expectAnswers(page: Page) {
  for (const [label, text] of Object.entries(answers)) {
    await expect(page.getByLabel(label)).toHaveValue(text);
  }
}

async function fill(page: Page) {
  for (const [label, text] of Object.entries(answers)) await page.getByLabel(label).fill(text);
}

test("missing answers are named, and a complete brief is submitted and kept", async ({ page }) => {
  await openNewBrief(page);
  await page.getByRole("button", { name: "Submit brief" }).click();
  await expect(page.locator(".problem")).toHaveCount(3);
  await expect(page.getByLabel("What is your business?")).toBeFocused();

  await fill(page);
  await page.getByRole("button", { name: "Submit brief" }).click();
  await expect(page.getByText("Your brief is submitted.")).toBeVisible();
  await expect(page.locator(".problem")).toHaveCount(0);

  await page.reload();
  await expectAnswers(page);
  await expect(page.getByText("Your brief is submitted.")).toBeVisible();

  await page.getByLabel("What kind of products?").fill("Soap");
  await expect(page.getByText("Your brief is submitted.")).toBeHidden();
  await expect(page.getByRole("button", { name: "Submit brief" })).toBeEnabled();
});

test("text survives leaving at once by link, Back button, and reload", async ({ page }) => {
  await openNewBrief(page);
  await fill(page);
  await page.getByRole("link", { name: "Your stores" }).click(); // before the automatic save
  await expect(page.getByText("Brief not finished")).toBeVisible();
  await page.goBack();
  await expectAnswers(page);

  const products = page.getByLabel("What kind of products?");
  await products.fill("Beeswax candles");
  await page.reload();
  await expect(products).toHaveValue("Beeswax candles");
  await expect(page.getByText("All changes saved")).toBeVisible();
  await page.evaluate(() => sessionStorage.clear()); // so that only the server's copy is left
  await page.reload();
  await expect(products).toHaveValue("Beeswax candles");
});

test("a failed save says so, then recovers by itself", async ({ page }) => {
  await openNewBrief(page);
  await page.route("**/brief", (route) =>
    route.request().method() === "PUT" ? route.abort() : route.continue(),
  );
  await fill(page);
  await expect(page.getByText("Not saved yet.")).toBeVisible();
  await expect(page.getByText("All changes saved")).toBeHidden();
  await page.unroute("**/brief");
  await expect(page.getByText("All changes saved")).toBeVisible({ timeout: 10_000 });
  await page.reload();
  await expectAnswers(page);
});
