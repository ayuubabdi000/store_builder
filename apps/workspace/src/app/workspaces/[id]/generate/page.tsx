import type { Metadata } from "next";
import type { Brief, BusinessPlan, Job, PhotoDrafts } from "@/lib/api";
import { Talk } from "@/components/Talk";
import { load, loadIfPossible, requireUser } from "@/lib/session";
import { PlanWork } from "./PlanWork";

export const metadata: Metadata = { title: "Plan" };

export default async function PlanPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [brief, jobs, plan, photos] = await Promise.all([
    load<Brief>(`${path}/brief`),
    load<Job[]>(`${path}/jobs`),
    load<BusinessPlan | null>(`${path}/brief/summary`),
    loadIfPossible<PhotoDrafts>(`${path}/photo-drafts`),
  ]);
  return (
    <Talk path={path} step="plan">
      <h1>Plan</h1>
      <p className="lead">
        Your business plan says who you sell to and which kinds of products to find. Nothing
        else is made until you confirm it.
      </p>
      <PlanWork
        path={path}
        submitted={Boolean(brief.submitted_at)}
        firstJob={jobs[0]}
        firstPlan={plan}
        photos={photos?.drafts.length ?? 0}
      />
    </Talk>
  );
}
