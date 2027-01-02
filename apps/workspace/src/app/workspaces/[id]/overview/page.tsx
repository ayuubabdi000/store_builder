import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { RealNote } from "@/components/RealNote";
import type { Selling, Workspace } from "@/lib/api";
import { loadIfPossible, requireUser } from "@/lib/session";
import { OverviewWork } from "./OverviewWork";

export const metadata: Metadata = { title: "Dashboard" };

export default async function OverviewPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const store = await loadIfPossible<Workspace>(path);
  // Not for helpers who only have the products. The server gives them nothing of it either.
  if (store === null || store.helps?.orders === false) notFound();
  const selling = store.helps ? null : await loadIfPossible<Selling>(`${path}/selling`);
  const open = store.store_status === "live" && store.closed_for.length === 0;
  return (
    <main className="page products-page">
      <OverviewWork path={path} real={selling?.takes === "real"}>{selling && open && <RealNote path={path} selling={selling} />}</OverviewWork>
    </main>
  );
}
