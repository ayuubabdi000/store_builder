import { expect, test } from "@playwright/test";
/** From the business to approved products, without any AI (012). The first question and publishing follow. */
test("somebody who sells already is led to their own store", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Do you already sell?" })).toBeVisible();
  await page.getByRole("button", { name: /^I already sell/ }).click();
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL(/own\/business/); // the answer from before signing up, and only one store from it
  await page.goto("/workspaces");
  await expect(page.locator(".stores > li")).toHaveCount(1);
  await expect(page.getByRole("heading", { level: 2, name: "Do you already sell?" })).toBeVisible();
  await page.locator(".stores a").click();
  await page.waitForURL(/own\/business/);
  const id = page.url().match(/workspaces\/([^/]+)/)![1];
  await page.getByRole("button", { name: "Next: your products" }).click();
  await expect(page.getByText("Write the name of your business.")).toBeVisible();
  await page.getByLabel("Name of your business").fill("Hodan Fashion");
  await page.getByLabel("What do you sell?").fill("Dresses, hijabs, and bags");
  await page.getByLabel("WhatsApp or phone").fill("061 2345678");
  await page.getByRole("button", { name: "Next: your products" }).click();
  await expect(page.getByText("Begin with + and the number of your country, like +252 61 2345678.").nth(1)).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Name of your business")).toHaveValue("Hodan Fashion");
  await page.getByLabel("WhatsApp or phone").fill("+252 61 2345678");
  await page.getByRole("button", { name: "Next: your products" }).click();
  await page.waitForURL(/own\/products/);
  await page.getByRole("checkbox").check();
  const make = async (name: string, color: string) => {
    const d = await page.evaluate((f) => { const c = document.createElement("canvas"); c.width = 600; c.height = 900; const p = c.getContext("2d")!; p.fillStyle = "#eee"; p.fillRect(0, 0, 600, 900); p.fillStyle = f; p.fillRect(180, 80, 240, 740); return c.toDataURL("image/jpeg").split(",")[1]!; }, color);
    return { name, mimeType: "image/jpeg", buffer: Buffer.from(d, "base64") };
  };
  const files = [];
  for (const [n, c] of [["a", "#a33"], ["b", "#b55"], ["c", "#23523f"], ["d", "#cdaa7d"], ["e", "#36c"]] as const) files.push(await make(`${n}.jpg`, c));
  files.push({ name: "list.pdf.jpg", mimeType: "image/jpeg", buffer: Buffer.from("no") });
  await page.getByLabel("Choose photos").setInputFiles(files);
  await expect(page.getByRole("heading", { name: "5 products" })).toBeVisible({ timeout: 20000 });
  await expect(page.getByText(/list.pdf.jpg: This is not/)).toBeVisible();
  await page.getByLabel("Name of product 1").fill("Long red dress");
  await page.getByLabel("Name of product 3").pressSequentially("Dark green abaya", { delay: 40 });
  await page.getByRole("checkbox", { name: "Mark Long red dress" }).check();
  await page.getByRole("checkbox", { name: "Mark product 2" }).check();
  await page.getByRole("button", { name: "These 2 are one product" }).click();
  await expect(page.getByRole("heading", { name: "4 products" })).toBeVisible();
  await page.getByLabel("Price (USD) of Long red dress").fill("25");
  await page.getByLabel("One price for all (USD)").fill("12.50");
  await page.getByRole("button", { name: "Use it where none is" }).click();
  await expect(page.getByLabel("Price (USD) of Dark green abaya")).toHaveValue("12.50");
  await expect(page.getByLabel("Price (USD) of Long red dress")).toHaveValue("25");
  await page.getByRole("button", { name: /It has sizes or colors.*Long red dress/ }).click();
  await page.getByLabel("Sizes, with commas of Long red dress").fill("S, M, L");
  await page.getByRole("button", { name: "Next: how you sell" }).click();
  await expect(page.getByText(/2 products still need a name/)).toBeVisible();
  await page.getByLabel("Name of product 3").fill("Sand hijab");
  await page.getByLabel("Name of product 4").fill("Blue dress");
  await page.getByRole("button", { name: "Next: how you sell" }).click();
  await page.waitForURL(/\/selling/);
  await page.goto(`/workspaces/${id}/products`);
  await expect(page.getByText("Your products are approved.")).toBeVisible();
});

test("a wrong answer can be changed, and nothing is lost", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("button", { name: /^I have an idea/ }).click();
  await page.getByRole("button", { name: "I already sell something" }).click();
  await expect(page.getByRole("heading", { name: "Do you already sell?" })).toBeFocused();
  await page.getByRole("button", { name: /^I have an idea/ }).click();
  await page.getByLabel("Describe your store idea").fill("A calm little shop for handmade ceramics.");
  await page.getByRole("button", { name: "Create store" }).click();
  await page.waitForURL(/\/brief$/);
  await page.getByRole("button", { name: "I already sell", exact: true }).click();
  await page.waitForURL(/own\/business/);
  const menu = page.getByRole("navigation", { name: "Steps" });
  await expect(menu.getByRole("link", { name: /^Your products/ })).toBeVisible();
  await page.getByRole("button", { name: "Begin with an idea instead" }).click();
  await page.waitForURL(/\/brief$/);
  await expect(menu.getByRole("link", { name: /^Brief/ })).toBeVisible();
  await expect(page.getByLabel("What is your business?")).toHaveValue("A calm little shop for handmade ceramics.");
});

test("suggestions come only after a yes, and typed words stay", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /^I already sell/ }).click();
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("a long test password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL(/own\/business/);
  await page.goto(page.url().replace("business", "products"));
  await page.getByRole("checkbox").check();
  const files = [];
  for (const color of ["#a33", "#23523f", "#36c"]) {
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
  await page.getByLabel("Choose photos").setInputFiles(files);
  await expect(page.getByRole("heading", { name: "3 products" })).toBeVisible({ timeout: 20_000 });
  const asks = page.getByRole("region", { name: "Let the AI suggest names?" });
  await expect(asks).toContainText("Cloudflare");
  await page.getByLabel("Name of product 2").fill("My own name");
  await asks.getByRole("button", { name: /^Yes, look at/ }).click();
  await expect(page.getByText("Suggested by the AI. Please check it.")).toHaveCount(2, { timeout: 30_000 });
  await expect(page.getByLabel("Name of My own name")).toHaveValue("My own name");
  await expect(page.getByLabel(/^Price \(USD\) of/).first()).toHaveValue(""); // never suggested
  await expect(asks).toBeHidden();
});
