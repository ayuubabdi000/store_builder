import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { letters, newestLink } from "./letters";
import { codeNow, OPERATOR } from "./operator";

const PASSWORD = "a long test password";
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
    if (width !== 768) await page.screenshot({ path: `test-results/sign-up-${name}-${width}.png`, fullPage: true });
  }
}

/** The operator's account may exist already, and each code works only once. */
async function operatorIn(page: Page) {
  const made = await page.request.post("/api/v1/auth/register", {
    data: { email: OPERATOR.email, password: PASSWORD },
    headers: { Origin: "http://localhost:3100" },
  });
  if (!made.ok()) {
    const again = await page.request.post("/api/v1/auth/sign-in", {
      data: { email: OPERATOR.email, password: PASSWORD },
      headers: { Origin: "http://localhost:3100" },
    });
    expect(again.ok()).toBe(true);
  }
  const prove = () =>
    page.request.post("/api/v1/operator/proof", { data: { code: codeNow() }, headers: { Origin: "http://localhost:3100" } });
  if (!(await prove()).ok()) {
    await page.waitForTimeout(30_500 - (Date.now() % 30_000));
    expect((await prove()).ok()).toBe(true);
  }
}

test("everybody can sign up with the keyboard only, once the operator has opened it", async ({ page, browser }) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(15_000);
  await operatorIn(page);
  page.on("dialog", (dialog) => dialog.accept());
  await page.goto("/operator/settings");
  await expect(page.getByText("Closed. New people need an invitation from you.")).toBeVisible();
  await page.getByRole("button", { name: "Open sign-up" }).click();
  await expect(page.getByText("Open. Everybody can make an account")).toBeVisible();
  await look(page, "settings");

  try {
    const email = `hodan-${crypto.randomUUID().slice(0, 8)}@example.com`;
    const phone = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
    phone.setDefaultTimeout(15_000);
    await phone.goto("/register");
    const honest = await phone.getByText("Shoppers cannot pay yet.").boundingBox();
    const first = await phone.getByLabel("Email").boundingBox();
    expect(honest!.y).toBeLessThan(first!.y);
    await look(phone, "open");
    // Only with the keyboard: there is no puzzle to solve.
    for (let i = 0; i < 20 && !(await phone.getByLabel("Email").evaluate((e) => e === document.activeElement)); i++)
      await phone.keyboard.press("Tab");
    await phone.keyboard.type(email);
    await phone.keyboard.press("Tab");
    await phone.keyboard.type(PASSWORD);
    await phone.keyboard.press("Enter");
    await expect(phone.getByRole("heading", { name: "Look into your mailbox" })).toBeFocused();
    await expect(phone.getByText(email)).toBeVisible();
    await look(phone, "sent");

    await phone.goto("/sign-in");
    await expect(phone.getByText("Is your account new?")).toBeVisible();
    await phone.getByLabel("Email").fill(email);
    await phone.getByLabel("Password").fill(PASSWORD);
    await phone.getByRole("button", { name: "Sign in" }).click();
    await expect(phone.getByText("That email and password do not match.")).toBeVisible();

    await phone.goto(await newestLink(email));
    await expect(phone.getByRole("heading", { name: "Finish your sign-up" })).toBeVisible();
    await look(phone, "finish");
    await phone.getByLabel("Your password").fill("not the right password");
    await phone.keyboard.press("Enter");
    await expect(phone.getByText("That is not the password that was chosen.")).toBeVisible();
    await phone.getByLabel("Your password").fill(PASSWORD);
    await phone.keyboard.press("Enter");
    await expect(phone.getByLabel("Store name")).toBeVisible();

    // Somebody who has an account sees the same page, and gets another message.
    const other = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
    other.setDefaultTimeout(15_000);
    await other.goto("/register");
    await other.getByRole("button", { name: "Soomaali" }).click();
    await expect(other.getByRole("main")).toHaveAttribute("lang", "so");
    await look(other, "somali");
    await other.getByLabel("Iimayl").fill(email);
    await other.getByLabel("Furaha sirta ah").fill("another long password");
    await other.getByRole("button", { name: "Samee akoon" }).click();
    await expect(other.getByRole("heading", { name: "Eeg sanduuqa iimaylkaaga" })).toBeVisible();
    await look(other, "somali-sent");
    await expect.poll(() => letters(email).at(-1)?.subject, { timeout: 15_000 }).toBe("You already have an account");
  } finally {
    await page.goto("/operator/settings");
    await page.getByRole("button", { name: "Close sign-up" }).click();
    await expect(page.getByText("Closed. New people need an invitation from you.")).toBeVisible();
  }
  expect(problems, problems.join("\n")).toEqual([]);
});
