import assert from "node:assert/strict";
import { test } from "node:test";
import { minor, money, priced } from "../src/lib/money.ts";

test("money that people type and read", () => {
  assert.deepEqual(["1.50", "1,5", " 2 ", "0", "0.07"].map(minor), [150, 150, 200, 0, 7]);
  for (const wrong of ["", "x", "-1", "1.234", "1 000", "$2", "1234567"]) assert.ok(Number.isNaN(minor(wrong)), wrong);
  assert.deepEqual([150, 200, 0].map(money), ["1.50", "2", "0"]);
  assert.equal(priced(150, "USD"), "$1.50");
  assert.equal(priced(200, "USD"), "$2");
});
