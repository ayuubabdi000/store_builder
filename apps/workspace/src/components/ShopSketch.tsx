import type { CSSProperties } from "react";
import { small } from "@/components/Photo";
import type { Brand, Logo, Product, StoreState } from "@/lib/api";
import { brandFonts } from "@/lib/brandFonts";
import { onAccent } from "@/lib/colors";
import { priced } from "@/lib/money";

/** What a store of these things would show. Without a brand it is only an outline. */
export type Shown = { brand: Pick<Brand, "name" | "tagline" | "colors" | "font"> | null; logo: Logo | null; goods: Product[]; name?: string };

/** The first products that shoppers would see. */
export const firstGoods = (products: Product[]) => products.filter((one) => !one.held).slice(0, 4);

/** A small picture of a store. Nothing in it can be pressed, so it is hidden from people who cannot see it. */
export function ShopSketch({ path, shown: { brand, logo, goods, name }, look }: { path: string; shown: Shown; look: NonNullable<StoreState["look"]> }) {
  const colors = brand?.colors;
  const style = colors && ({
    "--shop-page": colors.background,
    "--shop-surface": colors.surface,
    "--shop-text": colors.text,
    "--shop-main": colors.primary,
    "--shop-on-main": onAccent({ ...colors, accent: colors.primary }),
    fontFamily: brandFonts[brand.font],
  } as CSSProperties);
  const title = brand?.name || name || "Your store";
  return (
    <span className={`look-shop ${look}${brand ? "" : " outline"}`} style={style} aria-hidden="true">
      <span className="look-top">
        {/* Private, so Next.js cannot fetch it. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {logo ? <img src={`/api/v1${path}/images/${logo.id}/file`} alt="" /> : <b>{title}</b>}
      </span>
      <span className="look-hero">
        <b>{title}</b>
        {brand && <span>{brand.tagline}</span>}
        <i>Shop now</i>
      </span>
      <span className="look-goods">
        {goods.length === 0 && [1, 2, 3, 4].map((one) => <span key={one}><span className="look-none" /></span>)}
        {goods.map((one) => (
          <span key={one.id}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {one.image_id ? <img {...small(`/api/v1${path}/images/${one.image_id}/file`)} sizes="12rem" alt="" /> : <span className="look-none" />}
            <b>{one.name}</b>
            <span>{priced(one.now_minor, one.currency)}</span>
          </span>
        ))}
      </span>
    </span>
  );
}
