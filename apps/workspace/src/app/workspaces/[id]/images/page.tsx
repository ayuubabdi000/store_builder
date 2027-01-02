import type { Metadata } from "next";
import Link from "next/link";
import type { Catalog, Job, StoreImages, StoreState, Workspace } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ImagesWork } from "./ImagesWork";

export const metadata: Metadata = { title: "Pictures" };

export default async function ImagesPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [workspace, jobs, images, store, catalog] = await Promise.all([
    load<Workspace>(path),
    load<Job[]>(`${path}/jobs`),
    load<StoreImages>(`${path}/images`),
    load<StoreState>(`${path}/store`),
    load<Catalog>(`${path}/products`),
  ]);
  return (
    <main className="page products-page wide">
      <h1>Pictures</h1>
      <p className="lead">
        Add your own photos, or let the AI make pictures. A made picture stays a draft that nobody
        else sees until you keep it.
        {!workspace.helps && <>{" "}When you are ready, <Link href={`${path}/preview`}>go to your store</Link>.</>}
      </p>
      {images.ready || catalog.products.length > 0 ? (
        <ImagesWork
          path={path}
          helps={workspace.helps !== null}
          firstJob={jobs[0]}
          firstImages={images}
          hasStore={store.created}
          numbers={Object.fromEntries(catalog.products.map((one) => [one.id, one.number]))}
        />
      ) : (
        <p>
          <Link href={`${path}/brand`}>Create your brand</Link> first.
        </p>
      )}
    </main>
  );
}
