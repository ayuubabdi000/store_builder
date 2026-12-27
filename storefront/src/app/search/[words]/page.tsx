import type { Metadata } from "next";
import Link from "next/link";
import { Browse } from "@/components/Browse";
import { inCollection } from "@/lib/catalog";
import { getProducts } from "@/lib/commerce";
import { config } from "@/lib/config";
import { readWords, search, searchAddress } from "@/lib/search";
import { SearchForm } from "@/lib/SearchForm";
import { t } from "@/lib/text";

type Props = PageProps<"/search/[words]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  // Results of a search never belong into a search engine.
  return { title: `${t.search}: ${readWords((await params).words)}`, robots: { index: false } };
}

export default async function ResultsPage({ params, searchParams }: Props) {
  const words = readWords((await params).words);
  const products = await getProducts();
  const found = search(products, words);
  const collections = config.collections.filter((one) => inCollection(one, products).length > 0);
  return (
    <div className="wide section">
      <h1>{found.length > 0 ? t.found(found.length, words) : t.nothingFor(words)}</h1>
      <SearchForm words={words} />
      {found.length > 0 ? (
        // "Featured" keeps the given order, which is the best fitting first.
        <Browse
          products={found}
          query={{ sort: "featured", ...(await searchParams) }}
          address={searchAddress(words)}
        />
      ) : (
        <>
          <p>{t.shorter}</p>
          <p>
            <Link className="button" href="/products">
              {t.seeAll}
            </Link>
          </p>
          <ul className="ways">
            {collections.map(({ slug, name }) => (
              <li key={slug}>
                <Link href={`/collections/${slug}`}>{name}</Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
