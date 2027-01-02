import type { Metadata } from "next";
import Link from "next/link";
import type { Job, PhotoDrafts, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { OwnSteps } from "../OwnSteps";
import { DraftsWork } from "./DraftsWork";

export const metadata: Metadata = { title: "Your products" };

export default async function OwnProductsPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [drafts, jobs, workspace] = await Promise.all([load<PhotoDrafts>(`${path}/photo-drafts`), load<Job[]>(`${path}/jobs`), load<Workspace>(path)]);
  const own = workspace.way === "own";
  return (
    <main className="page products-page">
      {own && <OwnSteps now={2} />}
      <h1>Your products</h1>
      <p className="lead">
        Choose photos, as many as you like. Each photo becomes one product. You can also{" "}
        <Link href={`${path}/products/table`}>bring in a table</Link> or{" "}
        <Link href={`${path}/products`}>type them by hand</Link>.
      </p>
      <DraftsWork path={path} first={drafts} firstJob={jobs[0]} own={own} />
    </main>
  );
}
