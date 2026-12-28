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
  if ((await loadIfPossible<Workspace>(path)) === null) notFound();
  return (
    <main className="page products-page">
      <OverviewWork path={path} />
      <VisitorsCard path={path} />
    </main>
  );
}
