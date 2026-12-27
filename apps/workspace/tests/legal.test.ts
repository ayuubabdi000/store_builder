import assert from "node:assert/strict";
import test from "node:test";
import { hasGaps, legalState, readOperator } from "../src/lib/legal.ts";
import { changes, LEGAL_VERSION, privacy, terms } from "../src/texts/legal/index.ts";

const operator = { OPERATOR_NAME: "A", OPERATOR_COUNTRY: "B", OPERATOR_EMAIL: "c@d.example" };
const approved = { ...operator, TERMS_VERSION: LEGAL_VERSION };

test("nobody sees a text that the operator has not approved", () => {
  assert.equal(legalState(approved, false), "approved");
  for (const settings of [{}, operator, { ...operator, TERMS_VERSION: "2020-01-01" }, { TERMS_VERSION: LEGAL_VERSION }])
    assert.equal(legalState(settings, false), "waiting");
  assert.equal(legalState(approved, true), "waiting"); // a gap is left
  assert.equal(legalState({ LEGAL_DRAFTS: "show" }, true), "draft");
  assert.equal(readOperator({ ...operator, OPERATOR_COUNTRY: "" }), null);
  assert.equal(hasGaps([{ title: "x", parts: [["a", "[later]"]] }]), true);
  assert.equal(hasGaps([{ title: "x", parts: [["a", "b"]] }]), false);
});

test("both languages say the same, part by part", () => {
  for (const text of [privacy, terms]) {
    assert.equal(text.en.parts.length, text.so.parts.length);
    text.en.parts.forEach(([title, words], index) => {
      const other = text.so.parts[index]![1];
      const places = (one: string) => (one.match(/\{\w+\}/g) ?? []).sort();
      assert.deepEqual(places(other), places(words), title);
      assert.equal(other.includes("["), words.includes("["), title);
      assert.equal(other.split("**").length, words.split("**").length, title);
    });
  }
  assert.ok(changes.en && changes.so);
});
