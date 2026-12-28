/** A shopper orders and pays the owner, who confirms it and delivers (Stories 4 and 6 of specs/005). */

import { expect, test } from "@playwright/test";
import { check, problems, watchPolicy } from "./check";
import { press, reach, write } from "./keyboard";
import { openRealStore, shopAt } from "./real";

test("a shopper orders and pays the owner, who confirms it and delivers", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  const { store, address } = await openRealStore(page);
  // Only the keyboard, on a small phone.
  const { shopper, button, buy } = await shopAt(browser, address);
  const asked: string[] = [];
  shopper.on("request", (request) => asked.push(request.url()));
  await buy();
  await check(shopper, "Order: details");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await write(shopper, shopper.getByLabel(/^Name/), "Amina Yusuf");
  await write(shopper, shopper.getByLabel(/^Phone/), "061 7654321"); // without the country
  await reach(shopper, shopper.getByRole("radio", { name: /^Hodan/ }));
  await shopper.keyboard.press("Space");
  await write(shopper, shopper.getByLabel(/^Address/), "Near the old market, green door");
  await reach(shopper, shopper.getByRole("radio", { name: /^EVC Plus/ }));
  await shopper.keyboard.press("Space");
  await press(shopper, button("See the full price"));
  await expect(shopper.getByText("Begin with + and the number of your country")).toBeVisible();
  await expect(shopper.getByLabel(/^Phone/)).toBeFocused();
  await check(shopper, "Order: a mistake");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await write(shopper, shopper.getByLabel(/^Phone/), "+252 61 7654321");
  await press(shopper, button("See the full price"));
  await expect(shopper.getByRole("heading", { level: 1, name: "Is everything right?" })).toBeVisible();
  await expect(shopper.getByText("Delivery to Hodan, 1 day")).toBeVisible();
  const total = (await shopper.locator(".sum dd").textContent())!;
  await check(shopper, "Order: the full price");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, button(`Order for ${total}`));

  // Whom to pay, how much, and what to write as the reason, are what the owner sees too.
  await expect(shopper.getByRole("heading", { level: 1, name: `Pay ${total} to finish your order` })).toBeVisible();
  const mine = shopper.url();
  await expect(shopper.locator(".big")).toContainText("061 234 5678");
  await expect(shopper.locator(".big div").last()).toHaveText("Write as the reason1");
  await check(shopper, "Order: pay");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await write(shopper, shopper.getByLabel(/^Payment number/), "AB 12345");
  await press(shopper, button("I have paid"));
  await expect(shopper.getByRole("heading", { level: 1, name: "The owner is checking your payment" })).toBeVisible();
  // The store's own pages do not learn where the shopper came from.
  await shopper.getByRole("link", { name: "Back to the store" }).click();
  await expect(shopper.getByRole("link", { name: "Cart", exact: true })).toBeVisible();
  expect(await shopper.evaluate(() => document.referrer)).not.toContain("/-/order");
  expect(asked.filter((one) => !one.startsWith(address) && !one.startsWith("data:"))).toEqual([]);

  // The owner compares it, and finds nothing at first.
  await page.goto(`${store}/overview`);
  await page.getByRole("link", { name: /^1 payment to check/ }).click();
  await expect(page.getByText("For you: 1 payment to check.")).toBeVisible();
  await check(page, "Real orders");
  await page.getByRole("link", { name: "Check it order 1" }).click();
  await expect(page.getByText("AB12345").first()).toBeVisible();
  await expect(page.locator(".facts.big")).toContainText(total);
  await check(page, "Real order: check");
  await page.getByRole("button", { name: "I cannot find it…" }).click();
  await page.getByLabel(/^Message to the shopper/).fill("Is the last digit right?");
  await page.getByRole("button", { name: "Ask the shopper" }).click();
  await expect(page.getByText("The shopper has not paid yet")).toBeVisible();
  await shopper.goto(mine);
  await expect(shopper.getByText("The owner could not find your payment.")).toBeVisible();
  await expect(shopper.getByText("Is the last digit right?")).toBeVisible();
  await write(shopper, shopper.getByLabel(/^Payment number/), "AB 12346");
  await press(shopper, button("I have paid"));
  await expect(shopper.getByText("You wrote: AB12346")).toBeVisible();

  // A window that is older than the new number changes nothing.
  await page.getByRole("button", { name: "Cancel this order…" }).click();
  await page.getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(page.getByText("This order was changed in the meantime.")).toBeVisible();
  await expect(page.getByText("It was changed.")).toBeVisible();
  await page.getByRole("button", { name: "I received the money…" }).click();
  await check(page, "Real order: received");
  await page.getByLabel(/^How much arrived/).fill("a lot");
  await page.getByRole("button", { name: "Yes, it arrived" }).click();
  await expect(page.getByText("Write a sum such as 19.50.")).toBeVisible();
  await page.getByLabel(/^How much arrived/).fill("500");
  await page.getByRole("button", { name: "Yes, it arrived" }).click();
  await expect(page.getByText("Bring it to Hodan.")).toBeVisible();
  await check(page, "Real order: money to return");
  await page.getByLabel("How did you send it?").fill("By EVC Plus, today");
  await page.getByRole("button", { name: "I sent it back" }).click();
  await expect(page.getByRole("heading", { name: /^Money to return/ })).toBeHidden();
  await page.getByRole("button", { name: "It is on the way" }).click();
  await expect(page.getByText("It is on the way to Hodan.")).toBeVisible();
  await shopper.reload();
  await expect(shopper.getByRole("heading", { level: 1, name: "On the way to Hodan" })).toBeVisible();
  await check(shopper, "Order: on the way");
  await page.getByRole("button", { name: "The shopper lost their page" }).click();
  await expect(page.getByLabel(/^Address of this order/)).toHaveValue(mine);
  await page.getByRole("button", { name: "Delivered", exact: true }).click();
  await expect(page.getByText("Nothing. It is delivered and paid.")).toBeVisible();
  await check(page, "Real order: delivered");

  // The second one is paid in cash, and collected.
  await shopper.setViewportSize({ width: 360, height: 740 });
  await buy();
  await shopper.getByLabel(/^Name/).fill("Amina Yusuf");
  await shopper.getByLabel(/^Phone/).fill("+252 61 7654321");
  await shopper.getByRole("radio", { name: /^Collect it yourself/ }).check();
  await expect(shopper.getByLabel(/^Address/)).toBeHidden();
  await shopper.getByRole("radio", { name: /^Cash on delivery/ }).check();
  await button("See the full price").click();
  await button(/^Order for/).dblclick();
  await expect(shopper.getByRole("heading", { level: 1, name: "Your order is being prepared" })).toBeVisible();
  await expect(shopper.getByText(/ready in cash/)).toBeVisible();
  await page.goto(`${store}/orders/2`);
  await page.getByRole("button", { name: "It is ready to collect" }).click();
  await expect(page.getByText("The shopper can collect it. The shopper pays")).toBeVisible();
  await page.getByRole("button", { name: "Delivered…" }).click();
  await page.getByRole("button", { name: "Yes, it arrived" }).click();
  await expect(page.getByText("Nothing. It is delivered and paid.")).toBeVisible();

  await page.goto(`${store}/overview`);
  await expect(page.getByRole("heading", { name: /^You sold .* with 2 orders\./ })).toBeVisible();
  await expect(page.getByText("Only paid orders count.")).toBeVisible();
  await check(page, "Dashboard with real orders");
  await page.goto(`${store}/customers`);
  await expect(page.getByText("+252617654321")).toBeVisible();
  await check(page, "Real customers");
  await page.getByRole("link", { name: "Amina Yusuf" }).click();
  await check(page, "One real customer");

  // Only a store with real orders can let search engines in, and only with a new version.
  await page.goto(`${store}/preview`);
  await page.getByRole("button", { name: "Allow search engines" }).click();
  await expect(page.getByRole("button", { name: "Keep search engines away" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Your store can be updated" })).toBeVisible();
  await check(page, "Search engines");
  expect(problems, problems.join("\n")).toEqual([]);
});
