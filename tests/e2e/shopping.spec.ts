/** From a shared link to the cart, in English and Somali (specs/005-customer-journey, Stories 1 to 3). */

import { devices, expect, test, type Page } from "@playwright/test";
import { WORDS } from "../../storefront/src/lib/words.ts";
import { check, problems } from "./check";
import { approveAll } from "./steps";

const BUILDING = 200_000;

/** Makes a picture of the open product, and uses it. */
async function newPicture(page: Page) {
  await page.getByRole("button", { name: "Create a new picture" }).click();
  await page.getByRole("button", { name: "Keep this one" }).click({ timeout: 60_000 });
  await expect(page.getByRole("button", { name: "Keep this one" })).toHaveCount(0);
}

/** Asks a store without a page. Not every computer knows the names below "localhost" outside of a browser. */
const ask = (page: Page, address: string, path: string) =>
  page.request.get(`http://127.0.0.1:8103${path}`, { headers: { Host: new URL(address).host }, maxRedirects: 0 });

async function publish(page: Page, store: string) {
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
}

test("a shopper follows a link, finds products, and fills a cart", async ({ page, browser }) => {
  test.setTimeout(1_200_000);
  page.setDefaultTimeout(15_000);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");

  // Three pictures of one product. The owner chooses which ones are shown, and in which order.
  await page.goto(`${store}/images`);
  await page.getByRole("button", { name: "Open Morning candle" }).click();
  for (let made = 0; made < 3; made++) await newPicture(page);
  const shown = page.locator("section[aria-labelledby=earlier] li");
  await expect(shown).toHaveCount(2);
  await shown.nth(0).getByRole("button", { name: "Show too" }).click();
  await expect(shown.nth(0)).toContainText("Picture 2");
  await shown.nth(1).getByRole("button", { name: "Show too" }).click();
  await expect(shown.nth(1)).toContainText("Picture 3");
  const last = await shown.nth(1).locator("img").getAttribute("src");
  await shown.nth(1).getByRole("button", { name: "Move forward" }).click();
  await expect(shown.nth(0).locator("img")).toHaveAttribute("src", last!);
  await check(page, "Pictures of a product");

  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Change contact…" }).click();
  await page.getByLabel("Your name, or the name of your business").fill("Amina");
  await page.getByLabel("Phone (only if you want)").fill("+252 61 2345678");
  await page.getByLabel("Shoppers can write to this number with WhatsApp").check();
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByRole("button", { name: "Change contact…" })).toBeVisible();
  await page.goto(`${store}/preview`);
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.locator('iframe[title="Your store"]')).toBeVisible({ timeout: BUILDING });
  await publish(page, store);
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;

  // Without any script, as on a slow or an old phone.
  const plain = await (await browser.newContext({ javaScriptEnabled: false })).newPage();
  await plain.goto(`${address}/products`);
  await plain.getByRole("searchbox").fill("morning");
  await plain.getByRole("button", { name: "Search" }).click();
  await expect(plain).toHaveURL(`${address}/search/morning`);
  await expect(plain.getByRole("heading", { name: "1 product for “morning”" })).toBeVisible();

  const phone = await browser.newContext({ ...devices["Pixel 7"] });
  const shopper = await phone.newPage();
  shopper.setDefaultTimeout(15_000);
  await shopper.goto(address);
  await shopper.getByRole("link", { name: "Search", exact: true }).click();
  await shopper.getByRole("searchbox").fill("MÓRN");
  await shopper.getByRole("searchbox").press("Enter");
  await expect(shopper.locator("main a.card")).toHaveText([/Morning candle/]);
  // The filters keep the words.
  await shopper.getByLabel("Sort by").selectOption("price_low");
  await shopper.getByRole("button", { name: "Show products" }).click();
  await expect(shopper).toHaveURL(/\/search\/M%C3%93RN\?.*sort=price_low/);
  await expect(shopper.locator("main a.card")).toHaveText([/Morning candle/]);
  await shopper.getByRole("searchbox").fill("50% off? a/b");
  await shopper.getByRole("searchbox").press("Enter");
  await expect(shopper.getByRole("heading", { name: "Nothing for “50% off? a/b”" })).toBeVisible();
  await expect(shopper.locator(".ways a").first()).toBeVisible();
  await check(shopper, "Store: nothing found");
  await shopper.getByRole("main").getByRole("link", { name: "See all products" }).click();
  await shopper.getByRole("link", { name: "Morning candle" }).click();
  await expect(shopper.getByRole("heading", { level: 1, name: "Morning candle" })).toBeVisible();

  // What a messenger reads: the name, the price, and a picture that it can load.
  const about = (name: string) => shopper.locator(`meta[property="og:${name}"]`).first().getAttribute("content");
  expect(await about("title")).toBe("Morning candle");
  expect(await about("site_name")).toBe("Bee & Co");
  expect(await about("description")).toMatch(/^\$\d/);
  const picture = (await about("image"))!;
  expect(picture.startsWith(`${address}/images/`)).toBe(true);
  expect((await ask(shopper, address, new URL(picture).pathname)).headers()["content-type"]).toBe("image/webp");
  expect(await shopper.locator('meta[name="robots"]').getAttribute("content")).toContain("noindex");

  // Three pictures: with a finger or a small one, enlarged, and back again with the keyboard.
  const strip = shopper.locator(".strip");
  await expect(strip.locator("button")).toHaveCount(3);
  await shopper.getByRole("button", { name: "Picture 3 of 3", exact: true }).click();
  await expect(shopper.getByRole("button", { name: "Picture 3 of 3", exact: true })).toHaveAttribute("aria-current", "true");
  await expect.poll(() => strip.evaluate((one) => Math.round(one.scrollLeft / one.clientWidth))).toBe(2);
  const third = strip.getByRole("button", { name: /Enlarge.*Picture 3 of 3/ });
  await third.focus();
  await shopper.keyboard.press("Enter");
  await expect(shopper.getByRole("dialog")).toBeVisible();
  await check(shopper, "Store: a large picture");
  await shopper.keyboard.press("Escape");
  await expect(shopper.getByRole("dialog")).toBeHidden();
  await expect(third).toBeFocused();
  await expect(shopper.getByRole("heading", { name: "You may also like" })).toBeVisible();
  await expect(shopper.locator("section a.card")).not.toHaveText([/Morning candle/]);
  await check(shopper, "Store: a product with pictures");

  // A question goes to the owner, with the product's name in it. Nobody is contacted here.
  const question = await shopper.getByRole("link", { name: "Ask the owner about this product" }).getAttribute("href");
  const chat = await ask(shopper, address, question!);
  expect(chat.headers()["location"]).toMatch(/^https:\/\/wa\.me\/252612345678\?text=.*Morning%20candle/);

  // Three wanted, two left.
  await shopper.getByLabel("Quantity").selectOption("3");
  await shopper.getByRole("button", { name: "Add to cart" }).click();
  await expect(shopper.getByText("Added to your cart.")).toBeVisible();
  await page.goto(`${store}/stock`);
  await page.getByRole("button", { name: "Start counting Morning candle" }).click();
  await page.getByLabel("Pieces of Morning candle").fill("2");
  await page.getByLabel("Pieces of Morning candle").press("Enter");
  await expect(page.locator(".rows > li").filter({ hasText: "Morning candle" })).toContainText("Almost sold out");
  await shopper.goto(`${address}/cart`);
  await expect(shopper.getByText("Only 2 are left.")).toBeVisible();
  await expect(shopper.getByRole("link", { name: "Go to checkout" })).toHaveCount(0);
  await check(shopper, "Store: only two are left");
  await shopper.getByRole("button", { name: "Take 2 Morning candle" }).click();
  await expect(shopper.getByLabel("Quantity of Morning candle")).toHaveValue("2");
  await expect(shopper.getByRole("link", { name: "Go to checkout" })).toBeVisible();

  // The same store in Somali. No English word of ours is left.
  await page.goto(`${store}/preview`);
  await page.getByLabel("Language", { exact: true }).selectOption("so");
  await page.getByRole("button", { name: "Save the language" }).click();
  await check(page, "Your store: language");
  await page.getByRole("button", { name: "Update my store" }).click();
  await expect(page.getByText("Your store can be updated")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Cancel this work" })).toHaveCount(0, { timeout: BUILDING });
  await publish(page, store);
  // The earlier version stays online until the new one has passed its test.
  await expect(async () => {
    await shopper.goto(address);
    await expect(shopper.locator("html")).toHaveAttribute("lang", "so", { timeout: 1_000 });
  }).toPass({ timeout: BUILDING, intervals: [3_000] });
  const english = Object.values(WORDS.en).filter((one): one is string => typeof one === "string" && one.length > 3);
  const somali = Object.values(WORDS.so).join("\n");
  for (const path of ["/", "/products", "/search", "/search/zzzz", "/cart", "/checkout", "/nothing-here"]) {
    await shopper.goto(address + path);
    await expect(shopper.locator("html")).toHaveAttribute("lang", "so");
    await expect(shopper.locator("main h1")).toBeVisible();
    const seen = (await shopper.locator("body").innerText()).split("\n").map((line) => line.trim());
    expect(seen.filter((line) => english.includes(line) && !somali.includes(line)), path).toEqual([]);
    await check(shopper, `Store in Somali${path.replaceAll("/", " ")}`);
  }
  expect(problems, problems.join("\n")).toEqual([]);
});
