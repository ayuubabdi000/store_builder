import type { Metadata } from "next";
import Link from "next/link";
import type { Deployments, Job, StoreVersion } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { DeployWork } from "./DeployWork";

export const metadata: Metadata = { title: "Publish" };

export default async function DeployPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, versions, deployments] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<StoreVersion[]>(`${path}/versions`),
    load<Deployments>(`${path}/deployments`),
  ]);
  return (
    <main className="page products-page slim">
      <h1>Publish</h1>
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
  );
}
