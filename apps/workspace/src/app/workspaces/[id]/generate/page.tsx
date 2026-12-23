import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Brief, BusinessPlan, Job, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { PlanWork } from "./PlanWork";

export const metadata: Metadata = { title: "Business plan" };

export default async function PlanPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, brief, jobs, plan] = await Promise.all([
    load<Workspace>(path),
    load<Brief>(`${path}/brief`),
    load<Job[]>(`${path}/jobs`),
    load<BusinessPlan | null>(`${path}/brief/summary`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page narrow">
        <Link href={`${path}/brief`} className="back">
          Your brief
        </Link>
        <h1>{workspace.name}</h1>
        <p className="lead">
          Your business plan says who you sell to and which kinds of products to find. Nothing
          else is made until you confirm it.
        </p>
        <PlanWork
          path={path}
          submitted={Boolean(brief.submitted_at)}
          firstJob={jobs[0]}
          firstPlan={plan}
        />
      </main>
    </>
  );
}
