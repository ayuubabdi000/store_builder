import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Brand, BusinessPlan, Job, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { BrandWork } from "./BrandWork";

export const metadata: Metadata = { title: "Brand" };

export default async function BrandPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, plan, jobs, brand] = await Promise.all([
    load<Workspace>(path),
    load<BusinessPlan | null>(`${path}/brief/summary`),
    load<Job[]>(`${path}/jobs`),
    load<Brand | null>(`${path}/brand`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page brand-page">
        <Link href={`${path}/generate`} className="back">
          Your business plan
        </Link>
        <h1>{workspace.name}</h1>
        <p className="lead">
          Your brand is how your store looks and speaks. Change anything you like, then approve it.
        </p>
        <BrandWork
          path={path}
          planConfirmed={Boolean(plan?.confirmed_at)}
          firstJob={jobs[0]}
          firstBrand={brand}
        />
      </main>
    </>
  );
}
