/** The same strict check for every page: accessibility, light and dark, three widths, and sizes. */

import { AxeBuilder } from "@axe-core/playwright";
import type { Page } from "@playwright/test";

const RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
export const problems: string[] = [];

/** Notes everything that a page of ours wanted to load, and the browser refused. */
export function watchPolicy(page: Page) {
  page.on("console", (message) => {
    if (/content security policy/i.test(message.text())) problems.push(`${page.url()}: ${message.text().slice(0, 300)}`);
  });
}

/** Says yes to every question that the page asks, and passes on what it said. */
export const sayYes = (page: Page, read: (question: string) => void = () => {}) =>
  page.addLocatorHandler(page.locator("dialog.question"), async (question) => {
    read(await question.innerText());
    await question.getByRole("button").first().click();
  });

/** What is too small to press or to read. Links inside a sentence are as high as their line. */
function sizes(): string[] {
  const found: string[] = [];
  // A small picture of a store, made of words, is only a picture.
  const shown = (one: Element) => one.checkVisibility({ visibilityProperty: true }) && !one.closest("[aria-hidden=true]");
  const small = (what: string, all: string, is: (one: Element) => boolean) => {
    for (const one of document.querySelectorAll(all))
      if (shown(one) && is(one)) found.push(`${what}: ${one.tagName} ${one.className} ${one.textContent?.trim().slice(0, 40)}`);
  };
  const letters = (one: Element) => parseFloat(getComputedStyle(one).fontSize);
  small("too low", "button, summary, select, textarea, input:not([type=checkbox], [type=radio]), label:has([type=checkbox], [type=radio]), a", (one) => {
    if (one.tagName === "A" && getComputedStyle(one).display === "inline") return false;
    return one.getBoundingClientRect().height < 43.5;
  });
  small("too small to read", "p:not(.hint, .problem), li, input:not([type=checkbox]), textarea, select", (one) => letters(one) < 16 && !one.closest(".tags, .hint"));
  small("too small", "body *", (one) => [...one.childNodes].some((n) => n.nodeType === 3 && n.textContent?.trim()) && letters(one) < 13);
  return found;
}

/** Looks for problems now, and reports all of them at the end. */
export async function check(page: Page, name: string) {
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    if (extra > 0) problems.push(`${name} at ${width}: ${extra} pixels too wide`);
    // Stores have designs of their own, so these sizes are only for the workspace.
    const ours = page.url().startsWith("http://localhost:3100");
    if (ours)
      for (const problem of await page.evaluate(sizes)) problems.push(`${name} at ${width}: ${problem}`);
    for (const mode of ours ? (["dark", "light"] as const) : (["light"] as const)) {
      await page.emulateMedia({ colorScheme: mode });
      // "Skip to content" covers the menu while it has the focus, which is right. When this tool closes its
      // helper page, the browser can give that link the focus, although nobody pressed a key.
      await page.evaluate(() => document.activeElement instanceof HTMLElement && document.activeElement.matches(".skip") && document.activeElement.blur());
      // A color that is still fading is not the one that people read. A turning sign never ends.
      await page.evaluate(() =>
        Promise.allSettled(
          document.getAnimations().filter((one) => one.effect?.getComputedTiming().endTime !== Infinity).map((one) => one.finished),
        ),
      );
      if (process.env.PICTURES && width !== 768)
        await page.screenshot({ path: `${process.env.PICTURES}/${name.replace(":", "")}-${width}${mode === "dark" ? "-dark" : ""}.png`, fullPage: true });
      // The preview is a store of its own, which is checked at its public address.
      const found = await new AxeBuilder({ page }).withTags(RULES).exclude("iframe").analyze();
      for (const { id, impact, nodes } of found.violations)
        problems.push(`${name} at ${width}, ${mode}: ${impact} ${id} ${nodes.map((n) => n.target.join(" ")).join(" | ")}`);
    }
  }
}
