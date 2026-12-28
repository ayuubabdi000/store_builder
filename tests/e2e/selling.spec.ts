/** An owner says how to pay and where they deliver, asks for real orders, and gets an answer (Story 5). */

import { execFileSync } from "node:child_process";
import { expect, test, type Page } from "@playwright/test";
import { check, problems, watchPolicy } from "./check";
import { codeNow, OPERATOR } from "./operator";
import { press, reach, write } from "./keyboard";
import { settings } from "./playwright.config";
import { approveAll, submitBrief } from "./steps";

const PASSWORD = "a long test password";

/** Another test may have made the operator's account already. */
async function asOperator(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(OPERATOR.email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  const refused = page.getByText("You need an invitation to make an account.").first();
  await expect(page.getByLabel("Store name").or(refused)).toBeVisible();
  if (await refused.isVisible()) {
    await page.goto("/sign-in");
    await page.getByLabel("Email").fill(OPERATOR.email);
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByLabel("Store name")).toBeVisible();
  }
  await page.goto("/operator/requests");
  const code = page.getByLabel("Code from your authenticator app");
  // A code works once, and another test may have used this one.
  await expect(async () => {
    if (await code.isVisible()) {
      await code.fill(codeNow());
      await page.getByRole("button", { name: "Continue" }).click();
    }
    await expect(page.getByRole("heading", { level: 1, name: "Requests" })).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 70_000, intervals: [5_000] });
}

test("an owner prepares a store for real orders, and the operator answers", async ({ page, browser }) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  await submitBrief(page);
  const store = page.url().replace(/\/[a-z]+$/, "");
  await page.goto(`${store}/selling`);
  await expect(page.getByRole("heading", { level: 1, name: "Payment and delivery" })).toBeVisible();
  const missing = page.locator("section[aria-labelledby=real] li");
  await expect(missing).toHaveCount(4); // the address is confirmed already
  await expect(page.getByRole("button", { name: "Ask for real orders" })).toBeDisabled();
  await check(page, "Selling: nothing yet");

  // How shoppers pay. What is missing is named, and the password is needed.
  await page.getByRole("button", { name: "Add a way to pay…" }).click();
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByLabel("Name of the service")).toBeFocused();
  await expect(page.getByText("Write the number that receives the money.")).toBeVisible();
  await page.getByLabel("Name of the service").fill("EVC Plus");
  await page.getByLabel("Number that receives the money").fill("061 234 5678");
  await page.getByLabel("Name of the receiver").fill("Asha Ali");
  await page.getByRole("button", { name: "Add cash on delivery" }).click();
  await page.getByLabel(/^The most that you want to carry/).fill("50");
  await page.getByLabel("Your password").fill("not my password");
  await check(page, "Selling: ways to pay");
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByText("That is not your password.")).toBeVisible();
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Save how shoppers pay" }).click();
  await expect(page.getByText("061 234 5678, Asha Ali")).toBeVisible();
  await expect(page.getByText("Up to $50")).toBeVisible();
  await expect(missing).toHaveCount(3);

  // Where it goes, and what happens with returns.
  await page.getByRole("button", { name: "Change delivery and returns…" }).click();
  const area = (number: number) => page.getByRole("group", { name: `Area ${number}`, exact: true });
  await area(1).getByLabel("Name").fill("Hodan");
  await area(1).getByLabel(/^Price/).fill("one");
  await page.getByRole("button", { name: "Add an area" }).click();
  await area(2).getByLabel("Name").fill("hodan");
  await area(2).getByLabel(/^Price/).fill("0");
  await page.getByRole("button", { name: "Save delivery and returns" }).click();
  await expect(area(1).getByLabel(/^Price/)).toBeFocused();
  await expect(page.getByText("This area is there already.")).toBeVisible();
  await area(1).getByLabel(/^Price/).fill("1,50");
  await area(1).getByLabel("How long it takes").fill("1 day");
  await area(2).getByLabel("Name").fill("Karaan");
  await expect(page.locator(".selling .problem")).toHaveCount(0); // what is corrected is not red any more
  await page.getByRole("button", { name: "Add an area" }).click(); // left empty, so nothing is asked
  await page.getByLabel("Shoppers can collect it themselves").check();
  await page.getByLabel("Where?").fill("Bakara market");
  await page.getByLabel("How does a shopper give something back?").fill("Bring it back unused, with its box.");
  await check(page, "Selling: delivery");
  await page.getByRole("button", { name: "Save delivery and returns" }).click();
  await expect(page.getByText("$1.50, 1 day")).toBeVisible();
  await expect(page.getByText("Returns within 14 days")).toBeVisible();
  await expect(missing).toHaveText(["Add a phone number to your contact"]);

  await missing.getByRole("link").click();
  await page.getByLabel("Your name, or the name of your business").fill("Asha Ali");
  await page.getByLabel("Phone (only if you want)").fill("+252 61 2345678");
  await page.getByRole("button", { name: "Save contact" }).click();
  await expect(page.getByRole("button", { name: "Change contact…" })).toBeVisible();
  await page.goto(`${store}/selling`);
  await page.getByRole("button", { name: "Ask for real orders" }).click();
  await expect(page.getByText("You asked on")).toBeVisible();
  await check(page, "Selling: asked");

  // The operator reads everything, and says no with a reason.
  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  boss.setDefaultTimeout(15_000);
  await asOperator(boss);
  await check(boss, "Requests");
  await boss.getByRole("link", { name: /^Look at it and decide/ }).last().click();
  await expect(boss.getByText("061 234 5678, Asha Ali")).toBeVisible();
  await check(boss, "Request of one store");
  boss.once("dialog", (question) => void question.accept());
  await boss.getByRole("button", { name: "Allow real orders" }).click();
  await expect(boss.getByText("There are no terms in force yet.")).toBeVisible();
  await boss.getByLabel("Reason (the owner reads it)").fill("Please add a picture of your shop first.");
  await boss.getByRole("button", { name: "Refuse" }).click();
  await expect(boss.getByText("You refused it.")).toBeVisible();

  await page.reload();
  await expect(page.getByText("Please add a picture of your shop first.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Ask for real orders" })).toBeEnabled();
  expect(problems, problems.join("\n")).toEqual([]);
});

