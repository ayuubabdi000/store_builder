import assert from "node:assert/strict";
import test from "node:test";
import { dayIn, explain, fill, pickLanguage, readLanguages, textsFor } from "../src/lib/language.ts";
import { en } from "../src/texts/en.ts";
import { so } from "../src/texts/so.ts";

type Found = Map<string, string>;

function texts(value: unknown, path = "", found: Found = new Map()): Found {
  if (typeof value === "string") found.set(path, value);
  else for (const [key, one] of Object.entries(value as object)) texts(one, `${path}/${key}`, found);
  return found;
}

test("every text exists in both languages, with the same places to fill in", () => {
  const [first, second] = [texts({ ...en, problems: {} }), texts({ ...so, problems: {} })];
  assert.deepEqual([...second.keys()].sort(), [...first.keys()].sort());
  for (const [path, text] of first) {
    const other = second.get(path)!;
    assert.ok(other.trim(), path);
    const places = (one: string) => (one.match(/\{\w+\}/g) ?? []).sort();
    assert.deepEqual(places(other), places(text), path);
    assert.equal(other.endsWith("…"), text.endsWith("…"), path);
  }
});

test("a problem is explained in the chosen language", () => {
  const error = { code: "link_over", message: "Over.", next_action: "Ask." };
  assert.equal(explain(textsFor("en"), error).message, "Over.");
  assert.notEqual(explain(textsFor("so"), error).message, "Over.");
  assert.equal(explain(textsFor("so"), { ...error, code: "new" }).message, so.problems.unexpected![0]);
});

test("Somali is used only when it is switched on", () => {
  assert.deepEqual(readLanguages(undefined), ["en"]);
  assert.deepEqual(readLanguages("en, so"), ["en", "so"]);
  assert.equal(pickLanguage(["en"], "so", "so"), "en");
  assert.equal(pickLanguage(["en", "so"], undefined, "so-SO,en;q=0.8"), "so");
  assert.equal(pickLanguage(["en", "so"], "en", "so-SO"), "en");
  assert.equal(pickLanguage(["en", "so"], "xx", null), "en");
});

test("days and names", () => {
  assert.equal(dayIn("en", "2027-01-09T10:00:00Z"), "Jan 9, 2027");
  assert.equal(dayIn("so", "2027-01-09T10:00:00Z"), "9 Jannaayo 2027");
  assert.equal(fill("To {email}", { email: "a@b.example" }), "To a@b.example");
});
