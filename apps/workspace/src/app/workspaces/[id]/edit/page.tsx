import type { Metadata } from "next";
import Link from "next/link";
import type { Job, StoreChange, StoreState } from "@/lib/api";
import { Talk } from "@/components/Talk";
import { load, requireUser } from "@/lib/session";
import { EditWork } from "./EditWork";

export const metadata: Metadata = { title: "Change the look" };

export default async function EditPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, store, changes] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<StoreState>(`${path}/store`),
    load<StoreChange[]>(`${path}/changes`),
  ]);
  return (
    <Talk path={path} step="store" own={store.way === "own"}>
      <h1>Change the look</h1>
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
    </Talk>
  );
}
