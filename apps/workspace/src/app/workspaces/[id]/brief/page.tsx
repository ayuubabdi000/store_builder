import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { isUnfinished, type Brief, type Job, type Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { BriefForm } from "./BriefForm";

export const metadata: Metadata = { title: "Business brief" };

export default async function BriefPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, brief, jobs] = await Promise.all([
    load<Workspace>(path),
    load<Brief>(`${path}/brief`),
    load<Job[]>(`${path}/jobs`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page narrow">
        <Link href="/workspaces" className="back">
          Your stores
        </Link>
        <h1>{workspace.name}</h1>
        <p className="lead">
          Tell us about your business. Specific details lead to a better brand and better products.
        </p>
        {isUnfinished(jobs[0]) && (
          <p className="success locked">
            <strong>Your brief is being used right now.</strong> To change it, first cancel the
            work on your <Link href={`${path}/generate`}>business plan</Link>.
          </p>
        )}
        <BriefForm path={path} brief={brief} locked={isUnfinished(jobs[0])} />
      </main>
    </>
  );
}
