import { devices, expect, test, type Page } from "@playwright/test";
import { check, problems as pageProblems } from "./check";
import { approveAll } from "./steps";

const BUILDING = 200_000;

/** The line is at the end of the page, can be read, and is not covered. */
async function seesLine(page: Page) {
  const line = page.locator("sb-line");
  await expect(line).toHaveCount(1);
  const state = await line.evaluate((element) => {
    window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" });
    const box = element.getBoundingClientRect();
    const link = element.querySelector("a")!;
    const at = link.getBoundingClientRect();
    const top = document.elementFromPoint(at.x + at.width / 2, at.y + at.height / 2);
    const { opacity, visibility, color } = getComputedStyle(link);
    return { height: box.height, linkHeight: at.height, above: top === link ? "" : (top?.outerHTML.slice(0, 200) ?? "outside of the window"), opacity, visibility, color };
  });
  expect(state.height).toBeGreaterThan(20);
  expect(state.linkHeight).toBeGreaterThanOrEqual(24);
  expect(state).toMatchObject({ above: "", opacity: "1", visibility: "visible", color: "rgb(11, 79, 138)" });
}

test("every page of a store says who is behind it", async ({ page, browser }) => {
  test.setTimeout(600_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  await page.getByRole("button", { name: "Create my store" }).click();
  const preview = page.frameLocator('iframe[title="Your store"]');
  await expect(preview.getByText("Report this store")).toBeVisible({ timeout: BUILDING });
  await expect(preview.locator("sb-line a")).toHaveCount(0); // it leads nowhere in a preview
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Change contact…" }).click();
  await page.getByLabel("Phone (only if you want)").fill("0612345678");
  await page.getByLabel("Your name, or the name of your business").fill("Amina & Daughters");
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByText("Begin with + and the number of your country")).toBeVisible();
  await page.screenshot({ path: "test-results/contact-form.png", fullPage: true });
  await page.getByLabel("Phone (only if you want)").fill("+252 61 2345678");
  await page.getByLabel("Shoppers can write to this number with WhatsApp").check();
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByText("+252612345678 (WhatsApp)")).toBeVisible();
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;

  const shopper = await (await browser.newContext({ ...devices["Pixel 7"] })).newPage();
  shopper.setDefaultTimeout(15_000);
  const problems: string[] = [];
  shopper.on("console", (one) => one.type() === "error" && problems.push(one.text()));
  shopper.on("pageerror", (error) => problems.push(error.message));
  await shopper.goto(address);
  await seesLine(shopper);
  await shopper.waitForTimeout(1_500); // until the store's own program has taken over
  await seesLine(shopper);
  await shopper.screenshot({ path: "test-results/store-line.png" });
  // Moving inside the store does not load a new page.
  await shopper.evaluate(() => ((window as unknown as { same: boolean }).same = true));
  await shopper.getByRole("main").getByRole("link", { name: /Morning candle|products/i }).first().click();
  await expect(shopper).toHaveURL(/products/);
  await seesLine(shopper);
  if (!/products\/./.test(shopper.url())) await shopper.getByRole("link", { name: "Morning candle" }).first().click();
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await expect(shopper.getByText("Added to your cart.")).toBeVisible();
  await shopper.getByRole("link", { name: "View cart" }).click();
  await shopper.getByRole("link", { name: "Go to checkout" }).click();
  await expect(shopper.getByLabel("Name")).toBeVisible();
  expect(await shopper.evaluate(() => (window as unknown as { same?: boolean }).same)).toBe(true);
  await seesLine(shopper);
  await shopper.goBack();
  await seesLine(shopper);
  await shopper.reload();
  await seesLine(shopper);
  // Who is behind it, and a report, in three presses at most.
  await shopper.getByRole("link", { name: "Contact", exact: true }).first().click();
  await expect(shopper.getByRole("heading", { name: "Who is behind this store" })).toBeVisible();
  await expect(shopper.getByText("Amina & Daughters")).toBeVisible();
  await expect(shopper.getByRole("link", { name: "+252612345678" }).last()).toHaveAttribute("href", "https://wa.me/252612345678");
  await shopper.screenshot({ path: "test-results/store-contact.png", fullPage: true });
  await shopper.getByRole("link", { name: "Soomaali" }).click();
  await expect(shopper.getByRole("heading", { name: "Cidda leh dukaankan" })).toBeVisible();
  await shopper.getByRole("link", { name: "Ka warbixi dukaankan" }).click();
  await shopper.getByLabel("Maxaad aragtay?").fill("Tijaabo.");
  await shopper.screenshot({ path: "test-results/store-report.png", fullPage: true });
  await shopper.getByRole("button", { name: "Dir" }).click();
  await expect(shopper.getByRole("heading", { name: "Mahadsanid" })).toBeVisible();
  await shopper.getByRole("link", { name: "Ku noqo dukaanka" }).click();
  await seesLine(shopper);

  // A design that tries to hide it.
  await shopper.addStyleTag({
    content: `a, div, span, body > * { display: none !important; opacity: 0 !important; color: transparent !important; }
      body, html { opacity: 0.01 !important; } sb-line, [role=note] { position: fixed !important; left: -999px !important; height: 0 !important; }`,
  });
  await seesLine(shopper);
  expect(problems).toEqual([]);

  await shopper.goto(`${address}/-/privacy`);
  await expect(shopper.getByRole("heading", { level: 1, name: "Privacy" })).toBeVisible();
  await check(shopper, "Store: privacy");
  await shopper.goto(`${address}/-/privacy?lang=so`);
  await expect(shopper.getByRole("heading", { level: 1, name: "Asturnaanta" })).toBeVisible();
  await check(shopper, "Store: privacy in Somali");
  expect(problems, problems.join("\n")).toEqual([]);
  await shopper.goto(`${address}/-/nothing`); // the browser itself notes this one as a problem
  await check(shopper, "Store: nothing here");
  expect(pageProblems, pageProblems.join("\n")).toEqual([]);
});

test("short answers for everybody", async ({ page }) => {
  await page.goto("/help");
  await expect(page.getByRole("heading", { level: 1, name: "Help" })).toBeVisible();
  await page.getByText("How do shoppers pay me?").click();
  await expect(page.getByText("Store Builder never receives the money.")).toBeVisible();
  await check(page, "Help");
  expect(pageProblems, pageProblems.join("\n")).toEqual([]);
});

test("the legal pages are drafts until somebody approves them", async ({ page }) => {
  await page.goto("/");
  for (const [link, title] of [["Privacy", "Privacy"], ["Terms", "Terms"]] as const) {
    await page.getByRole("contentinfo").getByRole("link", { name: link }).click();
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    await expect(page.getByText("This is a draft.")).toBeVisible();
    await expect(page.getByText("Test Operator, Testland").first()).toBeVisible();
  }
  await page.getByRole("button", { name: "Soomaali" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Shuruudaha" })).toBeVisible();
  await page.screenshot({ path: "test-results/terms-so.png" });
  await page.getByRole("contentinfo").getByRole("link", { name: "Xiriir" }).click();
  await expect(page.getByRole("link", { name: "operator@example.com" })).toBeVisible();
});
