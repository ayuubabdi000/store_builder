import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Catalog, Job, ProductSearch } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { SearchWork } from "./SearchWork";

export const metadata: Metadata = { title: "Find products" };

export default async function SearchPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, catalog, search] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<Catalog>(`${path}/products`),
    load<ProductSearch>(`${path}/product-searches`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/products`} className="back">
          Your products
        </Link>
        <h1>Find products</h1>
        <p className="lead">Search Alibaba and 1688, and choose what you want to sell.</p>
        {catalog.plan_confirmed ? (
          <SearchWork
            path={path}
            currency={catalog.currency}
            categories={catalog.categories.map((category) => category.name)}
            firstJob={jobs[0]}
            firstSearch={search}
          />
        ) : (
          <p>
            <Link href={`${path}/generate`}>Confirm your business plan</Link> first.
          </p>
        )}
      </main>
    </>
  );
}
