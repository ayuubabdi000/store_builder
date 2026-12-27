import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Browse } from "@/components/Browse";
import { inCollection } from "@/lib/catalog";
import { getProducts } from "@/lib/commerce";
import { config } from "@/lib/config";

type Props = PageProps<"/collections/[slug]">;

const find = async ({ params }: Props) => {
  const { slug } = await params;
  return config.collections.find((collection) => collection.slug === slug);
};

export async function generateMetadata(props: Props): Promise<Metadata> {
  const collection = await find(props);
  if (!collection) return {};
  const { name, intro } = collection;
  const siteName = config.brand.name;
  return { title: name, openGraph: { type: "website", siteName, title: name, description: intro || siteName } };
}

export default async function CollectionPage(props: Props) {
  const collection = await find(props);
  if (!collection) notFound();
  return (
    <div className="wide section">
      <h1>{collection.name}</h1>
      {collection.intro && <p>{collection.intro}</p>}
      <Browse
        products={inCollection(collection, await getProducts())}
        query={await props.searchParams}
        address={`/collections/${collection.slug}`}
      />
    </div>
  );
}
