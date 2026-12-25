import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Job, StoreChange, StoreState } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { EditWork } from "./EditWork";

export const metadata: Metadata = { title: "Change how your store looks" };

export default async function EditPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, store, changes] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<StoreState>(`${path}/store`),
    load<StoreChange[]>(`${path}/changes`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/preview`} className="back">
          Your store
        </Link>
        <h1>Change how your store looks</h1>
        {store.created ? (
          <EditWork path={path} ownDesign={store.own_design} firstJob={jobs[0]} firstChanges={changes} />
        ) : (
          <section className="card" aria-labelledby="missing">
            <h2 id="missing">Create your store first</h2>
            <p>
              You can change its look once it is built. Go to <Link href={`${path}/preview`}>your store</Link>.
            </p>
          </section>
        )}
      </main>
    </>
  );
}
