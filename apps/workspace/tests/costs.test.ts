import assert from "node:assert/strict";
import { test } from "node:test";
import type { Costs, SupplierChange } from "../src/lib/api.ts";
import { agreedSum, changeText, costRows, earnLine, lossLine, missingParts } from "../src/lib/costs.ts";

const COSTS = {
  piece: 500, shipping: 400, customs: 90, other: 0, known: 990, complete: true, price: 2000, price_without_tax: 2000,
  earned: 1010, at_least_lost: null, first_order: null, suggested: 1500,
} as Costs;

test("what is earned or lost", () => {
  assert.deepEqual(earnLine(COSTS, "USD"), { text: "You earn 10.10 USD on each piece", look: "good" });
  assert.deepEqual(earnLine({ ...COSTS, earned: -100 }, "USD"), { text: "You lose 1 USD on each piece", look: "bad" });
  assert.equal(earnLine({ ...COSTS, earned: 0 }, "USD").text, "You earn 0 USD on each piece");
});

test("what is not known is said, and is never a promise", () => {
  const open = { ...COSTS, shipping: null, customs: null, known: 500, complete: false, earned: null };
  assert.deepEqual(earnLine(open, "USD"), { text: "You earn at most 15 USD on each piece. Not known yet: shipping and customs", look: "open" });
  assert.match(earnLine({ ...open, at_least_lost: 40 }, "USD").text, /^You lose at least 0\.40 USD/);
  const nothing = { ...open, piece: null, known: 0 };
  assert.deepEqual(missingParts(nothing), ["what one piece costs you", "shipping", "customs"]);
  assert.match(earnLine(nothing, "USD").text, /not known yet/);
  const rows = Object.fromEntries(costRows(open, "USD"));
  assert.equal(rows.Shipping, "Not known");
  assert.equal(rows["Together, at least"], "5 USD");
});

test("free is something else than not known", () => {
  assert.equal(Object.fromEntries(costRows({ ...COSTS, shipping: 0 }, "USD")).Shipping, "Nothing");
});

test("a loss, and the sum that was read", () => {
  const loss = { product_id: "1", name: "Candle", currency: "USD", lost_minor: 50, pieces: 1, complete: true, rate_day: null };
  assert.equal(lossLine(loss), "Candle: you lose 0.50 USD on each piece");
  assert.equal(lossLine({ ...loss, pieces: 3, complete: false }), "Candle: you lose at least 0.50 USD on an order of 3 pieces");
  assert.equal(agreedSum([loss, { ...loss, lost_minor: 25 }]), 75);
});

test("what has changed at a supplier", () => {
  const change = (more: object) => changeText({ id: "1", because: null, before_minor: null, after_minor: null, currency: null, at: "", ...more } as SupplierChange);
  assert.equal(change({ what: "dearer", before_minor: 500, after_minor: 700, currency: "USD" }), "The supplier’s price rose from 5 to 7 USD, 40% more.");
  assert.match(change({ what: "loss", because: "money" }), /exchange rate/);
  assert.match(change({ what: "loss", because: "supplier" }), /supplier’s price rose/);
  assert.match(change({ what: "gone" }), /two different days/);
  assert.match(change({ what: "changed" }), /another product/);
});
