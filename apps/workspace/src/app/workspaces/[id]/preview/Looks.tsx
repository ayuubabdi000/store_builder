"use client";

import { ShopSketch, type Shown } from "@/components/ShopSketch";
import type { ApiError, StoreState } from "@/lib/api";

const LOOKS = [
  ["strong", "Strong", "Your color across the page"],
  ["soft", "Soft", "Round, light, and centered"],
  ["calm", "Calm", "Thin lines and much room"],
] as const;

type Props = {
  path: string;
  shown: Shown;
  look: StoreState["look"];
  busy: boolean;
  act: (method: string, target: string, body?: unknown) => Promise<ApiError | null>;
};

/** Three small pictures of the store, with the owner's own products, to choose from. */
export function Looks({ path, shown, look, busy, act }: Props) {
  return (
    <section className="card" aria-labelledby="looks">
      <h2 id="looks">Choose a look</h2>
      <p className="hint">These are small pictures of your own store. You can choose another one later, for free.</p>
      <div className="looks">
        {LOOKS.map(([id, name, words]) => (
          <button key={id} type="button" className="look" aria-pressed={look === id} disabled={busy} onClick={() => act("PUT", "/own/look", { look: id })}>
            <ShopSketch path={path} shown={shown} look={id} />
            <strong>{name}</strong>
            <span className="hint">{words}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
