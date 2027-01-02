import { expect, test, type Page } from "@playwright/test";
import { confirmPlan, openStep } from "./steps";

const shown = (page: Page, name: string) => page.getByRole("region", { name }).getByRole("img");

/** Waits until the picture has really loaded, and returns its address. */
async function loaded(page: Page, name: string) {
  const image = shown(page, name);
  await expect(image).toBeVisible({ timeout: 15_000 });
  await expect
    .poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth))
    .toBeGreaterThan(100);
  return (await image.getAttribute("src")) ?? "";
}

test("the owner creates, changes, keeps, and discards pictures", async ({ page }) => {
  await confirmPlan(page);
  await page.goto(page.url().replace(/brand$/, "products"));
  await expect(page.locator(".product").first()).toBeVisible();
  await openStep(page, "Pictures");
  for (const name of ["Brand", "Products", "Main picture", "Banners"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }

  const create = page.getByRole("button", { name: "Create a new picture" });
  await page.getByRole("button", { name: "Open Main picture" }).click();
  await expect(page.getByText("Your store shows a placeholder here.")).toBeVisible();
  await create.click();
  const first = await loaded(page, "New draft");
  await expect(page.getByText("Example only.")).toBeVisible();
  await expect(page.getByText("Your store shows a placeholder here.")).toBeVisible();
  await page.getByRole("button", { name: "Keep this one" }).click();
  await expect(shown(page, "New draft")).toBeHidden();
  expect(await loaded(page, "In use")).toBe(first);

  const change = page.getByRole("button", { name: "Change this picture" });
  await change.click();
  await expect(page.getByText("Describe what should change.")).toBeVisible();
  await page.getByLabel("Describe the change").fill("Make the background light green");
  await change.click();
  expect(await loaded(page, "New draft")).not.toBe(first);
  expect(await loaded(page, "In use")).toBe(first);
  await page.getByRole("button", { name: "Discard" }).click();
  await expect(shown(page, "New draft")).toBeHidden();
  expect(await loaded(page, "In use")).toBe(first);

  // A product's kept picture also appears on the products page.
  await page.getByRole("button", { name: "All pictures" }).click();
  await page.getByRole("button", { name: "Open Soy candle in a glass jar" }).click();
  await create.click();
  const photo = await loaded(page, "New draft");
  await page.getByRole("button", { name: "Keep this one" }).click();
  expect(await loaded(page, "In use")).toBe(photo);
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = () =>
      page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
    expect(await extra(), `editor at ${width}`).toBe(0);
    await page.screenshot({ path: `test-results/picture-${width}.png`, fullPage: true });
  }
  await page.getByRole("button", { name: "All pictures" }).click();
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    await page.screenshot({ path: `test-results/pictures-${width}.png`, fullPage: true });
  }
  await openStep(page, "Products");
  await expect(page.locator(`.product img[src="${photo}"]`)).toBeVisible();
});

test("all missing pictures are created at once and kept from the list", async ({ page }) => {
  await confirmPlan(page);
  await page.goto(page.url().replace(/brand$/, "images"));
  await page.getByRole("button", { name: "Create all missing pictures" }).click();
  const keep = page.getByRole("button", { name: /^Keep the draft of/ });
  await expect(page.getByText(/drafts are waiting for you/)).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("button", { name: "Create all missing pictures" })).toBeHidden();
  const count = await keep.count();
  expect(count).toBeGreaterThan(6);
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra, `list at ${width}`).toBe(0);
    await page.screenshot({ path: `test-results/drafts-${width}.png`, fullPage: true });
  }
  await page.getByRole("button", { name: "Keep the draft of Main picture" }).click();
  await expect(keep).toHaveCount(count - 1);
  await expect(page.locator(".tag.good")).toHaveCount(1);
  await page.getByRole("button", { name: "Discard the draft of Banner" }).click();
  await expect(keep).toHaveCount(count - 2);
  await expect(page.getByText("1 place still shows a placeholder.")).toBeVisible();
});

test("a store goes on while the picture service is off", async ({ page }) => {
  await confirmPlan(page);
  await page.goto(page.url().replace(/brand$/, "images"));
  await page.getByRole("button", { name: "Open Banner" }).click();
  await page.getByLabel("Describe the picture").fill("offline");
  await page.getByRole("button", { name: "Create a new picture" }).click();
  // Three attempts, with a pause after each, before the picture is given up.
  await expect(page.getByText("The picture service is off or too busy.")).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText("Your store shows a placeholder here.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Create a new picture" })).toBeEnabled();

  await openStep(page, "Products");
  await page.getByRole("button", { name: /^Approve \d+ products$/ }).click();
  await expect(page.getByText("Your products are approved.")).toBeVisible();
});

/** A tall picture of nothing, made in the page, so that no file has to be kept here. */
async function ownPhoto(page: Page, name: string, color: string) {
  const data = await page.evaluate((fill) => {
    const canvas = document.createElement("canvas");
    [canvas.width, canvas.height] = [600, 1000];
    const pen = canvas.getContext("2d")!;
    [pen.fillStyle] = [fill];
    pen.fillRect(0, 0, 600, 1000);
    return canvas.toDataURL("image/jpeg").split(",")[1]!;
  }, color);
  return { name, mimeType: "image/jpeg", buffer: Buffer.from(data, "base64") };
}

test("the owner adds own photos, and a bad one stops no other", async ({ page }) => {
  await confirmPlan(page);
  await page.goto(page.url().replace(/brand$/, "images"));
  const mine = page.getByRole("region", { name: "Your own photos" });
  const files = [await ownPhoto(page, "dress.jpg", "#a33"), await ownPhoto(page, "bag.jpg", "#36c"), { name: "list.jpg", mimeType: "image/jpeg", buffer: Buffer.from("no picture") }];
  await mine.getByLabel("Choose photos from your phone or computer").setInputFiles(files);
  for (const { name } of files) await mine.getByLabel(`Product of ${name}`).selectOption({ index: 1 });
  const add = mine.getByRole("button", { name: "Add 3 photos" });
  await expect(add).toBeDisabled(); // the owner has not said yet that they may use them
  await mine.getByRole("checkbox").check();
  await add.click();
  await expect(mine.getByRole("status")).toHaveText("2 photos added.", { timeout: 20_000 });
  await expect(mine.getByText("This is not a JPEG, PNG, or WebP photo.")).toBeVisible();
  await expect(mine.getByRole("checkbox")).toBeHidden(); // asked only once
  await mine.getByRole("button", { name: "Leave out list.jpg" }).click();
  await expect(mine.getByRole("listitem")).toHaveCount(0);
});
