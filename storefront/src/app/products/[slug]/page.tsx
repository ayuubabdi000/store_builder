import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { priceLabel } from "@/lib/catalog";
import { getProduct, getProducts } from "@/lib/commerce";
import { config } from "@/lib/config";
import { Reviews } from "@/lib/Reviews";
import { t } from "@/lib/text";
import { ProductDetails } from "@/sections/ProductDetails";

type Props = PageProps<"/products/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const product = await getProduct((await params).slug);
  if (!product) return { title: t.notFound };
  const { name, image, description } = product;
  const about = `${priceLabel(product, t.fromPrice)} · ${description}`.slice(0, 160);
  return {
    title: name,
    description: description.slice(0, 160),
    openGraph: {
      type: "website",
      siteName: config.brand.name,
      title: name,
      description: about,
      // A drawing that stands for a missing picture says nothing in a message.
      images: image.kind === "image" ? [{ url: `/images/${image.ref}`, alt: image.alt }] : [],
    },
  };
}

export default async function ProductPage({ params }: Props) {
  const [product, products] = await Promise.all([getProduct((await params).slug), getProducts()]);
  if (!product) notFound();
  return (
    <>
      <ProductDetails product={product} products={products} />
      <Reviews slug={product.slug} />
    </>
  );
}
