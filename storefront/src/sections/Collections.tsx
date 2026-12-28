import Link from "next/link";
import { ProductPicture } from "@/components/Picture";
import { inCollection, type Product } from "@/lib/catalog";
import { config, type Section } from "@/lib/config";

export function Collections({ section, products }: { section: Section; products: Product[] }) {
  return (
    <section className="wide section">
      <h2>{section.heading}</h2>
      {section.text && <p>{section.text}</p>}
      <ul className="grid">
        {config.collections.map((collection) => {
          const [first] = inCollection(collection, products);
          return (
            first && (
              <li key={collection.slug}>
                <Link className="card" href={`/collections/${collection.slug}`}>
                  <ProductPicture product={first} place="card" named later />
                  <span className="card-name">{collection.name}</span>
                </Link>
              </li>
            )
          );
        })}
      </ul>
    </section>
  );
}
