/** Everything that people see, checked for accessibility, with a keyboard, and at three widths. */

import { expect, test, type Locator, type Page } from "@playwright/test";
import { check, problems, watchPolicy } from "./check";
import { press, reach, write } from "./keyboard";
import { branded, planned } from "./steps";
import { newestLink } from "./letters";

const BUILDING = 200_000;

test("the whole journey works with only a keyboard, and every page is accessible", async ({ page, browser }) => {
  test.setTimeout(1_500_000); // a laptop on battery needs three times as long as GitHub
  page.setDefaultTimeout(15_000);
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  const asked = new Set<string>();
  page.on("request", (one) => /^https?:/.test(one.url()) && asked.add(new URL(one.url()).host));
  const link = (name: string | RegExp) => page.getByRole("main").getByRole("link", { name });
  watchPolicy(page);

  await page.goto("/");
  await check(page, "Start");
  await page.goto("/nothing-here");
  await expect(page.getByRole("link", { name: "Go to the front page" })).toBeVisible();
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
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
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
  await check(page, "Link that is over");
  await page.goto("/forgot");
  await check(page, "Forgot");
  await write(page, page.getByLabel("Email"), email);
  await press(page, button("Send me a link"));
  await expect(page.getByRole("heading", { name: "Look into your mailbox" })).toBeFocused();
  await check(page, "Forgot: sent");
  await page.goto(await newestLink(email, 2));
  await expect(page.getByLabel("New password")).toBeVisible();
  await check(page, "New password");
  await page.goto("/workspaces");
  await check(page, "A new idea");
  await press(page, button("I only have an idea"));
  await check(page, "A new idea, chosen");
  await press(page, button("Create store"));

  await expect(page.getByLabel("What is your business?")).toBeVisible();
  await press(page, button("Create my business plan"));
  await expect(page.locator(".problem")).toHaveCount(1);
  await check(page, "Brief with problems");
  await write(page, page.getByLabel("What is your business?"), "Hand-poured candles made from beeswax.");
  await press(page, page.getByText("More details, if you like"));
  await write(page, page.getByLabel("What kind of products?"), "Candles");
  await write(page, page.getByLabel("Who are your customers?"), "People who like natural homes");
  await check(page, "Brief with details");
  await press(page, button("Create my business plan"));
  await planned(page);
  await check(page, "Plan");
  await press(page, button("Change the details"));
  await check(page, "Plan: details");
  await press(page, button("Close the details"));
  await press(page, button("Confirm this plan"));
  await branded(page);
  await check(page, "Brand");
  await press(page, button("Change the details"));
  await check(page, "Brand: details");
  await press(page, button("Close the details"));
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
  await press(page, page.getByRole("link", { name: "go to your store" }));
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
  await press(page, button("Change contact…"));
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

  // The pages of a store that Upstoro answers itself.
  await shopper.goto(`${address}/-/contact`);
  await check(shopper, "Store: who is behind it");
  await shopper.goto(`${address}/-/contact?lang=so`);
  await check(shopper, "Store: who is behind it, in Somali");
  await shopper.goto(`${address}/-/report?lang=so`);
  await check(shopper, "Store: report in Somali");
  await shopper.goto(`${address}/-/report`);
  await write(shopper, shopper.getByLabel("What did you see?"), "Only a test.");
  await press(shopper, shopper.getByRole("button", { name: "Send" }));
  await expect(shopper.getByRole("heading", { name: "Thank you" })).toBeVisible();

  await page.goto(`${store}/orders`);
  await check(page, "Orders");
  await press(page, page.getByRole("link", { name: "Dashboard" }));
  await expect(page.locator(".sums-big")).toContainText("1 order");
  await check(page, "Dashboard");
  await press(page, page.getByRole("button", { name: "Last 30 days" }));
  await expect(page.getByText("in the 30 days before")).toBeVisible();
  await check(page, "Dashboard: 30 days");
  await press(page, page.getByRole("navigation", { name: "Admin" }).getByRole("link", { name: "Stock" }));
  await press(page, page.getByRole("button", { name: "Start counting Morning candle" }));
  await expect(page.getByLabel("Pieces of Morning candle")).toBeFocused();
  await page.keyboard.type("0");
  await expect(page.getByText("Saved: Morning candle, 0 pieces.")).toBeVisible();
  await check(page, "Stock");
  await press(page, page.getByRole("link", { name: "Dashboard" }));
  await expect(page.getByRole("link", { name: /^1 product is sold out/ })).toBeVisible();
  await press(page, page.getByRole("link", { name: /^1 new order/ }));
  await expect(page.getByRole("heading", { level: 1, name: "Orders" })).toBeVisible();
  await press(page, page.getByRole("button", { name: "Cancel… order 1" }));
  await check(page, "Orders: before canceling");
  await press(page, page.getByRole("button", { name: "No, keep it" }));
  await press(page, page.getByRole("link", { name: "Order 1", exact: true }));
  await expect(page.getByRole("heading", { level: 1, name: "Order 1" })).toBeVisible();
  await check(page, "One order");
  await press(page, page.getByRole("link", { name: "See this customer" }));
  await press(page, page.getByRole("button", { name: "Forget this shopper…" }));
  await check(page, "One customer");
  await press(page, page.getByRole("button", { name: "No, keep them" }));
  await press(page, page.getByRole("link", { name: "All customers" }));
  await expect(page.getByRole("heading", { level: 1, name: "Customers" })).toBeVisible();
  await check(page, "Customers");

  // Closing, deleting, and the account.
  await page.goto(`${store}/deploy`);
  await press(page, page.getByRole("button", { name: "Delete this store…" }));
  await check(page, "Publish");
  await press(page, page.getByRole("button", { name: "Take offline…" }));
  await press(page, page.getByRole("button", { name: "Yes, take it offline" }));
  await expect(page.getByRole("heading", { name: "Your store is offline" })).toBeFocused();
  await expect(async () => {
    await shopper.goto(address);
    await expect(shopper.getByText("This store is closed").first()).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: 60_000 });
  await check(shopper, "Store: closed");
  await check(page, "Publish");
  await press(page, page.getByRole("button", { name: "Put it back online" }));
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeFocused();
  await page.goto("/account");
  await press(page, page.getByRole("button", { name: "Delete my account…" }));
  await check(page, "Your account");
  await page.goto(`${store}/deploy`);
  await page.setViewportSize({ width: 1440, height: 800 });
  await expect(page.getByRole("navigation", { name: "Steps" }).getByRole("link", { name: /^Publish.*done$/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /^Run your store.*1 to do$/ })).toBeVisible();
  // Nothing is loaded from any other website. The second address shows the store in its frame.
  expect([...asked].filter((host) => host !== "localhost:3100" && !host.endsWith("preview.localhost:8101"))).toEqual([]);
  expect(problems, problems.join("\n")).toEqual([]);
});

