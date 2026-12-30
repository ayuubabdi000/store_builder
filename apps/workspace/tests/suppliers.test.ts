import assert from "node:assert/strict";
import { test } from "node:test";
import { factLines } from "../src/lib/suppliers.ts";

const NOTHING = { verified: null, ready_to_ship: null, years: null, score: null, count: null, response: null, on_time: null, delivery: null };

test("what is not known is named, and never shown as a no", () => {
  const { known, unknown } = factLines(NOTHING);
  assert.deepEqual(known, []);
  assert.deepEqual(unknown, ["verified or not", "years", "reviews", "how often it answers", "ready to ship or not"]);
});

test("a no and a zero are known", () => {
  const { known, unknown } = factLines({ ...NOTHING, verified: false, ready_to_ship: false, years: 0, score: 500, count: 1, response: 0 });
  assert.deepEqual(known.map((one) => one.text), ["Not verified", "New there", "5.0 of 5 from 1 review", "Answers 0%", "Made after you order"]);
  assert.ok(known.every((one) => !one.good));
  assert.deepEqual(unknown, []);
});

test("everything", () => {
  const { known } = factLines({ verified: true, ready_to_ship: true, years: 9, score: 467, count: 312, response: 99, on_time: 98, delivery: "Delivery by Jan 08" });
  assert.deepEqual(known.map((one) => one.text), ["Verified by the marketplace", "9 years there", "4.7 of 5 from 312 reviews", "Answers 99%", "Ready to ship", "98% sent on time", "Delivery by Jan 08"]);
});

test("a score without its number says nothing", () => {
  assert.ok(factLines({ ...NOTHING, score: 500 }).unknown.includes("reviews"));
});
