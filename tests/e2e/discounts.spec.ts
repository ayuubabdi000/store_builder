/** A lowered price and a code, from the owner's page to the paid order (specs/006-complete-product, Story 4). */

import { expect, test } from "@playwright/test";
import { check, problems } from "./check";
import { openRealStore, shopAt } from "./real";

const cents = (text: string) => Math.round(Number(text.replace(/[^\d.]/g, "")) * 100);

test("a lowered price and a code lead to the same sum everywhere", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  const { store, address } = await openRealStore(page);
  await page.goto(`${store}/products`);
  const product = page.locator(".product").filter({ hasText: "Morning candle" });
  await product.locator("details.more > summary").click();
  await product.getByRole("button", { name: "Lower the price of Morning candle" }).click();
  await product.getByLabel("Percent off (1 to 90)").fill("95");
  await product.getByRole("button", { name: "Save" }).click();
  await expect(product.getByText("Write a whole number from 1 to 90.")).toBeVisible();
  await product.getByLabel("Percent off (1 to 90)").fill("25");
  await check(page, "Products: lower a price");
  await product.getByRole("button", { name: "Save" }).click();
  await expect(product.getByRole("button", { name: "Change the discount of Morning candle" })).toBeVisible();

  await page.goto(`${store}/discounts`);
  await expect(page.getByText("1 product is lowered now or soon.")).toBeVisible();
  await page.getByRole("button", { name: "New code" }).click();
  await page.getByLabel("Code", { exact: true }).fill("eid10");
  await page.getByLabel("Percent off (1 to 90)").fill("10");
  await page.getByLabel("Only once for each phone number").check();
  await check(page, "Discounts: a new code");
  await page.getByRole("button", { name: "Add this code" }).click();
  await expect(page.getByText("10% off, once for each phone number")).toBeVisible();
  await check(page, "Discounts");

  // The shopper sees both prices, and types the code in the cart.
  const { shopper, button } = await shopAt(browser, address);
  await shopper.goto(`${address}/products`);
  const card = shopper.locator("a.card").filter({ hasText: "Morning candle" });
  const now = cents((await card.locator(".lowered").textContent())!);
  const usual = cents((await card.locator(".usual").textContent())!.replace("Before:", ""));
  expect(now).toBe(usual - Math.round(usual * 0.25));
  await check(shopper, "Store: lowered prices");
  await card.click();
  await expect(shopper.locator(".choices .usual")).toBeVisible();
  await button("Add to cart").click();
  await expect(shopper.getByText("Added to your cart.")).toBeVisible();
  await shopper.goto(`${address}/cart`);
  await shopper.getByLabel("Discount code").fill("EID11");
  await button("Use it").click();
  await expect(shopper.getByText("This store has no such code.")).toBeVisible();
  await check(shopper, "Store: a wrong code");
  await shopper.getByLabel("Discount code").fill("eid10");
  await shopper.getByLabel("Discount code").press("Enter");
  await expect(shopper.getByText("Discount with EID10")).toBeVisible();
  await check(shopper, "Store: a code in the cart");
  const less = Math.round(now * 0.1);
  expect(cents((await shopper.locator(".cart-total [role=status] strong").textContent())!)).toBe(now - less);

  await shopper.getByRole("link", { name: "Go to checkout" }).click();
  await expect(shopper.getByLabel(/^Discount code/)).toHaveValue("EID10");
  await shopper.getByLabel(/^Name/).fill("Amina Yusuf");
  await shopper.getByLabel(/^Phone/).fill("+252 61 7654321");
  await shopper.getByRole("radio", { name: /^Hodan/ }).check();
  await shopper.getByLabel(/^Address/).fill("Near the old market");
  await shopper.getByRole("radio", { name: /^EVC Plus/ }).check();
  await check(shopper, "Order: with a code");
  await button("See the full price").click();
  await expect(shopper.getByText("Discount with EID10")).toBeVisible();
  const total = (await shopper.locator(".sum dd").textContent())!;
  expect(cents(total)).toBe(now - less + 150);
  await check(shopper, "Order: the full price with a code");
  await button(`Order for ${total}`).click();
  await expect(shopper.getByRole("heading", { level: 1, name: `Pay ${total} to finish your order` })).toBeVisible();
  await expect(shopper.getByText("Discount with EID10")).toBeVisible();

  // The owner sees the same, and that the code was used.
  await page.goto(`${store}/orders/1`);
  await expect(page.locator(".bill")).toContainText("Discount with EID10");
  await expect(page.locator(".bill tfoot")).toContainText(total);
  await check(page, "Real order: with a code");
  await page.goto(`${store}/discounts`);
  await expect(page.getByText("Used once.")).toBeVisible();

  // The same number again: the full price, before anything is ordered.
  const again = await shopAt(browser, address);
  await again.buy();
  await again.shopper.getByLabel(/^Name/).fill("Amina Yusuf");
  await again.shopper.getByLabel(/^Phone/).fill("+252617654321");
  await again.shopper.getByRole("radio", { name: /^Collect it yourself/ }).check();
  await again.shopper.getByRole("radio", { name: /^EVC Plus/ }).check();
  await again.shopper.getByLabel(/^Discount code/).fill("EID10");
  await again.button("See the full price").click();
  await expect(again.shopper.getByText("This code was used with your number already.")).toBeVisible();
  expect(cents((await again.shopper.locator(".sum dd").textContent())!)).toBe(now);
  await check(again.shopper, "Order: a code used before");
  expect(problems, problems.join("\n")).toEqual([]);
});
