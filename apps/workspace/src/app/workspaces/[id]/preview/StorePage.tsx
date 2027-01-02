import type { ReactNode } from "react";
import type { Brand, Catalog, Job, Logo, StoreState } from "@/lib/api";
import { Talk } from "@/components/Talk";
import { load, requireUser } from "@/lib/session";
import { PreviewWork } from "./PreviewWork";

/** The store before others see it. Owners who sell already also choose one of three looks here (012). */
export async function StorePage({ id, top }: { id: string; top?: ReactNode }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent(id)}`;
  const [jobs, store] = await Promise.all([load<Job[]>(`${path}/jobs`), load<StoreState>(`${path}/store`)]);
  const [brand, logo, catalog] =
    store.way === "own"
      ? await Promise.all([load<Brand | null>(`${path}/brand`), load<Logo | null>(`${path}/logo`), load<Catalog>(`${path}/products`)])
      : [null, null, null];
  const goods = catalog?.products.filter((one) => one.approved && !one.held).slice(0, 4) ?? [];
  return (
    <Talk path={path} step="store" own={store.way === "own"}>
      {top}
      <PreviewWork path={path} firstJob={jobs[0]} firstStore={store} shown={brand && { brand, logo, goods }} />
    </Talk>
  );
}
