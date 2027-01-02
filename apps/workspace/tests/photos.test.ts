import assert from "node:assert/strict";
import { test } from "node:test";
import { productFor, sendAll, type Chosen } from "../src/lib/photos.ts";

const PRODUCTS = [{ id: "a", number: "C-77" }, { id: "b", number: "C-77-2" }, { id: "c", number: null }, { id: "d", number: "12" }];

test("a file named like a product's number belongs to it", () => {
  for (const [file, id] of [
    ["C-77.jpg", "a"], ["c-77.JPEG", "a"], ["C-77 (2).jpg", "a"], ["C-77_3.png", "a"], ["C-77-2.jpg", "b"],
    ["12.webp", "d"], ["12-1.webp", "d"], ["IMG_2041.jpg", ""], ["C-778.jpg", ""], [".jpg", ""],
  ] as const) assert.equal(productFor(file, PRODUCTS), id, file);
});

const photo = (id: string, target: string): Chosen => ({ id, name: `${id}.jpg`, target });
const lost = { code: "unreachable", message: "", next_action: "", work_saved: false };

test("two at a time, and photos of one product in their order", async () => {
  let now = 0, most = 0;
  const seen: string[] = [], busy = new Set<string>();
  const photos = [photo("1", "a"), photo("2", "a"), photo("3", "b"), photo("4", "a"), photo("5", "c")];
  await sendAll(photos, async (one) => {
    assert.ok(!busy.has(one.target), "two photos of one product at once");
    busy.add(one.target);
    most = Math.max(most, ++now);
    await new Promise((done) => setTimeout(done, one.id === "1" ? 20 : 2));
    now--;
    busy.delete(one.target);
    seen.push(one.id);
    return null;
  }, () => {});
  assert.equal(most, 2);
  assert.deepEqual([...seen].sort(), ["1", "2", "3", "4", "5"]);
  assert.deepEqual(seen.filter((id) => "124".includes(id)), ["1", "2", "4"]);
});

test("one bad photo stops no other, and a lost connection stops all", async () => {
  const told: string[] = [];
  const photos = ["1", "2", "3", "4", "5", "6"].map((id) => photo(id, id));
  const bad = { ...lost, code: "photo_unusable" };
  await sendAll(photos, async (one) => (one.id === "2" ? bad : null), (one, problem) => told.push(one.id + (problem ? "!" : "")));
  assert.deepEqual(told.sort(), ["1", "2!", "3", "4", "5", "6"]);
  let asked = 0;
  await sendAll(photos, async () => (asked++, lost), () => {});
  assert.equal(asked, 2);
});
