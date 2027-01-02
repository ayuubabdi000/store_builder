"use client";

import Link from "next/link";
import { Notice } from "@/components/Notice";
import { Progress } from "@/components/Progress";
import { StoreLink } from "@/components/StoreLink";
import type { ApiError, Deployments, Job } from "@/lib/api";

type Props = {
  path: string;
  name: string;
  version: number | null; // the one that the preview shows
  online: Deployments | null;
  publishing: Job | null;
  problem: ApiError | null;
};

/** What became of pressing "Publish": how far it is, and then the link. */
export function PublishCard({ path, name, version, online, publishing, problem }: Props) {
  if (publishing)
    return (
      <section className="card" aria-labelledby="publishing">
        <h2 id="publishing">Publishing your store</h2>
        <p>Your link appears here as soon as everything works.</p>
        <Progress job={publishing} />
      </section>
    );
  if (problem)
    return (
      <>
        <Notice error={problem} />
        <p><Link href={`${path}/deploy`}>See what is missing on the page “Publish”</Link></p>
      </>
    );
  if (online?.waits)
    return (
      <section className="card" aria-labelledby="waits">
        <h2 id="waits">Your store waits for a place</h2>
        <p role="status"><strong>It is not online yet.</strong> It goes online by itself as soon as there is a place. <Link href={`${path}/deploy`}>Read more</Link></p>
      </section>
    );
  if (!online?.url || online.closed_for.length > 0) return null;
  if (online.server_lost)
    return (
      <section className="card" aria-labelledby="server-lost">
        <h2 id="server-lost">Your store cannot be opened now</h2>
        <p role="status"><strong>Its server does not answer.</strong> It opens again by itself, and its link stays the same. <Link href={`${path}/deploy`}>Read more</Link></p>
      </section>
    );
  const newest = online.live_version === version;
  return (
    <section className="card" aria-labelledby="online">
      <h2 id="online">{online.is_example ? "Published as practice" : newest ? "Your store is online" : "An earlier version is online"}</h2>
      {online.is_example ? (
        <p>This copy of Upstoro only practices publishing, so <strong className="address">{online.url}</strong> does not open.</p>
      ) : (
        <>
          <p>{newest ? "Everybody can open it. This is your link:" : "Press “Publish” to show everybody the version that you see here. Your link stays the same:"}</p>
          <StoreLink url={online.url} name={name} />
        </>
      )}
    </section>
  );
}
