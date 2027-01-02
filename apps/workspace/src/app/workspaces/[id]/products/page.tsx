import type { Metadata } from "next";
import { RuleNotes } from "@/components/RuleNotes";
import { Talk } from "@/components/Talk";
import type { Catalog, Job, PhotoDrafts, RuleQuestion, Sourcing, Workspace } from "@/lib/api";
import { load, loadIfPossible, requireUser } from "@/lib/session";
import { ProductsWork } from "./ProductsWork";

export const metadata: Metadata = { title: "Products" };

export default async function ProductsPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, jobs, catalog, questions, photos] = await Promise.all([
    load<Workspace>(path),
    load<Job[]>(`${path}/jobs`),
    load<Catalog>(`${path}/products`),
    loadIfPossible<RuleQuestion[]>(`${path}/reviews`),
    load<PhotoDrafts>(`${path}/photo-drafts`),
  ]);
  const sourcing = workspace.helps === null ? await load<Sourcing>(`${path}/sourcing`) : null;
  const inside = (
    <>
      <h1>Products</h1>
      <p className="lead">
        Check each product, change what you like, then approve them. Nobody else sees them before
        that.
      </p>
      <RuleNotes path={path} first={questions} />
      <ProductsWork path={path} helps={workspace.helps !== null} firstJob={jobs[0]} firstCatalog={catalog} sourcing={sourcing} photos={photos.drafts.length} />
    </>
  );
  // Once shoppers can buy, this page is for running the store, and no longer a part of making it.
  if (workspace.helps || workspace.store_status === "live") return <main className="page products-page wide">{inside}</main>;
  return <Talk path={path} step="products" own={workspace.way === "own"}>{inside}</Talk>;
}
