import { Choices } from "@/components/Choices";
import { Gallery } from "@/components/Gallery";
import { ProductGrid } from "@/components/ProductCard";
import { AskOwner } from "@/lib/AskOwner";
import { BeforeBuying } from "@/lib/BeforeBuying";
import { similar, type Product } from "@/lib/catalog";
import { config } from "@/lib/config";
import { t } from "@/lib/text";

/** Everything on a product's page. `products` is the whole catalog, for others that fit. */
export function ProductDetails({ product, products }: { product: Product; products: Product[] }) {
  const others = similar(product, products, config.collections);
  return (
    <>
      <article className="wide section product">
        <Gallery product={product} />
        <div>
          <h1>{product.name}</h1>
          <Choices product={product} />
          <BeforeBuying slug={product.slug} />
          <AskOwner slug={product.slug} />
          <p className="description">{product.description}</p>
          {product.attributes.length > 0 && (
            <>
              <h2>{t.details}</h2>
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
      {others.length > 0 && (
        <section className="wide section">
          <h2>{t.alsoLike}</h2>
          <ProductGrid products={others} />
        </section>
      )}
    </>
  );
}
