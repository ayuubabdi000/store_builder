import Link from "next/link";
import { isAvailable, type Product } from "@/lib/catalog";
import { t } from "@/lib/text";
import { ProductPicture } from "./Picture";
import { ProductPrice } from "./Price";

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link className="card" href={`/products/${product.slug}`}>
      <ProductPicture product={product} place="card" named later />
      <span className="card-name">{product.name}</span>
      <span><ProductPrice product={product} /></span>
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
