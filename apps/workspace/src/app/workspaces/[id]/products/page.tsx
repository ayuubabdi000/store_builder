import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Catalog, Job, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ProductsWork } from "./ProductsWork";

export const metadata: Metadata = { title: "Products" };

export default async function ProductsPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, jobs, catalog] = await Promise.all([
    load<Workspace>(path),
    load<Job[]>(`${path}/jobs`),
    load<Catalog>(`${path}/products`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/brand`} className="back">
          Your brand
        </Link>
        <h1>{workspace.name}</h1>
        <p className="lead">
          Check each product, change what you like, then approve them. Nobody else sees them before
          that.
        </p>
        <ProductsWork path={path} firstJob={jobs[0]} firstCatalog={catalog} />
      </main>
    </>
  );
}