test("the account and legal pages are accessible in Somali too", async ({ page }) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(15_000);
  const [email, password] = [`e2e-${crypto.randomUUID()}@example.com`, "a long test password"];
  await page.context().addCookies([{ name: "language", value: "so", url: "http://localhost:3100" }]);
  const visit = async (path: string, title: string) => {
    await page.goto(path);
    await expect(page.locator("[lang=so]").first()).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await check(page, `${title} in Somali`);
  };
  for (const [path, title] of [["/privacy", "Privacy"], ["/terms", "Terms"], ["/contact", "Contact"], ["/sign-in", "Sign in"], ["/forgot", "Forgot"], ["/link#nothing", "Link that is over"]] as const)
    await visit(path, title);
  const made = await page.request.post("/api/v1/auth/register", {
    data: { email, password, language: "so" },
    headers: { Origin: "http://localhost:3100" },
  });
  expect(made.ok()).toBe(true);
  await visit("/account", "Your account");
  await visit(await newestLink(email), "Link");
  const asked = await page.request.post("/api/v1/auth/forgot", { data: { email }, headers: { Origin: "http://localhost:3100" } });
  expect(asked.ok()).toBe(true);
  await visit(await newestLink(email, 2), "New password");
  expect(problems, problems.join("\n")).toEqual([]);
});

test("the way of somebody who sells already is accessible, and works with only a keyboard", async ({ page }) => {
  test.setTimeout(600_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await page.goto("/");
  await press(page, button("Begin with my shop"));
  await write(page, page.getByLabel("Email"), `e2e-${crypto.randomUUID()}@example.com`);
  await write(page, page.getByLabel("Password"), "a long test password");
  await press(page, button("Create account"));
  await page.waitForURL(/own\/business/);
  await press(page, button("Next: your products"));
  await expect(page.locator(".problem").first()).toBeVisible();
  await check(page, "Your business with problems");
  await write(page, page.getByLabel("Name of your business"), "Hodan Fashion");
  await write(page, page.getByLabel("What do you sell?"), "Dresses and bags");
  await write(page, page.getByLabel("WhatsApp or phone"), "+252 61 2345678");
  await check(page, "Your business");
  await press(page, button("Next: your products"));

  await page.waitForURL(/own\/products/);
  await check(page, "Your products without any");
  await reach(page, page.getByRole("checkbox"));
  await page.keyboard.press("Space");
  const files = [];
  for (const color of ["#a33", "#23523f"]) {
    const data = await page.evaluate((fill) => {
      const canvas = document.createElement("canvas");
      [canvas.width, canvas.height] = [400, 600];
      const pen = canvas.getContext("2d")!;
      pen.fillStyle = fill;
      pen.fillRect(100, 60, 200, 480);
      return canvas.toDataURL("image/jpeg").split(",")[1]!;
    }, color);
    files.push({ name: `${color.slice(1)}.jpg`, mimeType: "image/jpeg", buffer: Buffer.from(data, "base64") });
  }
  await page.getByLabel("Choose photos").setInputFiles(files); // no keyboard can choose a file in a test
  await expect(page.getByRole("heading", { name: "2 products" })).toBeVisible({ timeout: 20_000 });
  await check(page, "Your products with photos");
  await press(page, button(/^Yes, look at/));
  await expect(page.getByText("Suggested by the AI. Please check it.")).toHaveCount(2, { timeout: 30_000 });
  await write(page, page.getByLabel("One price for all (USD)"), "20");
  await press(page, button("Use it where none is"));
  await expect(page.getByText("Everything is there.")).toBeVisible();
  await check(page, "Your products with suggestions");
  await press(page, button("Next: how you sell"));

  await page.waitForURL(/own\/selling/);
  await check(page, "How you sell");
  await press(page, page.getByRole("link", { name: "Later: look and publish" }));
  await page.waitForURL(/own\/look/);
  await press(page, button(/Calm/));
  await expect(button(/Calm/)).toHaveAttribute("aria-pressed", "true");
  await check(page, "Look and publish");
  expect(problems, problems.join("\n")).toEqual([]);
});
