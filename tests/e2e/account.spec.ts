import { expect, test, type Page } from "@playwright/test";
import { letters, newestLink } from "./letters";

const PASSWORD = "a long test password";
const NEW = "another long password";

async function looksRight(page: Page, name: string) {
  for (const width of [1440, 768, 360]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra, `${name} at ${width} pixels`).toBe(0);
    if (width !== 768) await page.screenshot({ path: `test-results/${name}-${width}.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 1280, height: 800 });
}

async function register(page: Page, email: string) {
  await page.goto("/register");
  await expect(page.getByText("A new store takes only test orders")).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
}

async function signIn(page: Page, email: string, password: string) {
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

const address = () => `e2e-${crypto.randomUUID().slice(0, 13)}@example.com`;

test("an owner confirms an address, forgets the password, and gets back in", async ({ page, browser }) => {
  test.setTimeout(120_000);
  page.setDefaultTimeout(15_000);
  const email = address();
  await register(page, email);
  await page.getByRole("link", { name: /^Your account/ }).click();
  await expect(page.getByText("Not confirmed")).toBeVisible();
  await page.getByRole("button", { name: "Send me a link" }).click();
  await expect(page.getByText("A link is on its way.")).toBeVisible();
  await looksRight(page, "account-not-confirmed");
  const link = await newestLink(email, 2);
  await page.goto(link);
  await expect(page.getByText(`Is ${email} your address?`)).toBeVisible();
  expect(page.url()).toMatch(/\/link$/); // the secret part is gone from the address
  await looksRight(page, "link-confirm");
  await page.getByRole("button", { name: "Yes, confirm it" }).click();
  await expect(page.getByRole("heading", { name: "Your email address is confirmed." })).toBeFocused();
  await page.goto(link);
  await expect(page.getByRole("heading", { name: "This link does not work any more" })).toBeFocused();
  await looksRight(page, "link-over");
  await page.goto("/account");
  await expect(page.getByText("Confirmed", { exact: true })).toBeVisible();

  // On a phone, without the password.
  const phone = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  phone.setDefaultTimeout(15_000);
  await phone.goto("/sign-in");
  await phone.getByRole("link", { name: "Forgot your password?" }).click();
  await phone.getByRole("button", { name: "Send me a link" }).click();
  await expect(phone.getByText("Enter an email address")).toBeVisible();
  await phone.getByLabel("Email").fill("nobody@example.com");
  await looksRight(phone, "forgot");
  await phone.getByRole("button", { name: "Send me a link" }).click();
  await expect(phone.getByRole("heading", { name: "Look into your mailbox" })).toBeFocused();
  await phone.goto("/forgot");
  await phone.getByLabel("Email").fill(email);
  await phone.getByRole("button", { name: "Send me a link" }).click();
  await expect(phone.getByRole("heading", { name: "Look into your mailbox" })).toBeVisible();
  await phone.goto(await newestLink(email, 3));
  await phone.getByLabel("New password").fill("short");
  await phone.getByRole("button", { name: "Save the new password" }).click();
  await expect(phone.getByText("Use between 12 and 128 characters.")).toBeVisible();
  await looksRight(phone, "link-password");
  await phone.getByLabel("New password").fill(NEW);
  await phone.getByRole("button", { name: "Save the new password" }).click();
  await expect(phone.getByRole("heading", { name: "Your new password is saved." })).toBeVisible();
  await page.goto("/workspaces");
  await expect(page).toHaveURL(/\/sign-in$/); // the computer is signed out
  await signIn(phone, email, PASSWORD);
  await expect(phone.getByText("That email and password do not match.")).toBeVisible();
  await signIn(phone, email, NEW);
  await expect(phone.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  expect(letters("nobody@example.com")).toEqual([]);
});

test("an owner changes the password and the address, and signs out everywhere", async ({ page, browser }) => {
  test.setTimeout(120_000);
  page.setDefaultTimeout(15_000);
  const [email, fresh] = [address(), address()];
  await register(page, email);
  const phone = await (await browser.newContext({ baseURL: "http://localhost:3100" })).newPage();
  phone.setDefaultTimeout(15_000);
  await signIn(phone, email, PASSWORD);
  await expect(phone.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();

  await page.goto("/account");
  await page.getByRole("button", { name: "Change password…" }).click();
  await page.getByLabel("New password").fill(NEW);
  await page.getByLabel("Your present password").fill("not this one");
  await looksRight(page, "account-password");
  await page.getByRole("button", { name: "Change password", exact: true }).click();
  await expect(page.getByText("That is not your password.")).toBeVisible();
  await page.getByLabel("Your present password").fill(PASSWORD);
  await page.getByRole("button", { name: "Change password", exact: true }).click();
  await expect(page.getByText("Your password is changed.")).toBeVisible();
  await phone.goto("/workspaces");
  await expect(phone).toHaveURL(/\/sign-in$/);

  await page.getByRole("button", { name: "Change address…" }).click();
  await page.getByLabel("New email address").fill(fresh);
  await page.getByLabel("Your password").fill(NEW);
  await page.getByRole("button", { name: "Send a link to the new address" }).click();
  await expect(page.getByText(`We sent a link to ${fresh}.`)).toBeVisible();
  await expect(page.getByRole("main").getByText(email, { exact: true }).first()).toBeVisible();
  await page.goto(await newestLink(fresh));
  await page.getByRole("button", { name: "Yes, confirm it" }).click();
  await expect(page.getByRole("heading", { name: `Your account now uses ${fresh}.` })).toBeVisible();

  await signIn(phone, fresh, NEW);
  await expect(phone.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible();
  await page.goto("/account");
  await page.getByRole("button", { name: "Sign out everywhere" }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await phone.goto("/account");
  await expect(phone).toHaveURL(/\/sign-in$/);
});

test("the account pages speak Somali, and remember it", async ({ page }) => {
  test.setTimeout(120_000);
  page.setDefaultTimeout(15_000);
  const email = address();
  await page.goto("/register");
  await expect(page.getByRole("main")).toHaveAttribute("lang", "en");
  await page.getByRole("button", { name: "Soomaali" }).click();
  await expect(page.getByRole("main")).toHaveAttribute("lang", "so");
  await expect(page).toHaveTitle(/^Samee akoonkaaga/);
  await looksRight(page, "so-register");
  await page.getByRole("button", { name: "Samee akoon" }).click();
  await expect(page.getByText("Geli ciwaan iimayl")).toBeVisible();
  await page.getByLabel("Iimayl").fill(email);
  await page.getByLabel("Furaha sirta ah").fill(PASSWORD);
  await page.getByRole("button", { name: "Samee akoon" }).click();
  await expect(page.getByRole("button", { name: /^Begin with my shop/ })).toBeVisible(); // the rest is in English
  await page.goto("/account");
  await expect(page.getByRole("heading", { level: 1, name: "Akoonkaaga" })).toBeVisible();
  await looksRight(page, "so-account");
  await newestLink(email);
  expect(letters(email)[0]!.subject).toBe("Xaqiiji ciwaanka iimaylkaaga");
  await page.goto(await newestLink(email));
  await looksRight(page, "so-link");
  await page.getByRole("button", { name: "Haa, xaqiiji" }).click();
  await expect(page.getByRole("heading", { name: "Ciwaanka iimaylkaaga waa la xaqiijiyay." })).toBeVisible();

  await page.goto("/account");
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Your account" })).toBeVisible();
  await page.getByRole("button", { name: "Soomaali" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Akoonkaaga" })).toBeVisible();
  await page.getByRole("button", { name: "Tirtir akoonkayga…" }).click();
  await page.getByLabel("Furahaaga sirta ah").fill("not this one");
  await page.getByRole("button", { name: "Tirtir akoonkayga", exact: true }).click();
  await expect(page.getByText("Kani maaha furahaaga sirta ah.")).toBeVisible();
  await page.getByRole("button", { name: "Ka bax meel kasta" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Soo gal" })).toBeVisible();
  await looksRight(page, "so-sign-in");
});
