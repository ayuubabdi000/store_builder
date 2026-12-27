import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { codeNow, OPERATOR } from "./operator";

const problems: string[] = [];

async function look(page: Page, name: string) {
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    if (await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth))
      problems.push(`${name} at ${width}: too wide`);
    for (const colorScheme of ["dark", "light"] as const) {
      await page.emulateMedia({ colorScheme });
      const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
      for (const one of found.violations) problems.push(`${name} at ${width}, ${colorScheme}: ${one.id} ${one.nodes.map((n) => n.target).join(" | ")}`);
    }
    if (width !== 768) await page.screenshot({ path: `test-results/operator-${name}-${width}.png`, fullPage: true });
  }
}

async function register(page: Page, email: string) {
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByLabel("Store name")).toBeVisible();
}

test("the operator helps, limits, and blocks, and nobody else finds the overview", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  const email = `amina-${crypto.randomUUID().slice(0, 8)}@example.com`;
  const amina = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  amina.setDefaultTimeout(15_000);
  await register(amina, email);
  await amina.getByLabel("Store name").fill("Amina's secret shop");
  await amina.getByRole("button", { name: "Create store" }).click();
  await amina.getByLabel("What is your business?").fill("A very private idea.");
  await expect(amina.getByText("All changes saved")).toBeVisible();

  // For everybody else it does not exist.
  const nothing = await amina.goto("/there-is-nothing");
  expect(nothing!.status()).toBe(404);
  const plain = await amina.getByRole("main").innerText();
  for (const path of ["/operator", "/operator/accounts", "/operator/record"]) {
    expect((await amina.goto(path))!.status()).toBe(404);
    expect(await amina.getByRole("main").innerText()).toBe(plain);
  }

  // Another test may have made this account already.
  await page.goto("/register");
  await page.getByLabel("Email").fill(OPERATOR.email);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  const refused = page.getByText("You need an invitation to make an account.").first();
  await expect(page.getByLabel("Store name").or(refused)).toBeVisible();
  if (await refused.isVisible()) {
    await page.goto("/sign-in");
    await page.getByLabel("Email").fill(OPERATOR.email);
    await page.getByLabel("Password").fill("a long test password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByLabel("Store name")).toBeVisible();
  }
  await page.goto("/operator");
  await page.getByLabel("Code from your authenticator app").fill("000000");
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("That code is not right.")).toBeVisible();
  await look(page, "code");
  await page.getByLabel("Code from your authenticator app").fill(codeNow());
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await look(page, "overview");
  await page.getByLabel("Email address").fill("friend@example.com");
  await page.getByRole("button", { name: "Make an invitation" }).click();
  await expect(page.getByText(/\/link#/)).toBeVisible();

  await page.getByRole("link", { name: "Accounts" }).click();
  await page.getByLabel("Part of the email address").fill(email.slice(0, 12));
  await page.getByRole("button", { name: "Find" }).click();
  await expect(page.getByText("1 account found")).toBeVisible();
  expect(page.url()).not.toContain("amina");
  await look(page, "accounts");
  await page.getByRole("status").getByRole("link", { name: email }).click();
  await expect(page.getByRole("heading", { level: 1, name: email })).toBeVisible();
  await expect(page.getByRole("main")).not.toContainText("secret shop");
  await look(page, "account");
  const account = page.url();

  // Limits, which their owner sees.
  await page.getByLabel("Pictures a month").fill("7");
  await page.getByRole("button", { name: "Save limits" }).click();
  await expect(async () => {
    await amina.goto("/account");
    await expect(amina.getByText("0 of 7")).toBeVisible({ timeout: 1_000 });
  }).toPass();

  // Private content only with a reason, which its owner can read.
  await page.getByRole("link", { name: "Help with this store, or block it" }).click();
  await expect(page.getByRole("main")).not.toContainText("very private");
  await look(page, "store");
  await page.getByLabel("Why do you need to see it?").fill("Amina asked for help with her brief.");
  await page.getByRole("button", { name: "Open for one hour" }).click();
  await expect(page.getByText("A very private idea.")).toBeVisible();
  await look(page, "private");
  await amina.goto("/account");
  await expect(amina.getByText("Amina asked for help with her brief.")).toBeVisible();

  // Blocking, and lifting it again.
  await page.goto(account);
  page.on("dialog", (dialog) => dialog.accept());
  await page.getByLabel("Reason (the owner sees it)").fill("Only a test.");
  await page.getByRole("button", { name: "Block this account" }).click();
  await expect(page.getByRole("heading", { name: "This account is blocked" })).toBeVisible();
  await amina.goto("/workspaces");
  await expect(amina.getByRole("heading", { name: "Your account is blocked" })).toBeVisible();
  await expect(amina.getByText("The reason: Only a test.")).toBeVisible();
  await amina.getByLabel("Store name").fill("Another");
  await amina.getByRole("button", { name: "Create store" }).click();
  await expect(amina.getByText("Your account is blocked. The reason")).toBeVisible();
  await page.getByRole("button", { name: "Lift the block" }).click();
  await expect(page.getByRole("heading", { name: "Block this account" })).toBeVisible();
  await amina.reload();
  await expect(amina.getByRole("heading", { name: "Your account is blocked" })).toHaveCount(0);

  await page.getByRole("link", { name: "Reports" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Reports" })).toBeVisible();
  // Other tests may have sent some before.
  const waiting = page.getByRole("button", { name: "Decide" });
  for (let left = await waiting.count(); left > 0; left--) {
    if (left === 1) await look(page, "reports");
    await page.getByLabel("Why? (the owner sees it if you block)").first().fill("Only a test.");
    await waiting.first().click();
    await expect(waiting).toHaveCount(left - 1);
  }
  await expect(page.getByText("There are no new reports.")).toBeVisible();
  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByLabel("AI work a month")).toHaveValue("30");
  await look(page, "settings");
  await page.getByRole("link", { name: "Record" }).click();
  await expect(page.getByText("private opened")).toBeVisible();
  await expect(page.getByText("unblocked")).toBeVisible();
  await look(page, "record");
  expect(problems, problems.join("\n")).toEqual([]);
});
