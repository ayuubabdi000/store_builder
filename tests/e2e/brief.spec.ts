import { expect, test, type Page } from "@playwright/test";

const answers = {
  "What is your business?": "Hand-poured candles made from local beeswax.",
  "What kind of products?": "Candles",
  "Who are your customers?": "People who like natural homes",
};

async function register(page: Page) {
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
}

async function openNewBrief(page: Page) {
  await page.goto("/register");
  await register(page);
  await page.getByRole("button", { name: "I only have an idea" }).click();
  await page.getByRole("button", { name: "Create store" }).click();
  await expect(page.getByRole("banner").getByText("New store")).toBeVisible(); // until its brand has a name
}

async function expectAnswers(page: Page) {
  for (const [label, text] of Object.entries(answers)) {
    await expect(page.getByLabel(label)).toHaveValue(text);
  }
}

async function fill(page: Page) {
  if (!(await page.getByLabel("What kind of products?").isVisible())) await page.getByText("More details, if you like").click();
  for (const [label, text] of Object.entries(answers)) await page.getByLabel(label).fill(text);
}

test("one text is enough, and the idea is kept", async ({ page }) => {
  await openNewBrief(page);
  const brief = page.url();
  const start = page.getByRole("button", { name: "Create my business plan" });
  await start.click();
  await expect(page.locator(".problem")).toHaveCount(1);
  await expect(page.getByLabel("What is your business?")).toBeFocused();
  await expect(page.getByLabel("What kind of products?")).toBeHidden(); // nobody has to fill it in
  await expect(page.getByLabel("Country of your customers")).toHaveValue("Somalia");

  await page.getByLabel("What is your business?").fill(answers["What is your business?"]);
  await start.click();
  await planned(page);
  await openDetails(page);
  await expect(page.getByLabel("Market")).toHaveValue("Somalia");
  await expect(page.getByLabel("Name of your store")).toHaveValue("Example Store");
  await page.getByRole("button", { name: "Close the details" }).click();
  await page.getByRole("button", { name: "Cancel this work" }).click();
  await expect(page.getByText("Cancelled. Nothing was lost.")).toBeVisible();

  await page.goto(brief);
  await expect(page.getByLabel("What is your business?")).toHaveValue(answers["What is your business?"]);
  await expect(page.getByText("Your idea is saved.")).toBeVisible();
  await page.getByText("More details, if you like").click();
  await page.getByLabel("What kind of products?").fill("Soap");
  await expect(page.getByText("Your idea is saved.")).toBeHidden();
  await expect(start).toBeEnabled();
});

test("text survives leaving at once by link, Back button, and reload", async ({ page }) => {
  await openNewBrief(page);
  await fill(page);
  await page.getByRole("link", { name: "All stores" }).click(); // before the automatic save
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

test("a page that was prepared just before a save shows the saved text", async ({ page }) => {
  await openNewBrief(page);
  await fill(page);
  await expect(page.getByText("All changes saved")).toBeVisible();
  const products = page.getByLabel("What kind of products?");
  const address = page.url();
  // The new page is prepared first, then the open one saves, and only then the new one arrives.
  await page.route(address, async (route) => {
    const early = await route.fetch();
    await saved;
    await route.fulfill({ response: early });
  });
  const saved = page.waitForResponse((one) => one.request().method() === "PUT" && one.ok()).then((one) => one.finished());
  await products.fill("Beeswax candles");
  await page.reload();
  await expect(products).toHaveValue("Beeswax candles");
  await page.getByLabel("Who are your customers?").fill("Everybody");
  await expect(page.getByText("All changes saved")).toBeVisible();
  await page.unroute(address);
  await page.evaluate(() => sessionStorage.clear());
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

test("an idea typed on the first page follows the person into their brief", async ({ page }) => {
  const idea = "A calm little shop for handmade ceramics.";
  await page.goto("/");
  await page.getByRole("button", { name: "I only have an idea" }).click();
  // One input with one border, also while somebody writes in it.
  const box = page.getByLabel("Describe your store idea");
  await page.getByRole("button", { name: "Handmade bags for women" }).click();
  await expect(box).toBeFocused();
  await expect(box).toHaveValue("Handmade bags for women");
  await box.fill(idea);
  await expect(page.locator(".chat-box :is(input, textarea)")).toHaveCount(1);
  await expect(box).toHaveCSS("border-top-width", "0px");
  await expect(box).toHaveCSS("outline-style", "none");
  await page.getByRole("button", { name: "Start building" }).click();
  await register(page);

  await expect(page.getByLabel("Describe your store idea")).toHaveValue(idea);
  // Shift and Enter make a new line, and Enter alone sends it.
  await box.press("End");
  await box.press("Shift+Enter");
  await expect(box).toHaveValue(`${idea}\n`);
  await box.press("Enter");
  await expect(page.getByLabel("What is your business?")).toHaveValue(idea);

  await page.getByRole("link", { name: "All stores" }).click();
  await page.getByRole("button", { name: "I only have an idea" }).click();
  await expect(page.getByLabel("Describe your store idea")).toHaveValue("");
});

// One account for all widths, because an address may only create 20 in 15 minutes.
test("pages fit narrow and wide screens", async ({ page }) => {
  const fits = async () => {
    for (const width of [360, 768, 1440]) {
      await page.setViewportSize({ width, height: 800 });
      const extra = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(extra, `at ${width} pixels`).toBe(0);
    }
  };
  await page.goto("/");
  await fits();
  await openNewBrief(page);
  await fits();
  await page.getByRole("link", { name: "All stores" }).click();
  await expect(page.getByText("Brief not finished")).toBeVisible();
  await fits();
});
