import type { Metadata } from "next";
import type { Brand, BusinessPlan, Job } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { BrandWork } from "./BrandWork";

export const metadata: Metadata = { title: "Brand" };

export default async function BrandPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [plan, jobs, brand] = await Promise.all([
    load<BusinessPlan | null>(`${path}/brief/summary`),
    load<Job[]>(`${path}/jobs`),
    load<Brand | null>(`${path}/brand`),
  ]);
  return (
    <main className="page brand-page">
      <h1>Brand</h1>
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
  );
}
