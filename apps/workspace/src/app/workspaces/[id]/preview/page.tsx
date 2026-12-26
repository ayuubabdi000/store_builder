import type { Metadata } from "next";
import type { Job, StoreState } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { PreviewWork } from "./PreviewWork";

export const metadata: Metadata = { title: "Your store" };

export default async function PreviewPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, store] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<StoreState>(`${path}/store`),
  ]);
  return (
    <main className="page products-page store-page">
      <PreviewWork path={path} firstJob={jobs[0]} firstStore={store} />
    </main>
  );
}
