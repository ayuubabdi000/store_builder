import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Brief, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { BriefForm } from "./BriefForm";

export const metadata: Metadata = { title: "Business brief" };

export default async function BriefPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, brief] = await Promise.all([
    load<Workspace>(path),
    load<Brief>(`${path}/brief`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page narrow">
        <p>
          <Link href="/workspaces">Your stores</Link>
        </p>
        <h1>{workspace.name}</h1>
        <p>
          Describe your business idea. Store Builder uses this to suggest a brand and products, so
          specific details give better results.
        </p>
        <BriefForm path={`${path}/brief`} brief={brief} />
      </main>
    </>
  );
}
