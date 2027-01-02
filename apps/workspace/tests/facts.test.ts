import assert from "node:assert/strict";
import test from "node:test";
import { factsOf, powerOf } from "../src/lib/facts.ts";
import { textsFor } from "../src/lib/language.ts";

const words = textsFor("en").plan.facts;

test("one store is not called stores", () => {
  const facts = factsOf(words, { stores: 1, online: 1 }, 300, 12);
  assert.deepEqual(facts, ["Build 1 store", "Put 1 store online", "Hosting and a web address included", "300 credits a month for AI work", "Enough for 25 changes of the look"]);
});

test("more of everything, and no example that would not be true", () => {
  assert.deepEqual(factsOf(words, { stores: 10, online: 5 }, 2000, 12).slice(0, 4), ["Build 10 stores", "Put 5 of them online", "Hosting and a web address included", "2,000 credits a month for AI work"]);
  assert.equal(factsOf(words, { stores: 1, online: 1 }, 20, 12).at(-1), "Enough for 1 change of the look");
  for (const look of [undefined, 0, 400]) assert.equal(factsOf(words, { stores: 1, online: 1 }, 300, look).length, 4);
});

test("before credits begin, the limits of a month are named", () => {
  const facts = factsOf(words, { stores: 2, online: 1, ai: 30, searches: 100, pictures: 60 }, null);
  assert.deepEqual(facts.slice(1), ["Put 1 store online", "Hosting and a web address included", "30 AI works a month", "100 product searches a month", "60 pictures a month"]);
});

test("each plan says what power it brings, and nothing that is not there", () => {
  const power = textsFor("en").plan.power;
  assert.match(powerOf(power, { reserved: 0, reserved_room: null }), /^Shared power/);
  assert.equal(powerOf(power, { reserved: 1, reserved_room: "yes" }), "Reserved power for 1 store");
  assert.equal(powerOf(power, { reserved: 2, reserved_room: "not_yet" }), "Reserved power for 2 stores. Not available yet");
  for (const one of ["en", "so"] as const) assert.doesNotMatch(JSON.stringify(textsFor(one).plan.power.kinds), /[0-9]/); // no promise that nobody measured
});
