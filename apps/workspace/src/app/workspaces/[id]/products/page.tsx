import type { Metadata } from "next";
import type { Catalog, Job } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ProductsWork } from "./ProductsWork";

export const metadata: Metadata = { title: "Products" };

export default async function ProductsPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, catalog] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<Catalog>(`${path}/products`),
  ]);
  return (
    <main className="page products-page">
      <h1>Products</h1>
      <p className="lead">
        Check each product, change what you like, then approve them. Nobody else sees them before
        that.
      </p>
      <ProductsWork path={path} firstJob={jobs[0]} firstCatalog={catalog} />
    </main>
  );
}