/** The operator's yes. The real way needs approved terms, and the test above checks that. */
const allowRealOrders = (what = "store") =>
  execFileSync("uv", ["run", "--directory", "../../apps/api", "python", "-m", "tests.allow_real_orders", what], {
    env: { ...process.env, ...settings },
  });

test("a shopper orders and pays the owner, who confirms it and delivers", async ({ page, browser }) => {
  test.setTimeout(900_000);
  page.setDefaultTimeout(15_000);
  watchPolicy(page);
  await approveAll(page, "Bee & Co", "#1f5c4a", "Morning candle");
  const store = page.url().replace(/\/preview$/, "");
  const api = `/api/v1${new URL(store).pathname}`;
  const save = async (path: string, data: unknown) => {
    const saved = await page.request.put(`http://localhost:3100${api}${path}`, { data, headers: { Origin: "http://localhost:3100" } });
    expect(saved.status(), await saved.text()).toBe(200);
  };
  // The pages for this are in the test above.
  await save("/contact", { name: "Asha Ali", email: "asha@example.com", phone: "+252 61 2345678", whatsapp: true });
  await save("/selling", {
    areas: [{ name: "Hodan", price_minor: 150, time: "1 day" }, { name: "Karaan", price_minor: 0, time: "" }],
    collect: { on: true, place: "Bakara market", time: "9 to 17" },
    returns: "Bring it back unused, with its box.",
    return_days: 14,
    pay_hours: 48,
    revision: 0,
  });
  await save("/selling/methods", {
    methods: [
      { kind: "mobile", service: "EVC Plus", number: "061 234 5678", name: "Asha Ali", on: true },
      { kind: "cash", highest_minor: 100_000, on: true },
    ],
    password: PASSWORD,
    revision: 1,
  });
  allowRealOrders();
  await page.reload();
  await page.getByRole("button", { name: "Create my store" }).click();
  await expect(page.frameLocator('iframe[title="Your store"]').getByRole("link", { name: "Cart", exact: true })).toBeVisible({ timeout: 200_000 });
  await page.goto(`${store}/deploy`);
  await page.getByRole("button", { name: "Publish this version" }).click();
  await page.getByRole("button", { name: "Yes, make it public" }).click();
  await expect(page.getByRole("heading", { name: "Your store is online" })).toBeVisible({ timeout: 200_000 });
  const address = (await page.getByRole("link", { name: "Open my store" }).getAttribute("href"))!;

  // A small phone, and only its keyboard.
  const shopper = await (await browser.newContext({ viewport: { width: 360, height: 740 } })).newPage();
  shopper.setDefaultTimeout(15_000);
  watchPolicy(shopper);
  const asked: string[] = [];
  shopper.on("request", (request) => asked.push(request.url()));
  const button = (name: string | RegExp) => shopper.getByRole("button", { name });
  const buy = async () => {
    await shopper.goto(`${address}/products`);
    await shopper.getByRole("link", { name: "Morning candle" }).click();
    await expect(shopper.getByRole("heading", { level: 1, name: "Morning candle" })).toBeVisible();
    await press(shopper, button("Add to cart"));
    await expect(shopper.getByText("Added to your cart.")).toBeVisible();
    await shopper.goto(`${address}/cart`);
    await press(shopper, shopper.getByRole("link", { name: "Go to checkout" }));
    await expect(shopper.getByRole("heading", { level: 1, name: "Where should it go?" })).toBeVisible();
  };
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

  // The first one was damaged. The shopper says so, and the owner answers and pays it back.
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

  // Both orders are found again on this phone, and the same is in the cart with one press.
  await shopper.goto(`${address}/`);
  await shopper.getByRole("link", { name: "My orders" }).click();
  await expect(shopper.getByRole("heading", { level: 2 })).toHaveText(["Order 2", "Order 1"]);
  await check(shopper, "My orders");
  await button("Order again Order 1").click();
  await expect(shopper.locator(".cart-lines li")).toHaveCount(1);
  await shopper.goto(`${address}/-/orders`);
  await button("Forget my orders on this device").click();
  await expect(shopper.getByText("No order was placed on this device yet.")).toBeVisible();

  // The third one is canceled by the shopper, after a question.
  const details = async () => {
    await buy();
    await shopper.getByLabel(/^Name/).fill("Amina Yusuf");
    await shopper.getByLabel(/^Phone/).fill("+252 61 7654321");
    await shopper.getByRole("radio", { name: /^Collect it yourself/ }).check();
    await shopper.getByRole("radio", { name: /^EVC Plus/ }).check();
    await button("See the full price").click();
    await button(/^Order for/).click();
    await expect(shopper.getByLabel("Address of this page, for copying")).toHaveValue(shopper.url());
  };
  await details();
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, shopper.locator("summary", { hasText: "Cancel this order…" }));
  await check(shopper, "Order: cancel");
  await shopper.setViewportSize({ width: 360, height: 740 });
  await press(shopper, button("Yes, cancel it"));
  await expect(shopper.getByRole("heading", { level: 1, name: "This order is canceled" })).toBeVisible();

  // The fourth one is reported, and then ends by itself. The worker looks once a minute.
  await details();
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
  await page.goto(`${store}/orders/4`);
  await expect(page.getByText("Ended by itself, because nobody paid", { exact: true })).toBeVisible();
  await check(page, "Real order: ended");
  await page.getByRole("button", { name: "I sent it back" }).click();
  await expect(page.getByText("Write a sum such as 19.50.")).toBeVisible();
  await page.getByLabel(/^How much arrived/).fill("10");
  await page.getByLabel("How did you send it?").fill("By EVC Plus, today");
  await page.getByRole("button", { name: "I sent it back" }).click();
  await expect(page.getByText(/^\$10, .* By EVC Plus, today$/)).toBeVisible();

  await page.goto(`${store}/overview`);
  await expect(page.getByRole("heading", { name: /^You sold .* with 2 orders\./ })).toBeVisible();
  await expect(page.getByText("Only paid orders count.")).toBeVisible();
  await check(page, "Dashboard with real orders");
  await page.goto(`${store}/customers`);
  await expect(page.getByText("+252617654321")).toBeVisible();
  await check(page, "Real customers");
  await page.getByRole("link", { name: "Amina Yusuf" }).click();
  await check(page, "One real customer");

  const boss = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  await asOperator(boss);
  await boss.goto("/operator/reports");
  await expect(boss.getByText(/^About order 4, .*ordered by the shopper on .*canceled by itself on/)).toBeVisible();
  await expect(boss.getByText("Amina")).toHaveCount(0);
  await check(boss, "Reports with an order");
  expect(problems, problems.join("\n")).toEqual([]);
});
