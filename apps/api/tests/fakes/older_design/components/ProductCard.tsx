import Link from "next/link";
import { isAvailable, priceLabel, type Product } from "@/lib/catalog";
import { ProductPicture } from "./Picture";

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link className="card" href={`/products/${product.slug}`}>
      <ProductPicture product={product} named />
      <span className="card-name">{product.name}</span>
      <span>{priceLabel(product)}</span>
      {!isAvailable(product) && <span className="tag">Not available now</span>}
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
