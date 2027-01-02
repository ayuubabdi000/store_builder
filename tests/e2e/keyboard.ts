/** Uses a page with only the keyboard. */

import { expect, type Locator, type Page } from "@playwright/test";
import { problems } from "./check";

/** Moves with the Tab key until this has the focus, and expects to see where the focus is. */
export async function reach(page: Page, target: Locator) {
  await expect(target).toBeVisible();
  for (let presses = 0; presses < 150; presses++) {
    if (await target.evaluate((element) => element === document.activeElement)) {
      const seen = await target.evaluate((element) => {
        const visible = (one: Element | null) => {
          if (!one) return false;
          const { outlineStyle, outlineWidth, boxShadow } = getComputedStyle(one);
          return (outlineStyle !== "none" && outlineWidth !== "0px") || boxShadow !== "none";
        };
        return visible(element) || visible(element.closest("label"));
      });
      if (!seen) problems.push(`No visible focus: ${target}`);
      return;
    }
    await page.keyboard.press("Tab");
  }
  throw new Error(`The keyboard cannot reach ${target}`);
}

export async function press(page: Page, target: Locator) {
  await expect(target).toBeEnabled();
  await reach(page, target);
  await page.keyboard.press("Enter");
}

export async function write(page: Page, target: Locator, text: string) {
  await reach(page, target);
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.type(text);
}
