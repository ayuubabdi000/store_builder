import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ChangeBox } from "@/components/ChangeBox";
import { RealNote } from "@/components/RealNote";
import { ShareStore } from "@/components/StoreLink";
import type { Deployments, Selling, StoreState, Workspace } from "@/lib/api";
import { loadIfPossible, requireUser } from "@/lib/session";
import { OverviewWork } from "./OverviewWork";

export const metadata: Metadata = { title: "Dashboard" };

export default async function OverviewPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const store = await loadIfPossible<Workspace>(path);
  // Not for helpers who only have the products. The server gives them nothing of it either.
  if (store === null || store.helps?.orders === false) notFound();
  const [selling, online, made] = store.helps
    ? [null, null, null]
    : await Promise.all([
        loadIfPossible<Selling>(`${path}/selling`),
        loadIfPossible<Deployments>(`${path}/deployments`),
        loadIfPossible<StoreState>(`${path}/store`),
      ]);
  const published = store.store_status === "live";
  const open = published && store.closed_for.length === 0;
  const reached = open && !online?.server_lost;
  const url = reached && !online?.is_example ? online?.url : null; // practice has no address that opens
  return (
    <main className="page products-page dashboard">
      <div className="title-row">
        <div>
          <h1>{store.name}</h1>
          <p className="online" data-on={reached}>
            {!published ? "Not published yet" : !open ? "Closed for shoppers" : !reached ? "Cannot be opened now" : online?.is_example ? "Published as practice" : "Online"}
          </p>
        </div>
        {url && (
          <div className="actions">
            <ShareStore url={url} name={store.name} />
            <a className="pill" href={url} target="_blank" rel="noreferrer">Open my store</a>
          </div>
        )}
      </div>
      {made?.created && <ChangeBox path={path} name={store.name} />}
      {selling && open && <RealNote path={path} selling={selling} />}
      <OverviewWork path={path} real={selling?.takes === "real"} />
    </main>
  );
}
