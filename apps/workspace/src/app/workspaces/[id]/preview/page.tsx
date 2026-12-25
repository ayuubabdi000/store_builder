import type { Metadata } from "next";
import Link from "next/link";
import type { Job, StoreState, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { PreviewWork } from "./PreviewWork";

export const metadata: Metadata = { title: "Your store" };

export default async function PreviewPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, jobs, store] = await Promise.all([
    load<Workspace>(path),
    load<Job[]>(`${path}/jobs`),
    load<StoreState>(`${path}/store`),
  ]);
  return (
    <main className="page products-page store-page">
      <Link href={`${path}/products`} className="back">
        Your products
      </Link>
      <PreviewWork title={store.name || workspace.name} path={path} firstJob={jobs[0]} firstStore={store} />
    </main>
  );
}
