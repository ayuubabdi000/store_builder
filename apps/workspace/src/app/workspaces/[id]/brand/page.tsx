import type { Metadata } from "next";
import type { Brand, BusinessPlan, Job, Logo, StoreImages, StoreState } from "@/lib/api";
import { Talk } from "@/components/Talk";
import { load, requireUser } from "@/lib/session";
import { LogoForm } from "./LogoForm";
import { BrandWork } from "./BrandWork";

export const metadata: Metadata = { title: "Brand" };

export default async function BrandPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [plan, jobs, brand, logo, images, store] = await Promise.all([
    load<BusinessPlan | null>(`${path}/brief/summary`),
    load<Job[]>(`${path}/jobs`),
    load<Brand | null>(`${path}/brand`),
    load<Logo | null>(`${path}/logo`),
    load<StoreImages>(`${path}/images`),
    load<StoreState>(`${path}/store`),
  ]);
  return (
    <Talk path={path} step="brand" own={store.way === "own"}>
      <h1>Brand</h1>
      <p className="lead">
        Your brand is how your store looks and speaks. Change anything you like, then approve it.
      </p>
      <BrandWork
        path={path}
        planConfirmed={Boolean(plan?.confirmed_at)}
        firstJob={jobs[0]}
        firstBrand={brand}
      >
        <LogoForm path={path} first={logo} allowed={images.photos_allowed} hasStore={store.created} />
      </BrandWork>
    </Talk>
  );
}
