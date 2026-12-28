/** Help with an order, coming back, canceling, and an order that ends by itself (Stories 7 to 10 of specs/005). */

import { expect, test } from "@playwright/test";
import { check, problems, watchPolicy } from "./check";
import { press, reach, write } from "./keyboard";
import { asOperator } from "./operator";
import { allowRealOrders, openRealStore, shopAt } from "./real";

test("a shopper gets help, comes back, cancels, and lets an order end", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  const { store, address, api } = await openRealStore(page);
  const { shopper, button, order } = await shopAt(browser, address);
  await order(/^EVC Plus/);
  const mine = shopper.url();
  // It is paid and delivered. The pages for that are in buying.spec.ts.
  for (const [index, to] of ["to_deliver", "delivered"].entries()) {
    const done = await page.request.post(`http://localhost:3100${api}/orders/1/step`, {
      data: { to, revision: index + 1 }, headers: { Origin: "http://localhost:3100" },
    });
    expect(done.status(), await done.text()).toBe(200);
  }

  // The order was damaged. The shopper says so, and the owner answers and pays it back.
  await shopper.goto(mine);
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, shopper.locator("summary", { hasText: "Something is wrong…" }));
  await reach(shopper, shopper.getByRole("radio", { name: "It is damaged" }));
  await shopper.keyboard.press("Space");
  await expect(shopper.getByLabel("Morning candle", { exact: true })).toHaveValue("1");
  await write(shopper, shopper.getByLabel(/^What happened\?/), "It is broken in two.");
  await check(shopper, "Order: help");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, button("Send to the owner"));
  await expect(shopper.getByText("The owner has to answer now.")).toBeVisible();
  await page.goto(`${store}/overview`);
  await page.getByRole("link", { name: /^1 request for help/ }).click();
  await check(page, "Requests for help");
  await page.getByRole("link", { name: "Open order 1" }).click();
  await expect(page.getByText("“It is broken in two.”")).toBeVisible();
  await expect(page.getByText("Answer the shopper’s request above.")).toBeVisible();
  await page.getByRole("button", { name: "No…" }).click();
  await page.getByRole("button", { name: "Say no" }).click();
  await expect(page.getByText("Write why. The shopper reads it.")).toBeVisible();
  await page.getByRole("button", { name: "Go back" }).click();
  await page.getByRole("button", { name: "Yes, money back…" }).click();
  await page.getByLabel(/^How much goes back/).fill("100");
  await page.getByRole("button", { name: "Say yes" }).click();
  await expect(page.getByText(/^Write a sum up to/)).toBeVisible();
  await check(page, "Real order: answer");
  await page.getByLabel(/^How much goes back/).fill("10");
  await page.getByLabel(/^What should the shopper do now/).fill("You can keep it.");
  await page.getByRole("button", { name: "Say yes" }).click();
  await expect(page.getByText("You said yes: $10 goes back.")).toBeVisible();
  await page.getByLabel("How did you send it?").fill("By EVC Plus, on Monday");
  await page.getByRole("button", { name: "I sent it back" }).click();
  await page.getByRole("button", { name: "Finish it", exact: true }).click();
  await expect(page.getByText("Finished. $10 went back.")).toBeVisible();
  await shopper.reload();
  await expect(shopper.getByText("noted that $10 was sent back to you")).toBeVisible();
  await expect(shopper.getByText("“You can keep it.”")).toBeVisible();
  // Tab reaches the first of the two, and the arrow keys the other one.
  await reach(shopper, shopper.getByRole("radio", { name: "Good", exact: true }));
  await shopper.keyboard.press("ArrowDown");
  await expect(shopper.getByRole("radio", { name: "Not good" })).toBeChecked();
  await write(shopper, shopper.getByLabel("Do you want to say more?"), "The answer was quick.");
  await press(shopper, shopper.locator("button[value=answer]"));
  await expect(shopper.getByText("Thank you for your answer.")).toBeVisible();
  await check(shopper, "Order: after help");
  await page.reload();
  await expect(page.getByText("“The answer was quick.”")).toBeVisible();
  await check(page, "Real order: after help");

  // The order is found again on this phone, and the same is in the cart with one press.
  await shopper.goto(`${address}/`);
  await shopper.getByRole("link", { name: "My orders" }).click();
  await expect(shopper.getByRole("heading", { level: 2 })).toHaveText(["Order 1"]);
  await check(shopper, "My orders");
  await button("Order again Order 1").click();
  await expect(shopper.locator(".cart-lines li")).toHaveCount(1);
  await shopper.goto(`${address}/-/orders`);
  await button("Forget my orders on this device").click();
  await expect(shopper.getByText("No order was placed on this device yet.")).toBeVisible();

  // The next one is canceled by the shopper, after a question.
  await order(/^EVC Plus/);
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, shopper.locator("summary", { hasText: "Cancel this order…" }));
  await check(shopper, "Order: cancel");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, button("Yes, cancel it"));
  await expect(shopper.getByRole("heading", { level: 1, name: "This order is canceled" })).toBeVisible();

  // The last one is reported, and then ends by itself. The worker looks once a minute.
  await order(/^EVC Plus/);
  await press(shopper, shopper.locator("summary", { hasText: "Report this order…" }));
  await shopper.getByLabel("What did you see?").fill("Nobody answers.");
  await check(shopper, "Order: report");
  await button("Send").click();
  await expect(shopper.getByText("Your report has arrived")).toBeVisible();
  allowRealOrders("time");
  const late = shopper.getByRole("heading", { level: 1, name: "This order ended, because it was not paid in time" });
  const last = shopper.url();
  await expect(async () => {
    await shopper.goto(last);
    await expect(late).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: 100_000, intervals: [5_000] });
  await check(shopper, "Order: ended");
  await page.goto(`${store}/orders/3`);
  await expect(page.getByText("Ended by itself, because nobody paid", { exact: true })).toBeVisible();
  await check(page, "Real order: ended");
  await page.getByRole("button", { name: "I sent it back" }).click();
  await expect(page.getByText("Write a sum such as 19.50.")).toBeVisible();
  await page.getByLabel(/^How much arrived/).fill("10");
  await page.getByLabel("How did you send it?").fill("By EVC Plus, today");
  await page.getByRole("button", { name: "I sent it back" }).click();
  await expect(page.getByText(/^\$10, .* By EVC Plus, today$/)).toBeVisible();

  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await asOperator(boss);
  await boss.goto("/operator/reports");
  await expect(boss.getByText(/^About order 3, .*ordered by the shopper on .*canceled by itself on/)).toBeVisible();
  await expect(boss.getByText("Amina")).toHaveCount(0);
  await check(boss, "Reports with an order");

  expect(problems, problems.join("\n")).toEqual([]);
});
