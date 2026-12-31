"use client";

import type { CSSProperties } from "react";
import { small } from "@/components/Photo";
import type { ApiError, Brand, Logo, Product, StoreState } from "@/lib/api";
import { onAccent } from "@/lib/colors";
import { priced } from "@/lib/money";

const LOOKS = [
  ["strong", "Strong", "Your color across the page"],
  ["soft", "Soft", "Round, light, and centered"],
  ["calm", "Calm", "Thin lines and much room"],
] as const;

/** What a store of these things would show. */
export type Shown = { brand: Brand; logo: Logo | null; goods: Product[] };
type Props = {
  path: string;
  shown: Shown;
  look: StoreState["look"];
  busy: boolean;
  act: (method: string, target: string, body?: unknown) => Promise<ApiError | null>;
};

/** Three small pictures of the store, with the owner's own products, to choose from. */
export function Looks({ path, shown: { brand, logo, goods }, look, busy, act }: Props) {
  const { colors } = brand;
  const style = {
    "--shop-page": colors.background,
    "--shop-surface": colors.surface,
    "--shop-text": colors.text,
    "--shop-main": colors.primary,
    "--shop-on-main": onAccent({ ...colors, accent: colors.primary }),
  } as CSSProperties;
  return (
    <section className="card" aria-labelledby="looks">
      <h2 id="looks">Choose a look</h2>
      <p className="hint">These are small pictures of your own store. You can choose another one later, for free.</p>
      <div className="looks">
        {LOOKS.map(([id, name, words]) => (
          <button key={id} type="button" className="look" aria-pressed={look === id} disabled={busy} onClick={() => act("PUT", "/own/look", { look: id })}>
            <span className={`look-shop ${id}`} style={style} aria-hidden="true">
              <span className="look-top">
                {/* Private, so Next.js cannot fetch it. */}
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {logo ? <img src={`/api/v1${path}/images/${logo.id}/file`} alt="" /> : <b>{brand.name}</b>}
              </span>
              <span className="look-hero">
                <b>{brand.name}</b>
                <span>{brand.tagline}</span>
                <i>Shop now</i>
              </span>
              <span className="look-goods">
                {goods.map((one) => (
                  <span key={one.id}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    {one.image_id ? <img {...small(`/api/v1${path}/images/${one.image_id}/file`)} sizes="6rem" alt="" /> : <span className="look-none" />}
                    <b>{one.name}</b>
                    <span>{priced(one.now_minor, one.currency)}</span>
                  </span>
                ))}
              </span>
            </span>
            <strong>{name}</strong>
            <span className="hint">{words}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
