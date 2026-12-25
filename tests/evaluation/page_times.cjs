// Measures how long public pages take in a real browser (NFR-012). Nothing is written or sent.
//   node tests/evaluation/page_times.cjs <address of the workspace> <address of a published store>
const { chromium } = require("../e2e/node_modules/@playwright/test");

const ROUNDS = 15;
const TARGET = 3000;

(async () => {
  const [workspace, store] = process.argv.slice(2);
  const browser = await chromium.launch({ channel: "chrome" });
  const finder = await browser.newPage();
  await finder.goto(`${store}/products`);
  const product = await finder.locator('main a[href^="/products/"]').first().getAttribute("href");
  const pages = [
    ...["/", "/sign-in", "/register"].map((path) => workspace + path),
    ...["/", "/products", product, "/about"].map((path) => store + path),
  ];
  const all = [];
  for (const address of pages) {
    const times = [];
    for (let round = 0; round < ROUNDS; round++) {
      // Each visit is a first visit: nothing is kept from the one before.
      const context = await browser.newContext();
      const page = await context.newPage();
      const answer = await page.goto(address, { waitUntil: "load" });
      if (!answer.ok()) throw new Error(`${address} answered ${answer.status()}`);
      times.push(
        await page.evaluate(() => {
          const [visit] = performance.getEntriesByType("navigation");
          return visit.loadEventStart - visit.startTime;
        }),
      );
      await context.close();
    }
    times.sort((a, b) => a - b);
    all.push(...times);
    const place = new URL(address);
    console.log(
      `${place.host.split(".")[0]}${place.pathname}: middle ${Math.round(times[ROUNDS >> 1])} ms, slowest ${Math.round(times.at(-1))} ms`,
    );
  }
  all.sort((a, b) => a - b);
  const p95 = all[Math.ceil(all.length * 0.95) - 1];
  const inTime = all.filter((time) => time <= TARGET).length;
  console.log(`${all.length} loads, 95% within ${Math.round(p95)} ms, ${inTime} within ${TARGET} ms`);
  await browser.close();
})().catch((problem) => {
  console.error(problem.message);
  process.exit(1);
});
