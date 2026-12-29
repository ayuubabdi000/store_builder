import assert from "node:assert/strict";
import { test } from "node:test";
import { cost, dollars, micro, minor, money, priced } from "../src/lib/money.ts";

test("money that people type and read", () => {
  assert.deepEqual(["1.50", "1,5", " 2 ", "0", "0.07"].map(minor), [150, 150, 200, 0, 7]);
  for (const wrong of ["", "x", "-1", "1.234", "1 000", "$2", "1234567"]) assert.ok(Number.isNaN(minor(wrong)), wrong);
  assert.deepEqual([150, 200, 0].map(money), ["1.50", "2", "0"]);
  assert.equal(priced(150, "USD"), "$1.50");
  assert.equal(priced(200, "USD"), "$2");
});

test("dollars for AI, in millionths", () => {
  assert.deepEqual(["0.15", "10", "0,0011", "0", "0.000001"].map(micro), [150_000, 10_000_000, 1_100, 0, 1]);
  for (const wrong of ["", "-1", "1.0000001", "1e3", "a"]) assert.ok(Number.isNaN(micro(wrong)), wrong);
  assert.deepEqual([150_000, 10_000_000, 1_100, 0, 1].map(dollars), ["0.15", "10", "0.0011", "0", "0.000001"]);
  assert.deepEqual([0, 36_000, 1_100, 4_280_000, -36_000].map(cost), ["$0.00", "$0.036", "$0.0011", "$4.28", "-$0.036"]);
});
