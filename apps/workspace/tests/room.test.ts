import assert from "node:assert/strict";
import { test } from "node:test";
import { roomNews } from "../src/lib/room.ts";

const offers = [{}] as unknown as Parameters<typeof roomNews>[0]["offers"];
const NEW = { room: "free", waits: null, state: "none", offers } as const;

test("what an owner reads about room", () => {
  assert.equal(roomNews(NEW), "free");
  assert.equal(roomNews({ ...NEW, room: "upfront" }), "upfront");
  assert.equal(roomNews({ ...NEW, room: "none", offers: [] }), "none");
  assert.equal(roomNews({ ...NEW, room: "none" }), "building");
  assert.equal(roomNews({ ...NEW, state: "stopped" }), "free");
});

test("nobody reads about room who needs none", () => {
  for (const state of ["runs", "late"] as const) assert.equal(roomNews({ ...NEW, state }), null);
});

test("who has paid and waits always reads it, and who asked reads that there is room", () => {
  assert.equal(roomNews({ ...NEW, state: "runs", waits: "paid" }), "first");
  assert.equal(roomNews({ ...NEW, state: "runs", waits: "told" }), "free");
});
