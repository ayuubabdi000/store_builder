/** Everything that people see, checked for accessibility, with a keyboard, and at three widths. */

import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Locator, type Page } from "@playwright/test";
import { answer } from "./steps";
import { newestLink } from "./letters";

const BUILDING = 200_000;
const RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const problems: string[] = [];

/** What is too small to press or to read. Links inside a sentence are as high as their line. */
function sizes(): string[] {
  const found: string[] = [];
  const shown = (one: Element) => one.checkVisibility({ visibilityProperty: true });
  const small = (what: string, all: string, is: (one: Element) => boolean) => {
    for (const one of document.querySelectorAll(all))
      if (shown(one) && is(one)) found.push(`${what}: ${one.tagName} ${one.className} ${one.textContent?.trim().slice(0, 40)}`);
  };
  const letters = (one: Element) => parseFloat(getComputedStyle(one).fontSize);
  small("too low", "button, summary, select, textarea, input:not([type=checkbox]), label:has([type=checkbox]), a", (one) => {
    if (one.tagName === "A" && getComputedStyle(one).display === "inline") return false;
    return one.getBoundingClientRect().height < 43.5;
  });
  small("too small to read", "p:not(.hint, .problem), li, input:not([type=checkbox]), textarea, select", (one) => letters(one) < 16 && !one.closest(".tags, .hint"));
  small("too small", "body *", (one) => [...one.childNodes].some((n) => n.nodeType === 3 && n.textContent?.trim()) && letters(one) < 13);
  return found;
}

/** Looks for problems now, and reports all of them at the end. */
async function check(page: Page, name: string) {
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    if (extra > 0) problems.push(`${name} at ${width}: ${extra} pixels too wide`);
    // Stores have designs of their own, so these sizes are only for the workspace.
    const ours = page.url().startsWith("http://localhost:3100");
    if (ours)
      for (const problem of await page.evaluate(sizes)) problems.push(`${name} at ${width}: ${problem}`);
    for (const mode of ours ? (["dark", "light"] as const) : (["light"] as const)) {
      await page.emulateMedia({ colorScheme: mode });
      // "Skip to content" covers the menu while it has the focus, which is right. When this tool closes its
      // helper page, the browser can give that link the focus, although nobody pressed a key.
      await page.evaluate(() => document.activeElement instanceof HTMLElement && document.activeElement.matches(".skip") && document.activeElement.blur());
      // A color that is still fading is not the one that people read. A turning sign never ends.
      await page.evaluate(() =>
        Promise.allSettled(
          document.getAnimations().filter((one) => one.effect?.getComputedTiming().endTime !== Infinity).map((one) => one.finished),
        ),
      );
      if (process.env.PICTURES && width !== 768)
        await page.screenshot({ path: `${process.env.PICTURES}/${name.replace(":", "")}-${width}${mode === "dark" ? "-dark" : ""}.png`, fullPage: true });
      // The preview is a store of its own, which is checked at its public address.
      const found = await new AxeBuilder({ page }).withTags(RULES).exclude("iframe").analyze();
      for (const { id, impact, nodes } of found.violations)
        problems.push(`${name} at ${width}, ${mode}: ${impact} ${id} ${nodes.map((n) => n.target.join(" ")).join(" | ")}`);
    }
  }
}

/** Moves with the Tab key until this has the focus, and expects to see where the focus is. */
async function reach(page: Page, target: Locator) {
  await expect(target).toBeVisible();
  for (let presses = 0; presses < 150; presses++) {
    if (await target.evaluate((element) => element === document.activeElement)) {
      const seen = await target.evaluate((element) => {
        const visible = (one: Element | null) => {
          if (!one) return false;
          const { outlineStyle, outlineWidth, boxShadow } = getComputedStyle(one);
          return (outlineStyle !== "none" && outlineWidth !== "0px") || boxShadow !== "none";
        };
        return visible(element) || visible(element.closest("label"));
      });
      if (!seen) problems.push(`No visible focus: ${target}`);
      return;
    }
    await page.keyboard.press("Tab");
  }
  throw new Error(`The keyboard cannot reach ${target}`);
}

async function press(page: Page, target: Locator) {
  await expect(target).toBeEnabled();
  await reach(page, target);
  await page.keyboard.press("Enter");
}

async function write(page: Page, target: Locator, text: string) {
  await reach(page, target);
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.type(text);
}

