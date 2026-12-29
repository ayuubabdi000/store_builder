import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { Workspace } from "@/lib/api";
import { loadIfPossible, requireUser } from "@/lib/session";
import { OverviewWork } from "./OverviewWork";
import { VisitorsCard } from "./VisitorsCard";

export const metadata: Metadata = { title: "Dashboard" };

export default async function OverviewPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const store = await loadIfPossible<Workspace>(path);
  // Not for helpers who only have the products. The server gives them nothing of it either.
  if (store === null || store.helps?.orders === false) notFound();
  return (
    <main className="page products-page">
      <OverviewWork path={path} />
      <VisitorsCard path={path} />
    </main>
  );
}
