import { expect, test } from "@playwright/test";
import { confirmPlan, openDetails } from "./steps";

test("the owner edits, approves, and replaces a brand", async ({ page }) => {
  await confirmPlan(page);
  await expect(page.getByText("Example only.")).toBeVisible();
  const preview = page.getByRole("figure");
  const approve = page.getByRole("button", { name: "Approve this brand" });
  const approved = page.getByText("Your brand is approved.");

  await openDetails(page);
  await page.getByLabel("Store name").fill("Bee & Co");
  await expect(preview.getByText("Bee & Co").first()).toBeVisible();
  await expect(approve).toBeHidden(); // unsaved changes cannot be approved

  await page.getByLabel("Text color").fill("#dddddd");
  await expect(page.getByText("Text on the page: Hard to read")).toBeVisible();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("This is hard to read on the background color.")).toBeVisible();
  await page.getByLabel("Text color").fill("#222222");
  await page.getByLabel("Font", { exact: true }).selectOption("Lora");
  await page.getByRole("button", { name: "Save changes" }).click();
  await approve.click();
  await expect(approved).toBeVisible();

  await page.reload();
  await expect(approved).toBeVisible();
  await openDetails(page);
  await expect(page.getByLabel("Store name")).toHaveValue("Bee & Co");
  await expect(page.getByLabel("Font", { exact: true })).toHaveValue("Lora");

  // A changed brand is a new version, which needs a new approval.
  await page.getByLabel("Tagline").fill("Light from the hive");
  await expect(approved).toBeHidden();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Your earlier brand still is.")).toBeVisible();
  await approve.click();
  await expect(approved).toBeVisible();

  const color = await page.getByRole("list", { name: "Your colors" }).textContent();
  await page.getByLabel("Suggest a new brand").fill("Other colors");
  await page.getByRole("button", { name: "Suggest a new brand" }).click();
  await expect(page.getByText("You asked for a change")).toBeVisible();
  await expect(approve).toBeVisible();
  expect(await page.getByRole("list", { name: "Your colors" }).textContent()).not.toBe(color);
});

test("the brand page needs a plan, and fits narrow and wide screens", async ({ page }) => {
  await confirmPlan(page);
  await openDetails(page);
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra).toBe(0);
    await page.screenshot({ path: `test-results/brand-${width}.png`, fullPage: true });
  }

  await page.goto("/workspaces");
  await page.getByRole("button", { name: "I only have an idea" }).click();
  await page.getByRole("button", { name: "Create store" }).click();
  await expect(page.getByLabel("What is your business?")).toBeVisible();
  await page.goto(page.url().replace(/brief$/, "brand"));
  await expect(page.getByText("Confirm your business plan first.")).toBeVisible();
});

test("the owner adds a logo and removes it again", async ({ page }) => {
  await confirmPlan(page);
  const part = page.getByRole("region", { name: "Your logo" });
  await expect(part.getByLabel("Choose your logo")).toBeDisabled(); // the owner has not said yet that they may use it
  await part.getByRole("checkbox").check();
  const data = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    [canvas.width, canvas.height] = [600, 200];
    const pen = canvas.getContext("2d")!;
    pen.fillStyle = "#0b5fa5";
    pen.fillRect(20, 20, 160, 160);
    pen.fillRect(220, 70, 340, 60);
    return canvas.toDataURL("image/png").split(",")[1]!;
  });
  await part.getByLabel("Choose your logo").setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: Buffer.from(data, "base64") });
  await expect(part.getByRole("status")).toContainText("Your logo is saved.");
  await expect(part.getByRole("img", { name: "Your logo" })).toBeVisible();
  await expect(part.getByRole("checkbox")).toBeHidden();
  await part.getByRole("button", { name: "Remove" }).click();
  await page.getByRole("button", { name: "Yes, remove it" }).click();
  await expect(part.getByText("Your store shows your name in letters")).toBeVisible();
});