test("the whole journey works with only a keyboard, and every page is accessible", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  const asked = new Set<string>();
  page.on("request", (one) => /^https?:/.test(one.url()) && asked.add(new URL(one.url()).host));
  const link = (name: string | RegExp) => page.getByRole("main").getByRole("link", { name });

  await page.goto("/");
  await check(page, "Start");
  await page.goto("/nothing-here");
  await expect(page.getByRole("link", { name: "Go to your stores" })).toBeVisible();
  await check(page, "Not found");
  for (const name of ["Privacy", "Terms", "Contact"]) {
    await page.goto(`/${name.toLowerCase()}`);
    await check(page, name);
  }
  await page.goto("/sign-in");
  await check(page, "Sign in");
  await page.goto("/register");
  await check(page, "Register");
  await press(page, button("Soomaali"));
  await expect(page.getByRole("heading", { level: 1, name: "Samee akoonkaaga" })).toBeVisible();
  await check(page, "Register in Somali");
  await press(page, button("English"));
  await expect(page.getByRole("heading", { level: 1, name: "Create your account" })).toBeVisible();
  const email = `e2e-${crypto.randomUUID()}@example.com`;
  await write(page, page.getByLabel("Email"), email);
  await write(page, page.getByLabel("Password"), "a long test password");
  await press(page, button("Create account"));
  await expect(page.getByLabel("Store name")).toBeVisible();
  await check(page, "Your stores");
  await page.goto("/account");
  await press(page, button("Change password…"));
  await check(page, "Account before confirming");
  await page.goto(await newestLink(email));
  await expect(button("Yes, confirm it")).toBeVisible();
  await check(page, "Link");
  await press(page, button("Yes, confirm it"));
  await expect(page.getByRole("heading", { name: "Your email address is confirmed." })).toBeFocused();
  await check(page, "Link used");
  await page.goto("/link#nothing");
  await expect(page.getByRole("heading", { name: "This link does not work any more" })).toBeVisible();
  await page.goto("/forgot");
  await check(page, "Forgot");
  await write(page, page.getByLabel("Email"), email);
  await press(page, button("Send me a link"));
  await expect(page.getByRole("heading", { name: "Look into your mailbox" })).toBeFocused();
  await page.goto(await newestLink(email, 2));
  await expect(page.getByLabel("New password")).toBeVisible();
  await check(page, "New password");
  await page.goto("/workspaces");
  await write(page, page.getByLabel("Store name"), "Candle shop");
  await press(page, button("Create store"));

  await expect(page.getByLabel("What is your business?")).toBeVisible();
  await press(page, button("Submit brief"));
  await expect(page.locator(".problem")).toHaveCount(3);
  await check(page, "Brief with problems");
  await write(page, page.getByLabel("What is your business?"), "Hand-poured candles made from beeswax.");
  await write(page, page.getByLabel("What kind of products?"), "Candles");
  await write(page, page.getByLabel("Who are your customers?"), "People who like natural homes");
  await press(page, button("Submit brief"));
  await press(page, page.getByRole("link", { name: "business plan" }));
  await expect(button("Create my business plan")).toBeVisible();
  await check(page, "Before the plan");
  await press(page, button("Create my business plan"));
  await expect(page.getByLabel("Where do your customers live?")).toBeVisible();
  await check(page, "Questions");
  await answer(page);
  await check(page, "Plan");
  await press(page, button("Confirm this plan"));
  await expect(page.getByRole("heading", { name: "Name and words" })).toBeVisible();
  await check(page, "Brand");
  await press(page, button("Approve this brand"));
  await press(page, page.getByRole("link", { name: "review your products" }));

  await expect(page.locator(".product h3").first()).toBeVisible();
  await check(page, "Products");
  await press(page, button(/^Edit /).first());
  await expect(page.getByLabel("Price (USD)")).toBeVisible();
  await check(page, "Edit a product");
  await write(page, page.getByLabel("Name", { exact: true }), "Morning candle");
  await press(page, button("Save product"));
  await expect(page.getByRole("heading", { name: "Morning candle" })).toBeVisible();
  const store = page.url().replace(/\/products$/, "");
  await page.goto(`${store}/products/search`);
  await check(page, "Search");
  await write(page, page.getByLabel("What are you looking for?"), "candle");
  await press(page, button("Search"));
  await expect(page.locator(".finds .product").first()).toBeVisible();
  await check(page, "Search results");
  await page.goto(`${store}/images`);
  await expect(button("Open Main picture")).toBeVisible();
  await check(page, "Pictures");
  await press(page, button("Open Main picture"));
  await expect(button("Create a new picture")).toBeVisible();
  await check(page, "One picture");

  await page.goto(`${store}/products`);
  await press(page, button(/^Approve \d+ products$/));
  await press(page, page.getByRole("link", { name: "create your store" }));
  await check(page, "Before the store");
  await press(page, button("Create my store"));
  await check(page, "Creating the store");
  await expect(page.getByText("Only you can see this.")).toBeVisible({ timeout: BUILDING });
  await check(page, "Your store");

  await page.goto(`${store}/edit`);
  await check(page, "Ask for a change");
  await write(page, page.getByLabel("What do you want to change?"), "Make the buttons square");
  await press(page, button("Make this change"));
  await expect(link("Look at the change")).toBeVisible({ timeout: BUILDING });
  await press(page, link("Look at the change"));
  await expect(button("Accept this change")).toBeVisible();
  await reach(page, page.locator("summary").last());
  await page.keyboard.press("Enter");
  await check(page, "Look at a change");
  await press(page, button("Accept this change"));
  await expect(page.getByRole("heading", { name: "You accepted this change" })).toBeVisible({ timeout: 15_000 }); // a preview may start at the same time

  await page.goto(`${store}/deploy`);
  await check(page, "Publish without a contact");
  await write(page, page.getByLabel("Your name, or the name of your business"), "Bee Keeper");
  await press(page, button("Save contact"));
  await press(page, button("Publish this version"));
  await check(page, "Before publishing");
  await press(page, button("Yes, make it public"));
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: BUILDING });
  await check(page, "Published");
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;

  const shopper = await (await browser.newContext()).newPage();
  shopper.setDefaultTimeout(15_000);
  const go = (name: string | RegExp) => shopper.getByRole("link", { name }).first();
  await shopper.goto(address);
  await check(shopper, "Store: home");
  await shopper.keyboard.press("Home");
  await press(shopper, shopper.getByRole("link", { name: "Skip to content" }));
  await press(shopper, shopper.getByRole("main").getByRole("link", { name: /shop now/i }).first());
  await expect(shopper.getByRole("heading", { level: 1 })).toBeVisible();
  await shopper.goto(`${address}/products`);
  await check(shopper, "Store: products");
  await press(shopper, go("Morning candle"));
  await expect(shopper.getByRole("button", { name: "Add to cart" })).toBeEnabled();
  await check(shopper, "Store: a product");
  await press(shopper, shopper.getByRole("button", { name: "Add to cart" }));
  await expect(shopper.getByText("Added to your cart.")).toBeVisible();
  await press(shopper, go("View cart"));
  await expect(shopper.locator(".cart-lines li")).toHaveCount(1);
  await check(shopper, "Store: cart");
  await press(shopper, go("Go to checkout"));
  await expect(shopper.getByLabel("Name")).toBeVisible();
  await press(shopper, shopper.getByRole("button", { name: "Place test order" }));
  await expect(shopper.getByText("Enter your name")).toBeVisible();
  await check(shopper, "Store: checkout with problems");
  await write(shopper, shopper.getByLabel("Name"), "Asha Noor");
  await write(shopper, shopper.getByLabel("Email"), "asha@example.com");
  await press(shopper, shopper.getByRole("button", { name: "Place test order" }));
  await expect(shopper.getByRole("heading", { name: "Test order 1 is recorded" })).toBeFocused();
  await check(shopper, "Store: confirmation");
  for (const [name, path] of [["about", "/about"], ["not found", "/nothing-here"]] as const) {
    await shopper.goto(address + path);
    await check(shopper, `Store: ${name}`);
  }
  await shopper.setViewportSize({ width: 360, height: 800 });
  await shopper.goto(address);
  await press(shopper, shopper.getByRole("button", { name: "Menu" }));
  await expect(shopper.getByRole("navigation", { name: "Main" })).toBeVisible();
  await check(shopper, "Store: open menu");

  // The pages of a store that Store Builder answers itself.
  await shopper.goto(`${address}/-/contact`);
  await check(shopper, "Store: who is behind it");
  await shopper.goto(`${address}/-/report?lang=so`);
  await check(shopper, "Store: report in Somali");
  await shopper.goto(`${address}/-/report`);
  await write(shopper, shopper.getByLabel("What did you see?"), "Only a test.");
  await press(shopper, shopper.getByRole("button", { name: "Send" }));
  await expect(shopper.getByRole("heading", { name: "Thank you" })).toBeVisible();

  await page.goto(`${store}/orders`);
  await check(page, "Test orders");

  // Closing, deleting, and the account.
  await page.goto(`${store}/deploy`);
  await press(page, page.getByRole("button", { name: "Delete this store…" }));
  await check(page, "Publish");
  await press(page, page.getByRole("button", { name: "Take offline…" }));
  await press(page, page.getByRole("button", { name: "Yes, take it offline" }));
  await expect(page.getByRole("heading", { name: "Your store is offline" })).toBeFocused();
  await check(page, "Publish");
  await press(page, page.getByRole("button", { name: "Put it back online" }));
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeFocused();
  await page.goto("/account");
  await press(page, page.getByRole("button", { name: "Delete my account…" }));
  await check(page, "Your account");
  await page.goto(`${store}/orders`);
  await page.setViewportSize({ width: 1440, height: 800 });
  await expect(page.getByRole("navigation", { name: "Steps" }).getByRole("link", { name: /^Publish.*done$/ })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Steps" }).getByRole("link", { name: /^Test orders.*1 order$/ })).toBeVisible();
  // Nothing is loaded from any other website. The second address shows the store in its frame.
  expect([...asked].filter((host) => host !== "localhost:3100" && !host.endsWith("preview.localhost:8101"))).toEqual([]);
  expect(problems, problems.join("\n")).toEqual([]);
});
