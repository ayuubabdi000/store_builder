import { price, priceLabel, usualOf, type Product } from "@/lib/catalog";
import { t } from "@/lib/text";

/** What something costs now, and the honest price from before beside it. */
export function Price({ now, usual, currency }: { now: string; usual?: number | null; currency: string }) {
  if (!usual) return <>{now}</>;
  return (
    <>
      <span className="lowered">{now}</span>{" "}
      <s className="usual">
        <span className="hidden">{t.before} </span>
        {price(usual, currency)}
      </s>
    </>
  );
}

export function ProductPrice({ product }: { product: Product }) {
  return <Price now={priceLabel(product, t.fromPrice)} usual={usualOf(product)} currency={product.currency} />;
}
