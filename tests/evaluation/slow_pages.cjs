// Measures when the text of the pages for real owners can be read on a slow phone connection (NFR-303).
// It makes one account, so use it only with a test copy that lets everybody join. tests/e2e/speed.spec.ts uses it too.
//   node tests/evaluation/slow_pages.cjs <address of the workspace> [<address of an open store>]
const { chromium } = require("../e2e/node_modules/@playwright/test");

const ROUNDS = 3;
const TARGET = 5000;
const SPEED = (400 * 1000) / 8; // bytes a second
const DELAY = 400; // milliseconds until each answer begins, as in a slow mobile network

async function main() {
  const [workspace, store] = process.argv.slice(2);
  const browser = await chromium.launch({ channel: "chrome" });
  const owner = await browser.newContext();
  const made = await owner.request.post(`${workspace}/api/v1/auth/register`, {
    data: { email: `slow-${Date.now()}@example.com`, password: "a long test password", terms: process.env.TERMS, adult: true },
    headers: { Origin: workspace },
  });
  if (made.status() !== 201) throw new Error(`Making an account answered ${made.status()}`);
  const signedIn = await owner.storageState();
  const pages = [
    ...["/register", "/sign-in", "/forgot", "/link", "/privacy", "/terms", "/contact"].map((path) => [workspace + path]),
    ...["/account", "/workspaces"].map((path) => [workspace + path, signedIn]),
    ...(store ? ["/-/contact", "/-/privacy", "/-/report"].map((path) => [store + path]) : []),
  ];
  await measure(browser, pages);
  await browser.close();
}

/** Prints when each page can be read. Each one is an address, and possibly cookies. */
async function measure(browser, pages) {
  let late = 0;
  for (const [address, storageState] of pages) {
    const times = [];
    const reads = []; // when the first text was there
    let bytes = 0;
    for (let round = 0; round < ROUNDS; round++) {
      // Each visit is a first visit: nothing is kept from the one before.
      const context = await browser.newContext({ storageState, viewport: { width: 360, height: 800 } });
      const page = await context.newPage();
      const network = await context.newCDPSession(page);
      await network.send("Network.enable");
      await network.send("Network.emulateNetworkConditions", {
        offline: false, latency: DELAY, downloadThroughput: SPEED, uploadThroughput: SPEED,
      });
      bytes = 0;
      network.on("Network.loadingFinished", (one) => (bytes += one.encodedDataLength));
      const answer = await page.goto(address, { waitUntil: "load", timeout: 60_000 });
      if (!answer.ok() || page.url() !== address) throw new Error(`${address} answered ${answer.status()} at ${page.url()}`);
      // The biggest text or picture is there, and with it everything above it.
      // A small page can be loaded before it is painted, so this waits for it.
      reads.push(
        await page.evaluate(
          () =>
            new Promise((done) => {
              new PerformanceObserver((list) => {
                const first = list.getEntriesByName("first-contentful-paint")[0];
                if (first) done(first.startTime);
              }).observe({ type: "paint", buffered: true });
            }),
        ),
      );
      times.push(
        await page.evaluate(
          () =>
            new Promise((done) => {
              new PerformanceObserver((list) => done(list.getEntries().at(-1).startTime)).observe({ type: "largest-contentful-paint", buffered: true });
            }),
        ),
      );
      await context.close();
    }
    times.sort((a, b) => a - b);
    reads.sort((a, b) => a - b);
    if (times.at(-1) > TARGET) late++;
    const { host, pathname } = new URL(address);
    console.log(`${host.split(".")[0]}${pathname.replace(/(\/order\/).*/, "$1…")}: first text ${Math.round(reads[ROUNDS >> 1])} ms, everything big: middle ${Math.round(times[ROUNDS >> 1])} ms, slowest ${Math.round(times.at(-1))} ms, ${Math.round(bytes / 1024)} KB in all`);
  }
  console.log(`${pages.length} pages, ${late} later than ${TARGET} ms`);
}

module.exports = { measure };
if (require.main === module)
  main().catch((problem) => {
    console.error(problem.message);
    process.exit(1);
  });
