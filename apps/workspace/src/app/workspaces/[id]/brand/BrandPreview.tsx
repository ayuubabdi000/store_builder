import type { Brand } from "@/lib/api";
import { brandFonts } from "@/lib/brandFonts";
import { onAccent } from "@/lib/colors";

type Props = { brand: Pick<Brand, "name" | "tagline" | "description" | "colors" | "font"> };

/** A picture of the brand in use. Nothing in it can be clicked. */
export function BrandPreview({ brand }: Props) {
  const { colors } = brand;
  return (
    <figure className="brand-preview">
      <div
        style={{ background: colors.background, color: colors.text, fontFamily: brandFonts[brand.font] }}
      >
        <p className="brand-name">{brand.name}</p>
        <p className="brand-tagline">{brand.tagline}</p>
        <p>{brand.description}</p>
        <p>
          <span className="brand-button" style={{ background: colors.primary, color: colors.background }}>
            Shop now
          </span>
        </p>
        <div className="brand-product" style={{ background: colors.surface }}>
          <span className="brand-tag" style={{ background: colors.accent, color: onAccent(colors) }}>
            New
          </span>
          <strong>Example product</strong>
          <span style={{ color: colors.primary }}>See details</span>
        </div>
      </div>
      <figcaption className="hint">Preview of your brand. Your store’s layout comes later.</figcaption>
    </figure>
  );
}
