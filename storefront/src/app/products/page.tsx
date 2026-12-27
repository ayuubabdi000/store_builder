import type { Metadata } from "next";
import { Browse } from "@/components/Browse";
import { getProducts } from "@/lib/commerce";
import { SearchForm } from "@/lib/SearchForm";
import { t } from "@/lib/text";

export const metadata: Metadata = { title: t.all };

export default async function ProductsPage({ searchParams }: PageProps<"/products">) {
  return (
    <div className="wide section">
      <h1>{t.all}</h1>
      <SearchForm />
      <Browse products={await getProducts()} query={await searchParams} address="/products" />
    </div>
  );
}
