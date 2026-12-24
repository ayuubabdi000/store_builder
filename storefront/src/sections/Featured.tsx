import { ProductGrid } from "@/components/ProductCard";
import { pick, type Product } from "@/lib/catalog";
import type { Section } from "@/lib/config";

export function Featured({ section, products }: { section: Section; products: Product[] }) {
  const chosen = pick(section.product_ids, products);
  if (chosen.length === 0) return null; // all of them were removed since
  return (
    <section className="wide section">
      <h2>{section.heading}</h2>
      {section.text && <p>{section.text}</p>}
      <ProductGrid products={chosen} />
    </section>
  );
}
