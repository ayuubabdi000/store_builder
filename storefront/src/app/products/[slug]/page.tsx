import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getProduct, getProducts } from "@/lib/commerce";
import { ProductDetails } from "@/sections/ProductDetails";

type Props = PageProps<"/products/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const product = await getProduct((await params).slug);
  return { title: product?.name, description: product?.description.slice(0, 160) };
}

export default async function ProductPage({ params }: Props) {
  const [product, products] = await Promise.all([getProduct((await params).slug), getProducts()]);
  if (!product) notFound();
  return <ProductDetails product={product} products={products} />;
}
