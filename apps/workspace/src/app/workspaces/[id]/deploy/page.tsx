import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Deployments, Job, StoreState, StoreVersion, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { DeployWork } from "./DeployWork";

export const metadata: Metadata = { title: "Publish" };

export default async function DeployPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, jobs, store, versions, deployments] = await Promise.all([
    load<Workspace>(path),
    load<Job[]>(`${path}/jobs`),
    load<StoreState>(`${path}/store`),
    load<StoreVersion[]>(`${path}/versions`),
    load<Deployments>(`${path}/deployments`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/preview`} className="back">
          Your store
        </Link>
        <h1>Publish {store.name || workspace.name}</h1>
        <p>Put your store at an address that anyone can open.</p>
        {versions[0] ? (
          <DeployWork path={path} version={versions[0]} firstJob={jobs[0]} firstDeployments={deployments} />
        ) : (
          <section className="card" aria-labelledby="missing">
            <h2 id="missing">Create your store first</h2>
            <p>
              You can publish it once it is built and checked. Go to{" "}
              <Link href={`${path}/preview`}>your store</Link>.
            </p>
          </section>
        )}
      </main>
    </>
  );
}
