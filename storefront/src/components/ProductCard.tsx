import Link from "next/link";
import { isAvailable, priceLabel, type Product } from "@/lib/catalog";
import { t } from "@/lib/text";
import { ProductPicture } from "./Picture";

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link className="card" href={`/products/${product.slug}`}>
      <ProductPicture product={product} place="card" named later />
      <span className="card-name">{product.name}</span>
      <span>{priceLabel(product, t.fromPrice)}</span>
      {!isAvailable(product) && <span className="tag">{t.unavailable}</span>}
    </Link>
  );
}

export function ProductGrid({ products }: { products: Product[] }) {
  return (
    <ul className="grid">
      {products.map((product) => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}
