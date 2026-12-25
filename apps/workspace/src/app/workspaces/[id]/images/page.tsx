import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Job, StoreImages, StoreState } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ImagesWork } from "./ImagesWork";

export const metadata: Metadata = { title: "Pictures" };

export default async function ImagesPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, images, store] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<StoreImages>(`${path}/images`),
    load<StoreState>(`${path}/store`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/products`} className="back">
          Your products
        </Link>
        <h1>Pictures</h1>
        <p className="lead">
          Create pictures for your store and choose the ones you like. A new picture stays a draft
          that only you can see until you keep it. When you are ready,{" "}
          <Link href={`${path}/preview`}>go to your store</Link>.
        </p>
        {images.ready ? (
          <ImagesWork
            path={path}
            firstJob={jobs[0]}
            firstImages={images}
            hasStore={store.created}
          />
        ) : (
          <p>
            <Link href={`${path}/brand`}>Create your brand</Link> first.
          </p>
        )}
      </main>
    </>
  );
}
