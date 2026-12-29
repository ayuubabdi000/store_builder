import assert from "node:assert/strict";
import { test } from "node:test";
import { readLimits } from "../src/lib/servers.ts";

const EMPTY = { share: "", tax: "", highest_price: "", highest_month: "", most_places: "", grace_days: "14" };
const SIZE = { item_id: "example-kvm2-usd-1m", data_center_id: "19", template_id: " 1130 " };

test("what is not decided stays undecided", () => {
  const nothing = { share: null, tax: null, highest_price: null, highest_month: null, most_places: null, allowed: null, grace_days: 14 };
  assert.deepEqual(readLimits(EMPTY, []), nothing);
  assert.deepEqual(readLimits(EMPTY, [{ item_id: " ", data_center_id: "", template_id: "" }]), nothing);
});

test("what is decided is read exactly", () => {
  const typed = { share: "50", tax: "0", highest_price: "24.99", highest_month: "50", most_places: " 6 ", grace_days: " 0 " };
  assert.deepEqual(readLimits(typed, [SIZE]), {
    share: 50, tax: 0, highest_price: 2_499, highest_month: 5_000, most_places: 6, grace_days: 0,
    allowed: [{ item_id: "example-kvm2-usd-1m", data_center_id: 19, template_id: 1130 }],
  });
});

test("nothing that makes no sense is sent", () => {
  const wrong = [{ share: "0" }, { share: "101" }, { share: "5.5" }, { share: "x" }, { tax: "51" }, { highest_price: "0" }, { highest_price: "-1" }, { most_places: "51" }, { grace_days: "" }, { grace_days: "61" }, { grace_days: "1.5" }, { highest_price: "60", highest_month: "50" }];
  for (const one of wrong) assert.equal(typeof readLimits({ ...EMPTY, ...one }, []), "string", JSON.stringify(one));
  for (const one of [{ item_id: "" }, { item_id: "a b" }, { data_center_id: "0" }, { template_id: "" }])
    assert.equal(typeof readLimits(EMPTY, [{ ...SIZE, ...one }]), "string", JSON.stringify(one));
});
