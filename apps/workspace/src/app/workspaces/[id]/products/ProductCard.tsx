import { ask } from "@/lib/ask";
import { Photo } from "@/components/Photo";
import type { ApiError, Product } from "@/lib/api";
import { earnLine } from "@/lib/costs";
import { money } from "@/lib/money";
import { date } from "@/lib/texts";
import { CostForm } from "./CostForm";
import { SupplierLook, SupplierNews } from "./SupplierNews";
import { LowerPrice } from "./LowerPrice";

type Props = {
  path: string;
  product: Product;
  replacing: boolean;
  busy: boolean;
  edit: () => void;
  remove: () => void;
  helps: boolean; // for somebody else, so without discounts
  currencies: string[]; // for what the owner says about costs
  act: (method: string, path: string, body?: unknown) => Promise<ApiError | null>;
};

const sources = { found: "Marketplace find", generated: "Sample", manual: "Added by you" };

export function ProductCard({ path, product, replacing, busy, edit, remove, act, helps, currencies }: Props) {
  const prices = product.variants.map((variant) => variant.price_minor);
  const lowest = prices.length > 0 ? Math.min(...prices) : product.price_minor;
  const varies = prices.some((price) => price !== lowest);
  const { costs } = product;
  const earn = costs && earnLine(costs, product.currency);
  const canLower = product.approved && !helps;
  return (
    <li className="product mine">
      <Photo
        url={
          product.image_id
            ? `/api/v1${path}/images/${product.image_id}/file`
            : product.private?.photo_url
        }
        name={product.name}
      />
      <div className="name-price">
        <h3>{product.name}</h3>
        <strong>
          {varies && "From "}
          {money(lowest)} {product.currency}
        </strong>
      </div>
      <div className="tags">
        <span className="tag">{product.category}</span>
        <span className="tag">{sources[product.source]}</span>
        {product.approved && <span className="tag good">Approved</span>}
        {!product.approved && replacing && <span className="tag">New</span>}
        {product.held && <span className="tag warn">Hidden from shoppers</span>}
        {product.needs_size && <span className="tag warn">Needs an answer</span>}
      </div>
      <p className="product-text">{product.description}</p>
      {product.options.map((option) => (
        <p key={option.name} className="hint">
          {option.name}: {option.values.join(", ")}
        </p>
      ))}
      {product.availability === "unavailable" && <p className="hint">Not available to order</p>}
      {product.notes.map((note) => (
        <p key={note} className="problem">{note}</p>
      ))}
      {product.usual_minor !== null && product.variants.length === 0 && (
        <p className="hint">Now {money(product.now_minor)} {product.currency}, before {money(product.usual_minor)} {product.currency}</p>
      )}
      {product.changed && <p className="hint" suppressHydrationWarning>Changed by {product.changed.who} on {date(product.changed.at)}</p>}
      {!product.approved && product.private && "reason" in product.private && product.private.reason && <p className="hint">Why this one: {product.private.reason}</p>}
      {costs && <SupplierNews product={product} costs={costs} busy={busy} act={act} />}
      {earn && <p className={earn.look === "bad" ? "problem" : "hint"}>{earn.look === "good" ? <strong>{earn.text}</strong> : earn.text}</p>}
      {(costs || canLower) && (
        <details className="more">
          <summary>{costs && canLower ? "Costs and discount" : costs ? "Costs" : "Discount"}<span className="hidden-label"> for {product.name}</span></summary>
          {costs && <SupplierLook product={product} costs={costs} busy={busy} act={act} />}
          {costs && <CostForm key={product.revision} product={product} costs={costs} currencies={currencies} busy={busy} act={act} />}
          {canLower && <LowerPrice product={product} busy={busy} act={act} />}
        </details>
      )}
      <div className="actions">
        <button type="button" className="quiet" disabled={busy} onClick={edit}>
          Edit<span className="hidden-label"> {product.name}</span>
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy}
          onClick={async () => {
            if (await ask(`Remove “${product.name}” from your store?`, "Yes, remove it", "No", true)) remove();
          }}
        >
          Remove<span className="hidden-label"> {product.name}</span>
        </button>
      </div>
    </li>
  );
}
