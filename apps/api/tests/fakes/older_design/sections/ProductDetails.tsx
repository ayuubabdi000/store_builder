import { Choices } from "@/components/Choices";
import { ProductPicture } from "@/components/Picture";
import type { Product } from "@/lib/catalog";

/** Everything on a product's page. `products` is the whole catalog, for designs that show more. */
export function ProductDetails({ product }: { product: Product; products: Product[] }) {
  return (
    <article className="wide section product">
      <ProductPicture product={product} />
      <div>
        <h1>{product.name}</h1>
        <Choices product={product} />
        <p className="description">{product.description}</p>
        {product.attributes.length > 0 && (
          <>
            <h2>Details</h2>
            <dl>
              {product.attributes.map(({ name, value }) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </div>
    </article>
  );
}
