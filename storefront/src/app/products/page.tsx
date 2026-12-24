import type { Metadata } from "next";
import { Browse } from "@/components/Browse";
import { getProducts } from "@/lib/commerce";

export const metadata: Metadata = { title: "All products" };

export default async function ProductsPage({ searchParams }: PageProps<"/products">) {
  return (
    <div className="wide section">
      <h1>All products</h1>
      <Browse products={await getProducts()} query={await searchParams} address="/products" />
    </div>
  );
}
